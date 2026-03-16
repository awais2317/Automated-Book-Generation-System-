"""
Email notification service.

All notifications go through send_email(). If SMTP credentials are not
configured the message is printed to stdout so development flows still work.
"""
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from dotenv import load_dotenv

load_dotenv()


def send_email(subject: str, html_body: str, recipient: str | None = None) -> bool:
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER", "")
    smtp_password = os.getenv("SMTP_PASSWORD", "")
    recipient = recipient or os.getenv("NOTIFICATION_EMAIL", "")

    if not smtp_user or not smtp_password or not recipient:
        print(f"[EMAIL — not configured] Subject: {subject}")
        return False

    msg = MIMEMultipart("alternative")
    msg["From"] = smtp_user
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.attach(MIMEText(html_body, "html"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.sendmail(smtp_user, recipient, msg.as_string())
        print(f"[EMAIL] Sent: {subject}")
        return True
    except Exception as exc:
        print(f"[EMAIL] Failed to send '{subject}': {exc}")
        return False


# ─── Typed notification helpers ──────────────────────────────────────────────

def notify_outline_ready(book_id: int, title: str) -> None:
    subject = f'[Book System] Outline Ready for Review - "{title}"'
    body = (
        "<h2>Outline Ready for Review</h2>"
        f"<p>The outline for <strong>{title}</strong> (Book ID: {book_id}) has been generated.</p>"
        "<h3>Next action</h3>"
        "<p>Update <code>status_outline_notes</code>:</p>"
        "<ul>"
        "<li><code>no_notes_needed</code> - proceed to chapter generation</li>"
        "<li><code>yes</code> - add <code>notes_on_outline_after</code> then call regenerate-outline</li>"
        "</ul>"
        "<p>API docs: <a href='http://localhost:8000/docs'>http://localhost:8000/docs</a></p>"
    )
    send_email(subject, body)


def notify_waiting_for_notes(book_id: int, title: str, stage: str, details: str = "") -> None:
    subject = f'[Book System] Action Required - "{title}" ({stage})'
    details_html = f"<p>{details}</p>" if details else ""
    body = (
        "<h2>Waiting for Editor Notes</h2>"
        f"<p>The pipeline is paused for <strong>{title}</strong> (Book ID: {book_id}).</p>"
        f"<p>Stage: <strong>{stage}</strong></p>"
        f"{details_html}"
    )
    send_email(subject, body)


def notify_chapter_ready(book_id: int, title: str, chapter_number: int, chapter_title: str) -> None:
    subject = f'[Book System] Chapter {chapter_number} Ready - "{title}"'
    body = (
        "<h2>Chapter Ready for Review</h2>"
        f"<p><strong>Chapter {chapter_number}: {chapter_title}</strong><br>"
        f"Book: {title} (ID: {book_id})</p>"
        "<h3>Next action</h3>"
        "<p>Update <code>chapter_notes_status</code>:</p>"
        "<ul>"
        "<li><code>no_notes_needed</code> - generate the next chapter</li>"
        "<li><code>yes</code> - add <code>chapter_notes</code> then call regenerate</li>"
        "</ul>"
    )
    send_email(subject, body)


def notify_book_compiled(book_id: int, title: str, file_path: str) -> None:
    subject = f'[Book System] Final Draft Compiled - "{title}"'
    body = (
        "<h2>Book Compilation Complete</h2>"
        f"<p>The final draft of <strong>{title}</strong> (Book ID: {book_id}) has been compiled.</p>"
        f"<p>File: <code>{file_path}</code></p>"
        f"<p>Download via: <code>GET /books/{book_id}/download</code></p>"
    )
    send_email(subject, body)


def notify_error(book_id: int, title: str, error_message: str) -> None:
    subject = f'[Book System] ERROR - "{title}"'
    body = (
        "<h2>System Error</h2>"
        f"<p>An error occurred for <strong>{title}</strong> (Book ID: {book_id}).</p>"
        f"<pre>{error_message}</pre>"
        "<p>Please check the server logs and take action.</p>"
    )
    send_email(subject, body)
