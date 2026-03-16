"""Quick email test — run with: python test_email.py"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

host     = os.getenv("SMTP_HOST")
port     = int(os.getenv("SMTP_PORT", 587))
user     = os.getenv("SMTP_USER")
password = os.getenv("SMTP_PASSWORD")
to       = os.getenv("NOTIFICATION_EMAIL")

print(f"Host    : {host}:{port}")
print(f"From    : {user}")
print(f"To      : {to}")
print(f"Password: {'*' * len(password) if password else '(not set)'}")
print()

msg = MIMEMultipart("alternative")
msg["From"]    = user
msg["To"]      = to
msg["Subject"] = "[Book System] Test Notification"
msg.attach(MIMEText(
    "<h2>Email Test Passed!</h2><p>Your SMTP notifications are configured correctly.</p>",
    "html"
))

try:
    with smtplib.SMTP(host, port) as s:
        s.ehlo()
        s.starttls()
        s.login(user, password)
        s.sendmail(user, to, msg.as_string())
    print("SUCCESS — email sent! Check your inbox at", to)
except Exception as e:
    print("FAILED —", e)
