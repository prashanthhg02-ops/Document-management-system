import io
import os
import sqlite3
import tempfile
import unittest

from app import create_app


class DocumentManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = os.path.join(self.temp_dir.name, "test.sqlite")
        self.uploads = os.path.join(self.temp_dir.name, "uploads")
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test",
                "DATABASE": self.database,
                "UPLOAD_FOLDER": self.uploads,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def upload(self, filename="brief.pdf", **fields):
        data = {
            "file": (io.BytesIO(b"sample document"), filename),
            **fields,
        }
        return self.client.post(
            "/documents", data=data, content_type="multipart/form-data"
        )

    def query_database(self, query, parameters=()):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(query, parameters).fetchone()
        finally:
            connection.close()

    def test_upload_search_download_and_delete(self):
        response = self.upload(
            title="Quarterly Brief",
            category="Reports",
            description="Q4 summary",
        )
        self.assertEqual(response.status_code, 302)

        results = self.client.get("/?q=Quarterly&category=Reports")
        self.assertEqual(results.status_code, 200)
        self.assertIn(b"Quarterly Brief", results.data)

        document = self.query_database("SELECT id, stored_filename FROM documents")
        document_id, stored_filename = document

        download = self.client.get(f"/documents/{document_id}/download")
        self.assertEqual(download.status_code, 200)
        self.assertEqual(download.data, b"sample document")
        download.close()

        deleted = self.client.post(f"/documents/{document_id}/delete")
        self.assertEqual(deleted.status_code, 302)
        self.assertFalse(os.path.exists(os.path.join(self.uploads, stored_filename)))

        count = self.query_database("SELECT COUNT(*) FROM documents")[0]
        self.assertEqual(count, 0)

    def test_rejects_unsupported_file_type(self):
        self.upload(filename="payload.exe")
        count = self.query_database("SELECT COUNT(*) FROM documents")[0]
        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
