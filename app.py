import os
import uuid
import sqlite3
from functools import wraps
from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, send_from_directory, abort
)
from werkzeug.utils import secure_filename

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "hub.db"))
UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "webp", "doc", "docx", "ppt", "pptx", "txt"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("FLASK_SECRET_KEY", "dev-secret-change-in-production")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "new manjunatha project")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "new manjunatha project 123")

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    db_dir = os.path.dirname(os.path.abspath(DB_PATH))
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    with get_db_connection() as conn:
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM subjects").fetchone()["cnt"]
        if existing == 0:
            default_subjects = [
                ("Operating Systems", "BCA501", "Sem 5"),
                ("Computer Networks", "BCA502", "Sem 5"),
                ("Database Management Systems", "BCA401", "Sem 4"),
                ("Python Programming", "BCA302", "Sem 3"),
                ("Data Structures", "BCA201", "Sem 2"),
            ]
            conn.executemany(
                "INSERT INTO subjects (name, code, semester) VALUES (?, ?, ?)",
                default_subjects,
            )
        conn.commit()

def allowed_file(filename):
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in ALLOWED_EXTENSIONS

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Admin login is required to access that page.", "warning")
            return redirect(url_for("admin_login", next=request.path))
        return f(*args, **kwargs)
    return decorated_function

@app.context_processor
def inject_globals():
    return {
        "is_admin": bool(session.get("is_admin")),
        "admin_name": session.get("admin_username", ADMIN_USERNAME),
    }

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    subject_id = request.args.get("subject_id", "").strip()
    rtype = request.args.get("type", "").strip()
    year = request.args.get("year", "").strip()
    sort = request.args.get("sort", "newest").strip()

    with get_db_connection() as conn:
        subjects = conn.execute("SELECT * FROM subjects ORDER BY semester, name").fetchall()
        years_rows = conn.execute("SELECT DISTINCT year FROM resources WHERE year IS NOT NULL ORDER BY year DESC").fetchall()
        years = [r["year"] for r in years_rows]

        sql = """
            SELECT r.*, s.name AS subject_name, s.code AS subject_code, s.semester AS subject_semester
            FROM resources r
            JOIN subjects s ON r.subject_id = s.id
            WHERE 1=1
        """
        params = []

        if q:
            sql += " AND (r.title LIKE ? OR r.description LIKE ? OR s.name LIKE ? OR s.code LIKE ?)"
            like_q = f"%{q}%"
            params.extend([like_q, like_q, like_q, like_q])

        if subject_id.isdigit():
            sql += " AND r.subject_id = ?"
            params.append(int(subject_id))

        if rtype in ("Notes", "PYQ"):
            sql += " AND r.resource_type = ?"
            params.append(rtype)

        if year.isdigit():
            sql += " AND r.year = ?"
            params.append(int(year))

        if sort == "upvotes":
            sql += " ORDER BY r.upvotes DESC, r.created_at DESC"
        elif sort == "oldest":
            sql += " ORDER BY r.created_at ASC"
        else:
            sql += " ORDER BY r.created_at DESC"

        resources = conn.execute(sql, params).fetchall()

        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_count,
                SUM(CASE WHEN resource_type = 'Notes' THEN 1 ELSE 0 END) AS notes_count,
                SUM(CASE WHEN resource_type = 'PYQ' THEN 1 ELSE 0 END) AS pyq_count
            FROM resources
            """
        ).fetchone()

    return render_template(
        "index.html",
        resources=resources,
        subjects=subjects,
        years=years,
        stats=stats,
        filters={"q": q, "subject_id": subject_id, "type": rtype, "year": year, "sort": sort},
    )

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("is_admin"):
        return redirect(url_for("index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["is_admin"] = True
            session["admin_username"] = username
            flash("Welcome back, Admin!", "success")
            next_url = request.args.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect(url_for("index"))
        else:
            flash("Invalid admin username or password.", "danger")

    return render_template("admin_login.html")

@app.route("/admin/logout", methods=["POST"])
@login_required
def admin_logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/add", methods=["GET", "POST"])
@login_required
def add_resource():
    with get_db_connection() as conn:
        subjects = conn.execute("SELECT * FROM subjects ORDER BY semester, name").fetchall()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject_id = request.form.get("subject_id", "").strip()
        resource_type = request.form.get("resource_type", "").strip()
        year_raw = request.form.get("year", "").strip()
        description = request.form.get("description", "").strip()
        file = request.files.get("file")

        if not title or not subject_id.isdigit() or resource_type not in ("Notes", "PYQ"):
            flash("Please fill in all required fields properly.", "danger")
            return render_template("add_resource.html", subjects=subjects)

        if not file or file.filename == "":
            flash("Please choose a file to upload.", "danger")
            return render_template("add_resource.html", subjects=subjects)

        if not allowed_file(file.filename):
            flash("Unsupported file type. Allowed: PDF, images, DOC/DOCX, PPT/PPTX, TXT.", "danger")
            return render_template("add_resource.html", subjects=subjects)

        year_val = int(year_raw) if year_raw.isdigit() else None
        original_name = secure_filename(file.filename)
        ext = original_name.rsplit(".", 1)[1].lower() if "." in original_name else ""
        stored_name = f"{uuid.uuid4().hex}.{ext}" if ext else uuid.uuid4().hex

        os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
        save_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_name)
        file.save(save_path)

        with get_db_connection() as conn:
            subj = conn.execute("SELECT id FROM subjects WHERE id = ?", (int(subject_id),)).fetchone()
            if not subj:
                flash("Selected subject does not exist.", "danger")
                return render_template("add_resource.html", subjects=subjects)

            conn.execute(
                """
                INSERT INTO resources (subject_id, title, resource_type, year, description, file_path, original_filename)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (int(subject_id), title, resource_type, year_val, description, stored_name, original_name),
            )
            conn.commit()

        flash(f'"{{title}}" uploaded successfully!', "success")
        return redirect(url_for("index"))

    return render_template("add_resource.html", subjects=subjects)

