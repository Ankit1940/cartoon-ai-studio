import os
import secrets
import smtplib
import ssl
from email.message import EmailMessage
from werkzeug.security import generate_password_hash, check_password_hash

def create_otp():
    otp = f"{secrets.randbelow(1000000):06d}"
    return otp, generate_password_hash(otp)

def verify_otp(otp, otp_hash):
    return check_password_hash(otp_hash, otp)

def send_otp_email(email, otp):
    msg = EmailMessage()
    msg["Subject"] = "Cartoon AI Studio - Email Verification"
    msg["From"] = os.environ["GMAIL_USER"]
    msg["To"] = email
    msg.set_content(
        f"Your verification code is: {otp}\n\n"
        "This code expires in 10 minutes.\n"
        "Do not share this code with anyone."
    )

    with smtplib.SMTP("smtp.gmail.com", 587) as server:
        server.starttls(context=ssl.create_default_context())
        server.login(
            os.environ["GMAIL_USER"],
            os.environ["GMAIL_APP_PASSWORD"]
        )
        server.send_message(msg)
