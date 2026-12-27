import mimetypes
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Flask,
    abort,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename


ALLOWED_EXTENSIONS = {
    "csv",
    "doc",
    "docx",
    "jpeg",
    "jpg",
    "pdf",
    "png",
    "ppt",
    "pptx",
    "rtf",
    "txt",
    "xls",
    "xlsx",
}
MAX_UPLOAD_BYTES = 16 * 1024 * 1024


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key"),
        DATABASE=os.path.join(app.instance_path, "documents.sqlite"),
        UPLOAD_FOLDER=os.path.join(app.instance_path, "uploads"),
        MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    initialize_database(app)
    app.teardown_appcontext(close_db)

    @app.get("/")
    def index():
        query = request.args.get("q", "").strip()
        category = request.args.get("category", "").strip()
        sql = "SELECT * FROM documents"
        conditions = []
        parameters = []

        if query:
            like_query = f"%{query}%"
            conditions.append(
                "(title LIKE ? OR original_filename LIKE ? OR description LIKE ?)"
            )
            parameters.extend([like_query, like_query, like_query])
        if category:
            conditions.append("category = ?")
            parameters.append(category)
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        sql += " ORDER BY uploaded_at DESC"

        documents = get_db().execute(sql, parameters).fetchall()
        categories = [
            row["category"]
            for row in get_db()
            .execute(
                "SELECT DISTINCT category FROM documents "
                "WHERE category != '' ORDER BY category"
            )
            .fetchall()
        ]
        return render_template(
            "index.html",
            documents=documents,
            categories=categories,
            query=query,
            selected_category=category,
        )

    @app.post("/documents")
    def upload_document():
        uploaded_file = request.files.get("file")
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()[:80]
        description = request.form.get("description", "").strip()[:1000]

        if not uploaded_file or not uploaded_file.filename:
            flash("Choose a file to upload.", "error")
            return redirect(url_for("index"))

        original_filename = secure_filename(uploaded_file.filename)
        if not original_filename:
            flash("The file name is not valid.", "error")
            return redirect(url_for("index"))

        extension = Path(original_filename).suffix.lower().lstrip(".")
        if extension not in ALLOWED_EXTENSIONS:
            flash("That file type is not supported.", "error")
            return redirect(url_for("index"))

        title = title[:160] or Path(original_filename).stem[:160]
        document_id = str(uuid.uuid4())
        stored_filename = f"{document_id}.{extension}"
        upload_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_filename)
        uploaded_file.save(upload_path)
        file_size = os.path.getsize(upload_path)
        content_type = mimetypes.guess_type(original_filename)[0] or "application/octet-stream"
        uploaded_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        try:
            get_db().execute(
                """
                INSERT INTO documents (
                    id, title, original_filename, stored_filename, content_type,
                    file_size, category, description, uploaded_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    document_id,
                    title,
                    original_filename,
                    stored_filename,
                    content_type,
                    file_size,
                    category,
                    description,
                    uploaded_at,
                ),
            )
            get_db().commit()
        except sqlite3.Error:
            os.remove(upload_path)
            raise

        flash("Document uploaded.", "success")
        return redirect(url_for("index"))

    @app.get("/documents/<document_id>/download")
    def download_document(document_id):
        document = get_document(document_id)
        return send_from_directory(
            app.config["UPLOAD_FOLDER"],
            document["stored_filename"],
            as_attachment=True,
            download_name=document["original_filename"],
            mimetype=document["content_type"],
        )

    @app.post("/documents/<document_id>/delete")
    def delete_document(document_id):
        document = get_document(document_id)
        get_db().execute("DELETE FROM documents WHERE id = ?", (document_id,))
        get_db().commit()

        file_path = os.path.join(app.config["UPLOAD_FOLDER"], document["stored_filename"])
        if os.path.exists(file_path):
            os.remove(file_path)
        flash("Document deleted.", "success")
        return redirect(url_for("index"))

    @app.errorhandler(413)
    def upload_too_large(_error):
        flash("The upload exceeds the 16 MB limit.", "error")
        return redirect(url_for("index"))

    return app


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_error=None):
    database = g.pop("db", None)
    if database is not None:
        database.close()


def initialize_database(app):
    database_path = app.config["DATABASE"]
    os.makedirs(os.path.dirname(os.path.abspath(database_path)), exist_ok=True)
    connection = sqlite3.connect(database_path)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                stored_filename TEXT NOT NULL,
                content_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                uploaded_at TEXT NOT NULL
            )
            """
        )
        connection.commit()
    finally:
        connection.close()


def get_document(document_id):
    document = get_db().execute(
        "SELECT * FROM documents WHERE id = ?", (document_id,)
    ).fetchone()
    if document is None:
        abort(404)
    return document


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
