import time
import re
from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, init_db
from auth_utils import create_otp, verify_otp, send_otp_email

auth = Blueprint("auth", __name__)
init_db()

@auth.route("/account")
def account():
    if session.get("user_id"):
        return redirect("/")
    return render_template("auth.html")

@auth.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify(error="Enter a valid email address."), 400
    if len(email) > 254 or len(password) < 8:
        return jsonify(error="Password must be at least 8 characters."), 400

    otp, otp_hash = create_otp()

    with get_db() as db:
        user = db.execute(
            "SELECT id, is_verified FROM users WHERE email=?", (email,)
        ).fetchone()

        if user and user["is_verified"]:
            return jsonify(error="This email is already registered. Please login."), 409

        if user:
            db.execute(
                "UPDATE users SET password_hash=? WHERE email=?",
                (generate_password_hash(password), email)
            )
        else:
            db.execute(
                "INSERT INTO users(email,password_hash) VALUES(?,?)",
                (email, generate_password_hash(password))
            )

        db.execute(
            """INSERT INTO otps(email,otp_hash,expires_at,attempts,sent_at)
               VALUES(?,?,?,0,?)
               ON CONFLICT(email) DO UPDATE SET
               otp_hash=excluded.otp_hash,
               expires_at=excluded.expires_at,
               attempts=0,
               sent_at=excluded.sent_at""",
            (email, otp_hash, int(time.time()) + 600, int(time.time()))
        )

    try:
        send_otp_email(email, otp)
    except Exception:
        return jsonify(error="Could not send OTP. Check Gmail settings."), 500

    return jsonify(message="OTP sent to your email.")

@auth.route("/verify-otp", methods=["POST"])
def verify_email():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    otp = str(data.get("otp", ""))

    if not re.fullmatch(r"\d{6}", otp):
        return jsonify(error="Enter the 6-digit OTP."), 400

    with get_db() as db:
        record = db.execute(
            "SELECT * FROM otps WHERE email=?", (email,)
        ).fetchone()

        if not record:
            return jsonify(error="OTP not found. Please sign up again."), 400

        if record["expires_at"] < int(time.time()):
            db.execute("DELETE FROM otps WHERE email=?", (email,))
            return jsonify(error="OTP expired. Please sign up again."), 400

        if record["attempts"] >= 5:
            return jsonify(error="Too many attempts. Please sign up again."), 429

        if not verify_otp(otp, record["otp_hash"]):
            db.execute(
                "UPDATE otps SET attempts=attempts+1 WHERE email=?", (email,)
            )
            return jsonify(error="Incorrect OTP."), 400

        user = db.execute(
            "SELECT id FROM users WHERE email=?", (email,)
        ).fetchone()

        if not user:
            return jsonify(error="Account not found."), 404

        db.execute("UPDATE users SET is_verified=1 WHERE email=?", (email,))
        db.execute("DELETE FROM otps WHERE email=?", (email,))

        session.clear()
        session["user_id"] = user["id"]

    return jsonify(message="Email verified. Account created!", redirect="/")

@auth.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = str(data.get("password", ""))

    with get_db() as db:
        user = db.execute(
            "SELECT * FROM users WHERE email=?", (email,)
        ).fetchone()

    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Incorrect email or password."), 401

    if not user["is_verified"]:
        return jsonify(error="Please verify your email first."), 403

    session.clear()
    session["user_id"] = user["id"]
    return jsonify(message="Login successful!", redirect="/")

@auth.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(message="Logged out successfully.", redirect="/account")
@auth.route("/resend-otp", methods=["POST"])
def resend_otp():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return jsonify(error="Invalid email address."), 400

    now = int(time.time())

    with get_db() as db:
        user = db.execute(
            "SELECT is_verified FROM users WHERE email=?", (email,)
        ).fetchone()

        if not user:
            return jsonify(error="Account not found."), 404

        if user["is_verified"]:
            return jsonify(error="Email already verified. Please login."), 409

        record = db.execute(
            "SELECT sent_at FROM otps WHERE email=?", (email,)
        ).fetchone()

        if not record:
            return jsonify(error="OTP not found. Please sign up again."), 404

        wait = 60 - (now - (record["sent_at"] or 0))
        if wait > 0:
            return jsonify(error=f"Please wait {wait} seconds."), 429

    otp, otp_hash = create_otp()

    try:
        send_otp_email(email, otp)
    except Exception:
        return jsonify(error="Could not send OTP. Try again later."), 500

    with get_db() as db:
        db.execute(
            """UPDATE otps
               SET otp_hash=?, expires_at=?, attempts=0, sent_at=?
               WHERE email=?""",
            (otp_hash, now + 600, now, email)
        )

    return jsonify(message="A new OTP has been sent to your email.")