@app.route("/add-subject", methods=["GET", "POST"])
@login_required
def add_subject():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        code = request.form.get("code", "").strip()
        semester = request.form.get("semester", "").strip()

        if not name:
            flash("Subject name is required.", "danger")
            return render_template("add_subject.html")

        try:
            with get_db_connection() as conn:
                conn.execute(
                    "INSERT INTO subjects (name, code, semester) VALUES (?, ?, ?)",
                    (name, code, semester),
                )
                conn.commit()
            flash(f'Subject "{{name}}" added!', "success")
            return redirect(url_for("add_resource"))
        except sqlite3.IntegrityError:
            flash(f'Subject "{{name}}" already exists.', "warning")

    return render_template("add_subject.html")

@app.route("/upvote/<int:resource_id>", methods=["POST"])
def upvote_resource(resource_id):
    with get_db_connection() as conn:
        res = conn.execute("SELECT id FROM resources WHERE id = ?", (resource_id,)).fetchone()
        if not res:
            abort(404)
        conn.execute(
            "UPDATE resources SET upvotes = upvotes + 1 WHERE id = ?",
            (resource_id,),
        )
        conn.commit()

    referer = request.headers.get("Referer")
    if referer and referer.startswith(request.host_url):
        return redirect(referer)
    return redirect(url_for("index"))

@app.route("/delete/<int:resource_id>", methods=["POST"])
@login_required
def delete_resource(resource_id):
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT file_path, title FROM resources WHERE id = ?", (resource_id,)
        ).fetchone()
        if not row:
            abort(404)

        file_full_path = os.path.join(app.config["UPLOAD_FOLDER"], row["file_path"])
        if os.path.exists(file_full_path):
            try:
                os.remove(file_full_path)
            except OSError:
                pass

        conn.execute("DELETE FROM resources WHERE id = ?", (resource_id,))
        conn.commit()

    flash(f'Deleted "{{row["title"]}}".', "info")
    return redirect(url_for("index"))

@app.route("/files/<path:filename>")
def serve_file(filename):
    safe_name = os.path.basename(filename)
    full_path = os.path.join(app.config["UPLOAD_FOLDER"], safe_name)
    if not os.path.isfile(full_path):
        abort(404)
    download = request.args.get("download") == "1"
    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        safe_name,
        as_attachment=download,
    )

init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
