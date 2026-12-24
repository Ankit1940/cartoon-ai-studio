import os
import uuid
import shutil
from pathlib import Path
from flask import Flask, render_template_string, request, jsonify, url_for, session, redirect, send_file, abort
from werkzeug.utils import secure_filename
from magic_hour import Client
from auth_routes import auth
from database import get_db

app = Flask(__name__)
app.register_blueprint(auth)
app.secret_key = os.environ["FLASK_SECRET_KEY"]
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024

OUTPUT_DIR = Path("private_generated")
UPLOAD_DIR = Path("uploads")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="manifest" href="/static/manifest.json">
<meta name="theme-color" content="#090b14">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<link rel="apple-touch-icon" href="/static/icon-192.png">
<title>Cartoon AI Studio</title>
<style>
*{box-sizing:border-box}
body{margin:0;background:#090b14;color:#fff;font-family:Arial,sans-serif}
header{padding:20px;background:#111525;border-bottom:1px solid #292e40}
.logo{font-size:23px;font-weight:bold;color:#a78bfa}
.logo span{color:#fff}
main{max-width:650px;margin:auto;padding:22px 17px}
h1{font-size:29px;margin-bottom:8px}
.sub{color:#9ba3b8;line-height:1.5}
.tabs{display:flex;gap:10px;margin:25px 0}
.tab{flex:1;padding:14px 8px;border-radius:12px;background:#191f30;color:#aaa;border:1px solid #343b51;font-size:14px}
.tab.active{background:#713ee8;color:white;border-color:#9a75ff}
.panel{background:#131827;border:1px solid #293248;border-radius:17px;padding:18px}
label{display:block;margin:18px 0 9px;font-size:14px;color:#d8dbea}
textarea{width:100%;height:135px;background:#090e1a;border:1px solid #343d55;border-radius:12px;padding:14px;color:white;font-size:15px;resize:vertical}
input[type=file]{width:100%;padding:13px;background:#090e1a;border:1px dashed #65708a;border-radius:12px;color:#aaa}
select{width:100%;padding:14px;background:#090e1a;color:white;border:1px solid #343d55;border-radius:10px}
button{cursor:pointer}
.generate{width:100%;padding:17px;margin-top:23px;background:linear-gradient(100deg,#713ee8,#b044d8);border:0;border-radius:12px;color:white;font-weight:bold;font-size:16px}
.preview{display:none;width:100%;max-height:260px;object-fit:contain;margin-top:15px;border-radius:12px;background:#080b13}
.note{font-size:12px;color:#929bb0;margin-top:15px;line-height:1.5}
#status{white-space:pre-wrap;color:#c4b5fd;margin-top:18px;line-height:1.5}
#result video{width:100%;margin-top:18px;border-radius:12px}
#result a{display:inline-block;color:#c4b5fd;margin-top:12px}
footer{text-align:center;padding:25px;color:#687086;font-size:12px}

.topbar{display:flex;align-items:center;justify-content:space-between;padding:15px 20px}
.menu-wrap{position:relative}
.menu-btn{background:#202941;color:white;border:1px solid #39445e;border-radius:10px;width:43px;height:43px;font-size:28px;line-height:1}
.dropdown{display:none;position:absolute;right:0;top:50px;min-width:150px;background:#171f32;border:1px solid #39445e;border-radius:12px;padding:7px;z-index:100}
.dropdown.show{display:block}
.dropdown button{width:100%;padding:12px;text-align:left;background:transparent;color:white;border:0;border-radius:8px;font-size:15px}

.dropdown a{display:block;padding:12px;color:white;text-decoration:none;border-radius:8px;font-size:15px}
.dropdown a:hover{background:#303b56}
.dropdown button:hover{background:#303b56}

</style>
</head>
<body>
<header class="topbar">
<div class="logo">✦ Cartoon <span>AI Studio</span></div>
<div class="menu-wrap">
<button type="button" class="menu-btn" id="menuBtn" aria-label="Open menu">⋮</button>
<div class="dropdown" id="dropdown">
<a href="/">🏠 My Account</a>
<a href="/profile">👤 Profile</a>
<a href="/my-videos">🎬 My Videos</a>
<a href="/settings">⚙️ Settings</a>
<button type="button" id="logoutBtn">↪ Logout</button>
</div>
</div>
</header>
<div style="max-width:650px;margin:12px auto;padding:0 17px">
<button id="installBtn" hidden style="padding:12px 18px;background:#713ee8;color:white;border:0;border-radius:10px;font-weight:bold">📲 Install App</button>
</div>
<main>
<h1>Create Amazing 3D Cartoon Videos</h1>
<p class="sub">Turn your imagination into animated videos with AI.</p>
<div class="tabs">
<button class="tab active" id="textTab" onclick="showMode('text')">✍ Text to Video</button>
<button class="tab" id="imageTab" onclick="showMode('image')">▧ Image to Video</button>
</div>
<div class="panel">
<div id="textMode">
<label>Describe Your Video</label>
<textarea id="textPrompt" placeholder="A cute 3D cartoon boy walking through a magical village..."></textarea>
</div>
<div id="imageMode" style="display:none">
<label>Upload Your Image</label>
<input type="file" id="imageFile" accept="image/*">
<img id="preview" class="preview">
<label>Describe the Animation</label>
<textarea id="imagePrompt" placeholder="Describe how you want your image to move..."></textarea>
</div>
<label>Video Style</label>
<select id="style">
<option>3D Cartoon</option>
<option>3D Animated Movie</option>
<option>3D Fantasy</option>
<option>3D Kids Animation</option>
</select>
<label>Aspect Ratio</label>
<select id="ratio">
<option value="9:16">9:16 - YouTube Shorts / Reels</option>
<option value="16:9">16:9 - YouTube</option>
<option value="1:1">1:1 - Square</option>
</select>
<label>Video Duration</label>
<select id="duration">
<option value="5">5 Seconds</option>
<option value="10" disabled>10 Seconds (Coming Soon)</option>
<option value="15" disabled>15 Seconds (Coming Soon)</option>
</select>
<button class="generate" id="generateBtn" onclick="generate()">✨ Generate Video</button>
<p class="note">First test: 5 seconds, 480p, without audio. Estimated cost: 120 credits.</p>
<div id="status"></div>
<div id="result"></div>
</div>
<footer>Cartoon AI Studio © 2026</footer>
</main>
<script>

const menuBtn=document.getElementById('menuBtn');
const dropdown=document.getElementById('dropdown');

menuBtn.onclick=()=>{
dropdown.classList.toggle('show');
};

document.addEventListener('click',(e)=>{
if(!e.target.closest('.menu-wrap')){
dropdown.classList.remove('show');
}
});

document.getElementById('logoutBtn').onclick=async()=>{
const btn=document.getElementById('logoutBtn');
btn.disabled=true;
btn.textContent='Logging out...';
try{
const response=await fetch('/logout',{method:'POST'});
const data=await response.json();
if(!response.ok)throw new Error(data.error||'Logout failed');
location.href=data.redirect||'/account';
}catch(error){
btn.disabled=false;
btn.textContent='↪ Logout';
alert(error.message);
}
};


let mode='text';
function showMode(m){
mode=m;
document.getElementById('textMode').style.display=m==='text'?'block':'none';
document.getElementById('imageMode').style.display=m==='image'?'block':'none';
document.getElementById('textTab').classList.toggle('active',m==='text');
document.getElementById('imageTab').classList.toggle('active',m==='image');
}
document.getElementById('imageFile').addEventListener('change',function(){
const f=this.files[0];
if(f){
const p=document.getElementById('preview');
p.src=URL.createObjectURL(f);
p.style.display='block';
}
});
async function generate(){
const btn=document.getElementById('generateBtn');
const status=document.getElementById('status');
const result=document.getElementById('result');
const fd=new FormData();
fd.append('mode',mode);
fd.append('ratio',document.getElementById('ratio').value);
fd.append('duration',document.getElementById('duration').value);
fd.append('style',document.getElementById('style').value);
if(mode==='text'){
fd.append('prompt',document.getElementById('textPrompt').value);
}else{
fd.append('prompt',document.getElementById('imagePrompt').value);
const file=document.getElementById('imageFile').files[0];
if(!file){status.textContent='Please upload an image first.';return;}
fd.append('image',file);
}
btn.disabled=true;
btn.textContent='⏳ Generating...';
status.textContent='Your video is being generated. Please wait...';
result.innerHTML='';
try{
const response=await fetch('/generate',{method:'POST',body:fd});
const data=await response.json();
if(!response.ok)throw new Error(data.error||'Generation failed');
status.textContent='✅ Video generated successfully!';
result.innerHTML=`<video controls playsinline src="${data.video}"></video><a href="${data.video}" download>⬇ Download MP4</a>`;
}catch(e){
status.textContent='❌ '+e.message;
}finally{
btn.disabled=false;
btn.textContent='✨ Generate Video';
}
}
</script>

<script>
let deferredInstallPrompt = null;
const installBtn = document.getElementById("installBtn");

window.addEventListener("beforeinstallprompt", event => {
  event.preventDefault();
  deferredInstallPrompt = event;
  installBtn.hidden = false;
});

installBtn.addEventListener("click", async () => {
  if (!deferredInstallPrompt) return;
  deferredInstallPrompt.prompt();
  await deferredInstallPrompt.userChoice;
  deferredInstallPrompt = null;
  installBtn.hidden = true;
});

window.addEventListener("appinstalled", () => {
  installBtn.hidden = true;
});

if ("serviceWorker" in navigator && location.protocol === "https:") {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/static/service-worker.js")
      .catch(error => console.error("Service Worker:", error));
  });
}
</script>

</body>
</html>
"""

@app.route("/")
def home():
    if not session.get("user_id"):
        return redirect(url_for("auth.account"))
    return render_template_string(HTML)


@app.route("/profile")
def profile():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("auth.account"))

    with get_db() as db:
        user = db.execute(
            "SELECT email, credits, created_at FROM users WHERE id=?",
            (user_id,)
        ).fetchone()

    if not user:
        session.clear()
        return redirect(url_for("auth.account"))

    return render_template_string("""
    <html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>My Profile</title><style>
    body{background:#090b14;color:white;font-family:Arial;padding:25px}
    .card{max-width:500px;margin:40px auto;background:#131827;padding:25px;border-radius:16px}
    a{color:#c4b5fd}p{padding:10px;background:#202941;border-radius:8px}
    </style></head><body><div class="card">
    <h2>👤 My Profile</h2>
    <p>Email: {{ user.email }}</p>
    <p>Available Credits: {{ user.credits }}</p>
    <p>Joined: {{ user.created_at }}</p>
    <a href="/">← Back to Studio</a>
    </div></body></html>
    """, user=user)


@app.route("/my-videos")
def my_videos():
    user_id = session.get("user_id")
    if not user_id:
        return redirect(url_for("auth.account"))

    with get_db() as db:
        videos = db.execute(
            "SELECT id, created_at FROM videos WHERE user_id=? ORDER BY created_at DESC",
            (user_id,)
        ).fetchall()

    return render_template_string("""
    <html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>My Videos</title><style>
    body{background:#090b14;color:white;font-family:Arial;padding:25px}
    .card{max-width:600px;margin:30px auto;background:#131827;padding:22px;border-radius:16px}
    a{color:#c4b5fd}video{width:100%;margin-top:12px;border-radius:10px}
    .item{padding:15px;background:#202941;border-radius:10px;margin:12px 0}
    </style></head><body><div class="card">
    <h2>🎬 My Videos</h2>
    {% if videos %}
      {% for video in videos %}
      <div class="item">
      <p>Generated: {{ video.created_at }}</p>
      <video controls playsinline src="/private-video/{{ video.id }}"></video>
      <a href="/private-video/{{ video.id }}" download>⬇ Download Video</a>
      </div>
      {% endfor %}
    {% else %}
      <p>No videos generated yet.</p>
    {% endif %}
    <a href="/">← Back to Studio</a>
    </div></body></html>
    """, videos=videos)


@app.route("/settings")
def settings():
    if not session.get("user_id"):
        return redirect(url_for("auth.account"))

    return render_template_string("""
    <html><head><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Settings</title><style>
    body{background:#090b14;color:white;font-family:Arial;padding:25px}
    .card{max-width:500px;margin:40px auto;background:#131827;padding:25px;border-radius:16px}
    a{color:#c4b5fd}
    </style></head><body><div class="card">
    <h2>⚙️ Settings</h2>
    <p>Your account is protected by email verification.</p>
    <p>Your generated videos are private to your account.</p>
    <p>For password changes, use the account support process.</p>
    <a href="/">← Back to Studio</a>
    </div></body></html>
    """)


@app.route("/private-video/<video_id>")
def private_video(video_id):
    user_id = session.get("user_id")
    if not user_id:
        abort(401)
    with get_db() as db:
        video = db.execute(
            "SELECT file_path FROM videos WHERE id=? AND user_id=?",
            (video_id, user_id)
        ).fetchone()
    if not video:
        abort(404)
    path = Path(video["file_path"])
    if not path.is_file():
        abort(404)
    return send_file(path, mimetype="video/mp4", as_attachment=False)

@app.route("/generate", methods=["POST"])
def generate():
    if not session.get("user_id"):
        return jsonify(error="Please login to generate videos."), 401
    user_id = int(session["user_id"])
    credit_deducted = False

    try:
        key = os.getenv("MAGIC_HOUR_API_KEY")
        if not key:
            return jsonify(error="API key is missing on the server."), 500

        prompt = request.form.get("prompt", "").strip()
        mode = request.form.get("mode", "text")
        ratio = request.form.get("ratio", "9:16")
        duration = int(request.form.get("duration", "5"))
        style_name = request.form.get("style", "3D Cartoon")

        if not prompt:
            return jsonify(error="Please enter a video prompt."), 400
        if duration != 5:
            return jsonify(error="For the first test, only 5 seconds is enabled."), 400
        if ratio not in ("9:16", "16:9", "1:1"):
            return jsonify(error="Invalid aspect ratio."), 400

        if mode == "image":
            uploaded = request.files.get("image")
            if not uploaded or not uploaded.filename:
                return jsonify(error="Please upload an image."), 400
            ext = Path(secure_filename(uploaded.filename)).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp"):
                return jsonify(error="Use PNG, JPG or WEBP image."), 400

        with get_db() as db:
            db.execute("BEGIN IMMEDIATE")
            user = db.execute(
                "SELECT credits FROM users WHERE id=?", (user_id,)
            ).fetchone()
            if not user or user["credits"] < 1:
                return jsonify(error="You have no free credits remaining."), 403
            db.execute(
                "UPDATE users SET credits=credits-1 WHERE id=?", (user_id,)
            )
        credit_deducted = True

        client = Client(token=key)
        full_prompt = f"{style_name} animation. {prompt}"
        job_name = "Cartoon AI Studio " + uuid.uuid4().hex[:8]

        if mode == "image":
            uploaded = request.files.get("image")
            if not uploaded or not uploaded.filename:
                return jsonify(error="Please upload an image."), 400
            ext = Path(secure_filename(uploaded.filename)).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp"):
                return jsonify(error="Use PNG, JPG or WEBP image."), 400
            image_path = UPLOAD_DIR / (uuid.uuid4().hex + ext)
            uploaded.save(image_path)
            res = client.v1.image_to_video.create(
                assets={"image_file_path": str(image_path)},
                end_seconds=5.0,
                style={"prompt": full_prompt},
                aspect_ratio=ratio,
                audio=False,
                model="ltx-2.5",
                name=job_name,
                resolution="480p",
            )
        else:
            res = client.v1.text_to_video.create(
                end_seconds=5.0,
                style={"prompt": full_prompt},
                aspect_ratio=ratio,
                audio=False,
                model="ltx-2.5",
                name=job_name,
                resolution="480p",
            )

        user_id = int(session["user_id"])
        project_dir = OUTPUT_DIR / str(user_id) / uuid.uuid4().hex
        project_dir.mkdir(parents=True, exist_ok=True)
        video = client.v1.video_projects.check_result(
            id=res.id,
            wait_for_completion=True,
            download_outputs=True,
            download_directory=str(project_dir),
        )

        if not video.downloaded_paths:
            raise RuntimeError(
                f"Video job status: {video.status}. No downloadable video returned."
            )

        source = Path(video.downloaded_paths[0])
        target = project_dir / "video.mp4"
        if source.resolve() != target.resolve():
            shutil.copy2(source, target)

        video_id = project_dir.name
        with get_db() as db:
            db.execute(
                "INSERT INTO videos(id, user_id, file_path) VALUES(?,?,?)",
                (video_id, user_id, str(target.resolve()))
            )
        return jsonify(video=url_for("private_video", video_id=video_id))

    except Exception as e:
        if credit_deducted:
            with get_db() as db:
                db.execute(
                    "UPDATE users SET credits=credits+1 WHERE id=?",
                    (user_id,)
                )
        return jsonify(error=str(e)), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
