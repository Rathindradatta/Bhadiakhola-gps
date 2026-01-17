
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from pathlib import Path
from datetime import datetime

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "school.db"

app = Flask(__name__)
app.secret_key = "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET"

SCHOOL = {
    "name_bn": "ভাদিয়াখোলা সরকারি প্রাথমিক বিদ্যালয়",
    "name_en": "Bhadiakhola Govt. Primary School",
    "address_bn": "ভাদিয়াখোলা, পো: মালূচী, থানা: হরিরামপুর, মানিকগঞ্জ।",
    "address_en": "Bhadiakhola, PO: Maluchi, Harirampur, Manikganj.",
}

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS notices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS admission_info (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            content_bn TEXT NOT NULL,
            content_en TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS teachers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name_bn TEXT NOT NULL,
            name_en TEXT NOT NULL,
            designation_bn TEXT NOT NULL,
            designation_en TEXT NOT NULL,
            phone TEXT,
            photo_url TEXT
        );
    """)

    # default admin
    cur.execute("SELECT COUNT(*) as c FROM admins;")
    if cur.fetchone()["c"] == 0:
        cur.execute(
            "INSERT INTO admins(username, password_hash) VALUES(?, ?)",
            ("admin", generate_password_hash("admin1234"))
        )

    # default admission info
    cur.execute("SELECT COUNT(*) as c FROM admission_info;")
    if cur.fetchone()["c"] == 0:
        cur.execute(
            "INSERT INTO admission_info(id, content_bn, content_en, updated_at) VALUES(1,?,?,?)",
            (
                "ভর্তি সংক্রান্ত তথ্য এখানে যুক্ত করুন।\nযেমন: ভর্তি সময়, প্রয়োজনীয় কাগজপত্র, যোগাযোগ নম্বর।",
                "Add admission information here.\nE.g., admission period, required documents, contact number.",
                datetime.now().strftime("%Y-%m-%d %H:%M")
            )
        )

    conn.commit()
    conn.close()

def is_logged_in():
    return session.get("admin_user") is not None

@app.before_request
def ensure_db():
    if not DB_PATH.exists():
        init_db()

# -------- Public --------
@app.get("/")
def home():
    conn = db()
    notices = conn.execute(
        "SELECT id, title, created_at FROM notices ORDER BY id DESC LIMIT 5"
    ).fetchall()
    conn.close()
    return render_template("index.html", SCHOOL=SCHOOL, notices=notices)

@app.get("/about")
def about():
    return render_template("about.html", SCHOOL=SCHOOL)

@app.get("/notices")
def notices():
    conn = db()
    items = conn.execute(
        "SELECT id, title, body, created_at FROM notices ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return render_template("notices.html", SCHOOL=SCHOOL, notices=items)

@app.get("/contact")
def contact():
    return render_template("contact.html", SCHOOL=SCHOOL)

@app.get("/admission")
def admission():
    conn = db()
    info = conn.execute("SELECT * FROM admission_info WHERE id=1").fetchone()
    conn.close()
    return render_template("admission.html", SCHOOL=SCHOOL, info=info)

@app.get("/teachers")
def teachers():
    conn = db()
    items = conn.execute("SELECT * FROM teachers ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("teachers.html", SCHOOL=SCHOOL, teachers=items)

# -------- Admin --------
@app.get("/admin/login")
def admin_login():
    return render_template("admin_login.html", SCHOOL=SCHOOL)

@app.post("/admin/login")
def admin_login_post():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    conn = db()
    admin = conn.execute("SELECT * FROM admins WHERE username=?", (username,)).fetchone()
    conn.close()
    if admin and check_password_hash(admin["password_hash"], password):
        session["admin_user"] = username
        return redirect(url_for("admin_dashboard"))
    flash("ভুল ইউজারনেম বা পাসওয়ার্ড।", "error")
    return redirect(url_for("admin_login"))

@app.get("/admin/logout")
def admin_logout():
    session.pop("admin_user", None)
    return redirect(url_for("home"))

@app.get("/admin")
def admin_dashboard():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    items = conn.execute(
        "SELECT id, title, body, created_at FROM notices ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return render_template(
        "admin_dashboard.html",
        SCHOOL=SCHOOL,
        notices=items,
        admin_user=session["admin_user"]
    )

@app.get("/admin/notices/new")
def admin_notice_new():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    return render_template("admin_notice_form.html", SCHOOL=SCHOOL, mode="new", notice=None)

@app.post("/admin/notices/new")
def admin_notice_new_post():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    if not title or not body:
        flash("শিরোনাম ও বিস্তারিত লিখুন।", "error")
        return redirect(url_for("admin_notice_new"))
    conn = db()
    conn.execute(
        "INSERT INTO notices(title, body, created_at) VALUES(?,?,?)",
        (title, body, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    conn.commit()
    conn.close()
    flash("নোটিশ যোগ হয়েছে ✅", "ok")
    return redirect(url_for("admin_dashboard"))

@app.get("/admin/notices/edit/<int:notice_id>")
def admin_notice_edit(notice_id):
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    notice = conn.execute("SELECT * FROM notices WHERE id=?", (notice_id,)).fetchone()
    conn.close()
    if not notice:
        flash("নোটিশ পাওয়া যায়নি।", "error")
        return redirect(url_for("admin_dashboard"))
    return render_template("admin_notice_form.html", SCHOOL=SCHOOL, mode="edit", notice=notice)

@app.post("/admin/notices/edit/<int:notice_id>")
def admin_notice_edit_post(notice_id):
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    title = request.form.get("title", "").strip()
    body = request.form.get("body", "").strip()
    if not title or not body:
        flash("শিরোনাম ও বিস্তারিত লিখুন।", "error")
        return redirect(url_for("admin_notice_edit", notice_id=notice_id))
    conn = db()
    conn.execute("UPDATE notices SET title=?, body=? WHERE id=?", (title, body, notice_id))
    conn.commit()
    conn.close()
    flash("নোটিশ আপডেট হয়েছে ✅", "ok")
    return redirect(url_for("admin_dashboard"))

@app.post("/admin/notices/delete/<int:notice_id>")
def admin_notice_delete(notice_id):
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    conn.execute("DELETE FROM notices WHERE id=?", (notice_id,))
    conn.commit()
    conn.close()
    flash("নোটিশ ডিলিট হয়েছে ✅", "ok")
    return redirect(url_for("admin_dashboard"))

# Admission admin
@app.get("/admin/admission")
def admin_admission():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    info = conn.execute("SELECT * FROM admission_info WHERE id=1").fetchone()
    conn.close()
    return render_template("admin_admission.html", SCHOOL=SCHOOL, info=info, admin_user=session["admin_user"])

@app.post("/admin/admission")
def admin_admission_post():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    content_bn = request.form.get("content_bn", "").strip()
    content_en = request.form.get("content_en", "").strip()
    if not content_bn or not content_en:
        flash("বাংলা ও ইংরেজি—দুইটা তথ্যই লিখুন।", "error")
        return redirect(url_for("admin_admission"))
    conn = db()
    conn.execute(
        "UPDATE admission_info SET content_bn=?, content_en=?, updated_at=? WHERE id=1",
        (content_bn, content_en, datetime.now().strftime("%Y-%m-%d %H:%M"))
    )
    conn.commit()
    conn.close()
    flash("Admission তথ্য আপডেট হয়েছে ✅", "ok")
    return redirect(url_for("admin_dashboard"))

# Teachers admin
@app.get("/admin/teachers")
def admin_teachers():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    items = conn.execute("SELECT * FROM teachers ORDER BY id ASC").fetchall()
    conn.close()
    return render_template("admin_teachers.html", SCHOOL=SCHOOL, teachers=items, admin_user=session["admin_user"])

@app.get("/admin/teachers/new")
def admin_teacher_new():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    return render_template("admin_teacher_form.html", SCHOOL=SCHOOL, mode="new", teacher=None)

@app.post("/admin/teachers/new")
def admin_teacher_new_post():
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    name_bn = request.form.get("name_bn","").strip()
    name_en = request.form.get("name_en","").strip()
    des_bn = request.form.get("designation_bn","").strip()
    des_en = request.form.get("designation_en","").strip()
    phone = request.form.get("phone","").strip()
    photo_url = request.form.get("photo_url","").strip()
    if not (name_bn and name_en and des_bn and des_en):
        flash("নাম/পদবি (বাংলা+ইংরেজি) অবশ্যই দিতে হবে।", "error")
        return redirect(url_for("admin_teacher_new"))
    conn = db()
    conn.execute(
        "INSERT INTO teachers(name_bn, name_en, designation_bn, designation_en, phone, photo_url) VALUES(?,?,?,?,?,?)",
        (name_bn, name_en, des_bn, des_en, phone or None, photo_url or None)
    )
    conn.commit()
    conn.close()
    flash("শিক্ষক যুক্ত হয়েছে ✅", "ok")
    return redirect(url_for("admin_teachers"))

@app.get("/admin/teachers/edit/<int:teacher_id>")
def admin_teacher_edit(teacher_id):
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    teacher = conn.execute("SELECT * FROM teachers WHERE id=?", (teacher_id,)).fetchone()
    conn.close()
    if not teacher:
        flash("Teacher পাওয়া যায়নি।", "error")
        return redirect(url_for("admin_teachers"))
    return render_template("admin_teacher_form.html", SCHOOL=SCHOOL, mode="edit", teacher=teacher)

@app.post("/admin/teachers/edit/<int:teacher_id>")
def admin_teacher_edit_post(teacher_id):
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    name_bn = request.form.get("name_bn","").strip()
    name_en = request.form.get("name_en","").strip()
    des_bn = request.form.get("designation_bn","").strip()
    des_en = request.form.get("designation_en","").strip()
    phone = request.form.get("phone","").strip()
    photo_url = request.form.get("photo_url","").strip()
    if not (name_bn and name_en and des_bn and des_en):
        flash("নাম/পদবি (বাংলা+ইংরেজি) অবশ্যই দিতে হবে।", "error")
        return redirect(url_for("admin_teacher_edit", teacher_id=teacher_id))
    conn = db()
    conn.execute(
        "UPDATE teachers SET name_bn=?, name_en=?, designation_bn=?, designation_en=?, phone=?, photo_url=? WHERE id=?",
        (name_bn, name_en, des_bn, des_en, phone or None, photo_url or None, teacher_id)
    )
    conn.commit()
    conn.close()
    flash("Teacher আপডেট হয়েছে ✅", "ok")
    return redirect(url_for("admin_teachers"))

@app.post("/admin/teachers/delete/<int:teacher_id>")
def admin_teacher_delete(teacher_id):
    if not is_logged_in():
        return redirect(url_for("admin_login"))
    conn = db()
    conn.execute("DELETE FROM teachers WHERE id=?", (teacher_id,))
    conn.commit()
    conn.close()
    flash("Teacher ডিলিট হয়েছে ✅", "ok")
    return redirect(url_for("admin_teachers"))

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
