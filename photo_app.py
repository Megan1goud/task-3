import os, secrets, sqlite3, uuid
from flask import Flask, abort, flash, g, redirect, render_template, request, send_from_directory, session, url_for
from jinja2 import DictLoader
from PIL import Image, ImageDraw, ImageFont, ImageOps
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
UPLOADS = os.path.join(app.root_path, "uploads")
os.makedirs(UPLOADS, exist_ok=True)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT UNIQUE COLLATE NOCASE,password TEXT);
CREATE TABLE IF NOT EXISTS photos(id INTEGER PRIMARY KEY,user_id INTEGER,file TEXT,caption TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS comments(id INTEGER PRIMARY KEY,photo_id INTEGER,user_id INTEGER,body TEXT);
"""

PAGES = {
"base": r"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{% block title %}Frame — Photo sharing{% endblock %}</title>
<style>
:root{--bg:#f6f7f4;--card:#fff;--ink:#202820;--muted:#778078;--line:#e5e9e4;--green:#426b55;--pale:#e2eee5;--shadow:0 12px 34px #1b33200c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,system-ui,-apple-system,"Segoe UI",sans-serif}a{color:inherit;text-decoration:none}
nav{height:74px;background:#ffffffed;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;padding:0 max(5vw,22px);position:sticky;top:0;z-index:5;backdrop-filter:blur(12px)}
.brand{font-size:27px;font-weight:850;letter-spacing:-1.7px}.brand span{color:var(--green)}.links{display:flex;align-items:center;gap:22px;font-size:14px;font-weight:650}.links a:hover{color:var(--green)}
.wrap{max-width:1120px;margin:auto;padding:46px 24px 76px}.eyebrow{font-size:11px;letter-spacing:2px;text-transform:uppercase;color:var(--green);font-weight:850}.heading{font-size:clamp(34px,5vw,48px);letter-spacing:-2px;line-height:1.05;margin:10px 0}.sub{color:var(--muted);line-height:1.6;margin:8px 0 0}.topline{display:flex;justify-content:space-between;align-items:end;gap:20px;margin-bottom:30px}.count{font-size:13px;color:var(--muted)}
.btn{display:inline-flex;align-items:center;justify-content:center;border:0;border-radius:999px;padding:12px 19px;background:var(--green);color:white!important;font:inherit;font-size:14px;font-weight:750;cursor:pointer}.btn:hover{background:#31513f}.light{background:var(--pale);color:var(--green)!important}.light:hover{background:#d2e3d6}
.gallery{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px}.card{background:var(--card);border:1px solid var(--line);border-radius:18px;overflow:hidden;box-shadow:var(--shadow);transition:.2s}.card:hover{transform:translateY(-4px);box-shadow:0 18px 40px #1b332018}.card img{width:100%;aspect-ratio:4/4.5;object-fit:cover;display:block;background:#e7ece7}.meta{padding:15px 16px}.meta strong{font-size:14px}.meta p{font-size:13px;color:var(--muted);margin:7px 0 0;line-height:1.5}
.empty{background:white;border:1px dashed #cbd5cc;border-radius:22px;text-align:center;padding:65px 20px}.empty .symbol{font-size:44px}.empty h2{margin:12px 0 5px}.empty p{color:var(--muted);margin:0 0 20px}
.panel{max-width:560px;margin:8px auto;background:white;border:1px solid var(--line);border-radius:22px;padding:30px;box-shadow:var(--shadow)}.panel h1{font-size:31px;letter-spacing:-1.2px;margin:8px 0}.field{margin:18px 0}.field label{display:block;font-size:13px;font-weight:750;margin-bottom:8px}.field input,.field textarea{width:100%;border:1px solid #dce3dc;border-radius:12px;padding:13px 14px;font:inherit;background:#fbfcfb;outline:none}.field input:focus,.field textarea:focus{border-color:var(--green);box-shadow:0 0 0 3px #426b551a}.field textarea{min-height:100px;resize:vertical}.hint{font-size:12px;color:var(--muted);margin-top:7px}
.flash{padding:13px 16px;border-radius:12px;background:#fff2d8;color:#76520d;margin-bottom:18px;font-size:14px}
.profile{display:flex;align-items:center;gap:18px;margin-bottom:30px}.avatar{width:70px;height:70px;border-radius:50%;background:var(--pale);color:var(--green);display:grid;place-items:center;font-size:27px;font-weight:850}
.photo-layout{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(280px,.7fr);gap:28px;align-items:start}.hero{width:100%;max-height:720px;object-fit:contain;border-radius:18px;background:#e8ece8}.comments{background:white;border:1px solid var(--line);border-radius:18px;padding:22px}.comments h2{margin:0 0 16px}.comment{padding:13px 0;border-bottom:1px solid var(--line);font-size:14px;line-height:1.5}.comment strong{display:block;font-size:13px;margin-bottom:4px}.muted{color:var(--muted)}footer{text-align:center;color:#929a93;font-size:12px;padding:26px;border-top:1px solid var(--line)}
@media(max-width:760px){nav{height:66px;padding:0 17px}.links{gap:10px;font-size:12px}.wrap{padding:30px 16px 55px}.gallery{grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.topline{align-items:start;flex-direction:column}.photo-layout{grid-template-columns:1fr}.panel{padding:23px 18px}}
@media(max-width:430px){.gallery{grid-template-columns:1fr}.card img{aspect-ratio:1.1}.brand{font-size:22px}}
</style></head><body>
<nav><a class="brand" href="{{ url_for('gallery') }}">frame<span>.</span></a><div class="links"><a href="{{ url_for('gallery') }}">Explore</a>{% if session.user %}<a href="{{ url_for('upload') }}">Upload</a><a href="{{ url_for('profile',name=session.user) }}">My profile</a><form method="post" action="{{ url_for('logout') }}" style="margin:0"><input type="hidden" name="csrf" value="{{ csrf() }}"><button class="btn light">Log out</button></form>{% else %}<a class="btn" href="{{ url_for('login') }}">Log in / Join</a>{% endif %}</div></nav>
<main class="wrap">{% for m in get_flashed_messages() %}<div class="flash">{{ m }}</div>{% endfor %}{% block body %}{% endblock %}</main><footer>FRAME — A little space for the moments worth keeping.</footer></body></html>""",
"grid": r"""{% extends "base" %}{% block body %}<div class="topline"><div><div class="eyebrow">Community moments</div><h1 class="heading">{{ title }}</h1><p class="sub">A collection of moments shared by the community.</p></div><div class="count">{{ photos|length }} photo{% if photos|length != 1 %}s{% endif %}</div></div>
{% if photos %}<div class="gallery">{% for p in photos %}<a class="card" href="{{ url_for('photo',pid=p.id) }}"><img src="{{ url_for('image',name=p.file) }}" alt="{{ p.caption or 'Shared photo' }}"><div class="meta"><strong>@{{ p.name }}</strong><p>{{ p.caption or 'A moment worth sharing.' }}</p></div></a>{% endfor %}</div>
{% else %}<div class="empty"><div class="symbol">▧</div><h2>No photos yet</h2><p>Be the first to share a moment with the community.</p>{% if session.user %}<a class="btn" href="{{ url_for('upload') }}">Upload your first photo</a>{% else %}<a class="btn" href="{{ url_for('login') }}">Create an account</a>{% endif %}</div>{% endif %}{% endblock %}""",
"login": r"""{% extends "base" %}{% block title %}Join Frame{% endblock %}{% block body %}<div class="panel"><div class="eyebrow">Welcome to Frame</div><h1>Make room for moments.</h1><p class="sub">Log in or create an account to share photos and join the conversation.</p><form method="post"><input type="hidden" name="csrf" value="{{ csrf() }}"><div class="field"><label>Username</label><input name="name" required minlength="3" maxlength="20" placeholder="your_username"></div><div class="field"><label>Password</label><input type="password" name="password" required minlength="8" placeholder="At least 8 characters"></div><button class="btn" name="action" value="login">Log in</button> <button class="btn light" name="action" value="register">Create account</button><p class="hint">Username: 3–20 letters, numbers or underscores. Password: at least 8 characters.</p></form></div>{% endblock %}""",
"upload": r"""{% extends "base" %}{% block title %}Share a photo · Frame{% endblock %}{% block body %}<div class="panel"><div class="eyebrow">Your moment, your story</div><h1>Share a photo</h1><p class="sub">Choose an image and add a caption. Your username will be added as a subtle watermark.</p><form method="post" enctype="multipart/form-data"><input type="hidden" name="csrf" value="{{ csrf() }}"><div class="field"><label>Choose image</label><input type="file" name="photo" accept="image/png,image/jpeg,image/webp" required><div class="hint">JPG, PNG or WEBP · Maximum 8 MB</div></div><div class="field"><label>Caption</label><textarea name="caption" maxlength="200" placeholder="What is the story behind this photo?"></textarea></div><button class="btn">Publish photo ↗</button></form></div>{% endblock %}""",
"photo": r"""{% extends "base" %}{% block title %}Photo · Frame{% endblock %}{% block body %}<div class="photo-layout"><div><img class="hero" src="{{ url_for('image',name=p.file) }}" alt="{{ p.caption or 'Shared photo' }}"><h1 class="heading" style="font-size:27px;margin-top:20px">{{ p.caption or 'A moment worth sharing.' }}</h1><p class="muted">Shared by <a href="{{ url_for('profile',name=p.name) }}"><strong>@{{ p.name }}</strong></a></p></div><aside class="comments"><h2>Comments ({{ comments|length }})</h2>{% for c in comments %}<div class="comment"><strong>@{{ c.name }}</strong>{{ c.body }}</div>{% else %}<p class="muted">No comments yet. Start the conversation.</p>{% endfor %}{% if session.user %}<form method="post" style="margin-top:20px"><input type="hidden" name="csrf" value="{{ csrf() }}"><div class="field"><label>Add a comment</label><textarea name="body" maxlength="500" required placeholder="Write something kind..."></textarea></div><button class="btn">Post comment</button></form>{% else %}<p class="muted">Log in to join the conversation.</p><a class="btn" href="{{ url_for('login') }}">Log in</a>{% endif %}</aside></div>{% endblock %}"""
}
app.jinja_loader = DictLoader(PAGES)

