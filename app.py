from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import sqlite3, os, datetime
from PIL import Image

APP_NAME = "GramUz"
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_DIR = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_EXT = {"png","jpg","jpeg","webp"}

def allowed(filename):
    return "." in filename and filename.rsplit(".",1)[1].lower() in ALLOWED_EXT

def db():
    conn = sqlite3.connect(os.path.join(BASE_DIR, "data.db"))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = db()
    cur = conn.cursor()
    cur.execute("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS posts(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        image TEXT NOT NULL,
        caption TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS follows(
        follower_id INTEGER NOT NULL,
        followee_id INTEGER NOT NULL,
        PRIMARY KEY(follower_id, followee_id),
        FOREIGN KEY(follower_id) REFERENCES users(id),
        FOREIGN KEY(followee_id) REFERENCES users(id)
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS likes(
        user_id INTEGER NOT NULL,
        post_id INTEGER NOT NULL,
        PRIMARY KEY(user_id, post_id),
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(post_id) REFERENCES posts(id)
    )""")
    cur.execute("""CREATE TABLE IF NOT EXISTS comments(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        post_id INTEGER NOT NULL,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(post_id) REFERENCES posts(id)
    )""")
    conn.commit()
    conn.close()

init_db()

def current_user():
    uid = session.get("user_id")
    if not uid: return None
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE id=?", (uid,))
    u = cur.fetchone()
    conn.close()
    return u

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY","dev_secret_change_me")

@app.context_processor
def inject_globals():
    return {"APP_NAME": APP_NAME, "me": current_user()}

@app.route("/")
def index():
    u = current_user()
    conn = db(); cur = conn.cursor()
    if u:
        cur.execute("""
            SELECT p.*, u.username FROM posts p
            JOIN users u ON u.id = p.user_id
            WHERE p.user_id = ? OR p.user_id IN (
                SELECT followee_id FROM follows WHERE follower_id = ?
            )
            ORDER BY p.created_at DESC
        """, (u["id"], u["id"]))
    else:
        cur.execute("""
            SELECT p.*, u.username FROM posts p
            JOIN users u ON u.id = p.user_id
            ORDER BY p.created_at DESC LIMIT 30
        """)
    posts = cur.fetchall()
    feed = []
    for p in posts:
        cur.execute("SELECT COUNT(*) AS c FROM likes WHERE post_id=?", (p["id"],))
        likes = cur.fetchone()["c"]
        cur.execute("SELECT COUNT(*) AS c FROM comments WHERE post_id=?", (p["id"],))
        comments = cur.fetchone()["c"]
        feed.append((p, likes, comments))
    conn.close()
    return render_template("index.html", feed=feed)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        username = request.form.get("username","").strip()
        password = request.form.get("password","")
        if not email or not username or not password:
            flash("Hamma maydonlarni to'ldiring"); return redirect(url_for("register"))
        conn = db(); cur = conn.cursor()
        try:
            cur.execute("INSERT INTO users(email, username, password) VALUES(?,?,?)",
                        (email, username, generate_password_hash(password)))
            conn.commit()
            flash("Ro'yxatdan o'tdingiz. Endi kiring.")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email yoki username allaqachon mavjud")
        finally:
            conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        conn = db(); cur = conn.cursor()
        cur.execute("SELECT * FROM users WHERE email=?", (email,))
        u = cur.fetchone(); conn.close()
        if not u or not check_password_hash(u["password"], password):
            flash("Noto'g'ri email yoki parol"); return redirect(url_for("login"))
        session["user_id"] = u["id"]
        return redirect(url_for("index"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/new", methods=["GET","POST"])
def new_post():
    u = current_user()
    if not u:
        return redirect(url_for("login"))
    if request.method == "POST":
        f = request.files.get("image")
        caption = request.form.get("caption","").strip()
        if not f or not allowed(f.filename):
            flash("Rasm tanlang (png/jpg/jpeg/webp)"); return redirect(url_for("new_post"))
        filename = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S%f_") + secure_filename(f.filename)
        path = os.path.join(UPLOAD_DIR, filename)
        f.save(path)
        try:
            img = Image.open(path)
            img.thumbnail((1280, 1280))
            img.save(path)
        except Exception:
            pass
        conn = db(); cur = conn.cursor()
        cur.execute("INSERT INTO posts(user_id, image, caption) VALUES(?,?,?)", (u["id"], filename, caption))
        conn.commit(); conn.close()
        return redirect(url_for("index"))
    return render_template("new_post.html")

@app.route("/p/<int:post_id>")
def view_post(post_id):
    conn = db(); cur = conn.cursor()
    cur.execute("""SELECT p.*, u.username FROM posts p
                   JOIN users u ON u.id = p.user_id WHERE p.id=?""", (post_id,))
    p = cur.fetchone()
    if not p: conn.close(); abort(404)
    cur.execute("SELECT COUNT(*) AS c FROM likes WHERE post_id=?", (post_id,))
    likes = cur.fetchone()["c"]
    cur.execute("""SELECT c.*, u.username FROM comments c
                   JOIN users u ON u.id = c.user_id
                   WHERE c.post_id=? ORDER BY c.created_at ASC""", (post_id,))
    comments = cur.fetchall()
    conn.close()
    return render_template("post.html", post=p, likes=likes, comments=comments)

@app.route("/like/<int:post_id>", methods=["POST"])
def like(post_id):
    u = current_user()
    if not u: return redirect(url_for("login"))
    conn = db(); cur = conn.cursor()
    try:
        cur.execute("INSERT INTO likes(user_id, post_id) VALUES(?,?)", (u["id"], post_id))
    except sqlite3.IntegrityError:
        cur.execute("DELETE FROM likes WHERE user_id=? AND post_id=?", (u["id"], post_id))
    conn.commit(); conn.close()
    return redirect(request.referrer or url_for("index"))

@app.route("/comment/<int:post_id>", methods=["POST"])
def comment(post_id):
    u = current_user()
    if not u: return redirect(url_for("login"))
    body = request.form.get("body","").strip()
    if not body: return redirect(request.referrer or url_for("view_post", post_id=post_id))
    conn = db(); cur = conn.cursor()
    cur.execute("INSERT INTO comments(user_id, post_id, body) VALUES(?,?,?)", (u["id"], post_id, body))
    conn.commit(); conn.close()
    return redirect(request.referrer or url_for("view_post", post_id=post_id))

@app.route("/u/<username>")
def profile(username):
    me = current_user()
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username=?", (username,))
    u = cur.fetchone()
    if not u: conn.close(); abort(404)
    cur.execute("SELECT COUNT(*) AS c FROM follows WHERE followee_id=?", (u["id"],))
    followers = cur.fetchone()["c"]
    cur.execute("SELECT COUNT(*) AS c FROM follows WHERE follower_id=?", (u["id"],))
    following = cur.fetchone()["c"]
    cur.execute("SELECT * FROM posts WHERE user_id=? ORDER BY created_at DESC", (u["id"],))
    posts = cur.fetchall()
    is_following = False
    if me:
        cur.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?", (me["id"], u["id"]))
        is_following = cur.fetchone() is not None
    conn.close()
    return render_template("profile.html", user=u, followers=followers, following=following, posts=posts, is_following=is_following)

@app.route("/follow/<username>", methods=["POST"])
def follow(username):
    me = current_user()
    if not me: return redirect(url_for("login"))
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT id FROM users WHERE username=?", (username,))
    u = cur.fetchone()
    if not u: conn.close(); abort(404)
    if me["id"] == u["id"]:
        conn.close(); return redirect(url_for("profile", username=username))
    try:
        cur.execute("INSERT INTO follows(follower_id, followee_id) VALUES(?,?)", (me["id"], u["id"]))
    except sqlite3.IntegrityError:
        cur.execute("DELETE FROM follows WHERE follower_id=? AND followee_id=?", (me["id"], u["id"]))
    conn.commit(); conn.close()
    return redirect(url_for("profile", username=username))

@app.route("/live")
def live():
    return render_template("live.html")

@app.route("/admin/users")
def admin_users():
    me = current_user()
    if not me: return redirect(url_for("login"))
    conn = db(); cur = conn.cursor()
    cur.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1")
    first = cur.fetchone()
    if not first or first["id"] != me["id"]:
        conn.close()
        abort(403)
    cur.execute("SELECT id, email, username, created_at FROM users ORDER BY id DESC")
    users = cur.fetchall(); conn.close()
    return render_template("admin_users.html", users=users)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
