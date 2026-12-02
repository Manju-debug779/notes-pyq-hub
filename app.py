from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "change-this-secret-key"

ELIBRARY_URL = "https://manjusk-notes-pyq-hub.onrender.com"


@app.route("/")
def home():
    return render_template("index.html", elibrary_url=ELIBRARY_URL)


@app.route("/e-library")
def elibrary():
    return render_template("elibrary.html", elibrary_url=ELIBRARY_URL)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        flash("Demo interface only. Database authentication will be added in the next step.", "info")
        return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        flash("Registration page is working as a demo. SQLite3 storage and email OTP will be added next.", "info")
        return redirect(url_for("register"))
    return render_template("register.html")


@app.route("/dashboard/<role>")
def dashboard(role):
    allowed = {"admin", "principal", "hod", "staff", "student"}
    if role not in allowed:
        return redirect(url_for("home"))
    return render_template("dashboard.html", role=role, elibrary_url=ELIBRARY_URL)


if __name__ == "__main__":
    app.run(debug=True)