def db():
    if "db" not in g:
        g.db = sqlite3.connect(os.path.join(app.root_path, "photos.db"))
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db

@app.teardown_appcontext
def close(_):
    if "db" in g:
        g.db.close()

def csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]
app.jinja_env.globals["csrf"] = csrf

@app.before_request
def check_csrf():
    if request.method == "POST" and (not session.get("csrf") or request.form.get("csrf") != session.get("csrf")):
        abort(400)

def save_watermarked(stream, username):
    img = ImageOps.exif_transpose(Image.open(stream)).convert("RGBA")
    img.thumbnail((1600, 1600))
    layer = Image.new("RGBA", img.size)
    font = ImageFont.load_default(size=max(14, img.width // 30))
    ImageDraw.Draw(layer).text((img.width-12,img.height-12),f"@{username}",font=font,anchor="rb",fill=(255,255,255,190),stroke_width=2,stroke_fill=(0,0,0,180))
    filename = f"watermarked_img_{uuid.uuid4().hex}.jpg"
    Image.alpha_composite(img,layer).convert("RGB").save(os.path.join(UPLOADS,filename),quality=90)
    return filename

@app.route("/")
def gallery():
    photos = db().execute("SELECT photos.*,users.name FROM photos JOIN users ON users.id=photos.user_id ORDER BY photos.id DESC").fetchall()
    return render_template("grid",title="Discover photos",photos=photos)

@app.route("/u/<name>")
def profile(name):
    user = db().execute("SELECT * FROM users WHERE name=?",(name,)).fetchone()
    if not user: abort(404)
    photos = db().execute("SELECT photos.*,users.name FROM photos JOIN users ON users.id=photos.user_id WHERE user_id=? ORDER BY photos.id DESC",(user["id"],)).fetchall()
    return render_template("grid",title=f"@{user['name']}'s gallery",photos=photos)

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        password=request.form.get("password","")
        user=db().execute("SELECT * FROM users WHERE name=?",(name,)).fetchone()
        if request.form.get("action")=="register":
            valid=3<=len(name)<=20 and len(password)>=8 and name.replace("_","a").isalnum()
            if user or not valid:
                flash("Username is taken or details are invalid. Use 3–20 letters, numbers or underscores and an 8-character password.")
                return redirect(url_for("login"))
            with db():
                uid=db().execute("INSERT INTO users(name,password) VALUES(?,?)",(name,generate_password_hash(password))).lastrowid
        elif user and check_password_hash(user["password"],password):
            uid,name=user["id"],user["name"]
        else:
            flash("Wrong username or password.")
            return redirect(url_for("login"))
        session.clear()
        session.update(uid=uid,user=name)
        return redirect(url_for("gallery"))
    return render_template("login")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("gallery"))

@app.route("/upload",methods=["GET","POST"])
def upload():
    if "uid" not in session: return redirect(url_for("login"))
    if request.method=="POST":
        photo_file=request.files.get("photo")
        if not photo_file or not photo_file.filename:
            flash("Choose an image to upload.")
            return redirect(url_for("upload"))
        try: filename=save_watermarked(photo_file.stream,session["user"])
        except (OSError,ValueError,Image.DecompressionBombError):
            flash("Couldn't read that image. Try a JPG, PNG or WEBP.")
            return redirect(url_for("upload"))
        with db():
            db().execute("INSERT INTO photos(user_id,file,caption) VALUES(?,?,?)",(session["uid"],filename,request.form.get("caption","").strip()[:200]))
        flash("Your photo has been published.")
        return redirect(url_for("gallery"))
    return render_template("upload")

@app.route("/photo/<int:pid>",methods=["GET","POST"])
def photo(pid):
    p=db().execute("SELECT photos.*,users.name FROM photos JOIN users ON users.id=photos.user_id WHERE photos.id=?",(pid,)).fetchone()
    if not p: abort(404)
    if request.method=="POST":
        body=request.form.get("body","").strip()[:500]
        if "uid" in session and body:
            with db(): db().execute("INSERT INTO comments(photo_id,user_id,body) VALUES(?,?,?)",(pid,session["uid"],body))
        return redirect(url_for("photo",pid=pid))
    comments=db().execute("SELECT comments.body,users.name FROM comments JOIN users ON users.id=comments.user_id WHERE photo_id=? ORDER BY comments.id",(pid,)).fetchall()
    return render_template("photo",p=p,comments=comments)

@app.route("/uploads/<name>")
def image(name):
    return send_from_directory(UPLOADS,name)

if __name__=="__main__":
    app.run(debug=False)
