# Document-management-system
# Papertrail Document Manager

A local document management web app built with Flask and SQLite. It supports file uploads, titles, descriptions, categories, search, category filtering, downloads, and deletion.

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

3. Start the app:

   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```

4. Open <http://127.0.0.1:5000>.

The SQLite database and uploaded files are created in the `instance` folder. Uploads are limited to 16 MB and common document/image formats. Set the `SECRET_KEY` environment variable before exposing the app beyond a trusted local machine.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```
