# Notes & PYQ Hub

A student web portal built with **Flask**, **SQLite**, and a **glassmorphic CSS UI** to browse, search, filter, and upvote study notes and previous year question papers (PYQs), with a protected admin portal to add subjects, upload files, and manage resources.

## Default Admin Credentials
* **Username:** `new manjunatha project`
* **Password:** `new manjunatha project 123`

*(For production deployments, set `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and `FLASK_SECRET_KEY` as environment variables.)*

## Run Locally
```bash
pip install -r requirements.txt
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

## Deploy on Render
1. Push this `notes_pyq_hub` folder to a GitHub repository.
2. Create a **Web Service** on Render connected to the repository.
3. Set **Build Command** to `pip install -r requirements.txt` and **Start Command** to `gunicorn app:app`.
4. Add environment variables `FLASK_SECRET_KEY`, `ADMIN_USERNAME`, and `ADMIN_PASSWORD`.
