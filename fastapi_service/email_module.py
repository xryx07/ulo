"""
Ulo — Email Module
Sends email via SMTP using an app password (Gmail, Outlook, etc. all
support this) — no OAuth flow needed, which keeps setup to "paste an app
password into .env" instead of a multi-step developer console process.

Gmail app password setup (one-time, for whoever uses this):
1. Google Account -> Security -> 2-Step Verification (must be ON)
2. Google Account -> Security -> App passwords -> generate one for "Mail"
3. Put that 16-character password in .env as EMAIL_APP_PASSWORD
"""

import asyncio
import email as _email
import imaplib
import os
import smtplib
from email.header import decode_header, make_header
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "")
SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com")


async def send_email(to_address: str, subject: str, body: str) -> dict:
    """
    Sends a plain-text email. Returns a dict describing what happened —
    never raises silently, so the caller can report clearly on failure.
    """
    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        return {
            "success": False,
            "error": "Email not configured. Set EMAIL_ADDRESS and "
                     "EMAIL_APP_PASSWORD in .env first.",
        }

    try:
        msg = MIMEMultipart()
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = to_address
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
            server.send_message(msg)

        return {"success": True, "to": to_address, "subject": subject}

    except Exception as e:
        return {"success": False, "error": f"Failed to send email: {str(e)}"}


def _decode(value):
    try:
        return str(make_header(decode_header(value or ""))).strip()
    except Exception:
        return str(value or "").strip()


def _read_inbox_sync(limit):
    """Read-only: uses BODY.PEEK so nothing gets marked as read."""
    with imaplib.IMAP4_SSL(IMAP_SERVER, 993) as mail:
        mail.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
        mail.select("INBOX", readonly=True)
        _, data = mail.search(None, "UNSEEN")
        ids = data[0].split()
        unread = len(ids)
        if not ids:
            _, data = mail.search(None, "ALL")
            ids = data[0].split()
        items = []
        for msg_id in ids[-limit:][::-1]:
            _, parts = mail.fetch(msg_id, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT DATE)])")
            raw = next((p[1] for p in parts if isinstance(p, tuple)), b"")
            msg = _email.message_from_bytes(raw)
            items.append({"from": _decode(msg["From"]), "subject": _decode(msg["Subject"]) or "(no subject)",
                          "date": _decode(msg["Date"])})
        return unread, items


async def read_inbox(limit: int = 5) -> dict:
    """Lists the newest unread (or latest, if none unread) emails: sender, subject, date only."""
    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        return {"success": False, "error": "Email setup nahi hai. .env mein EMAIL_ADDRESS aur EMAIL_APP_PASSWORD daalo."}
    try:
        unread, items = await asyncio.to_thread(_read_inbox_sync, max(1, min(limit, 10)))
    except Exception as exc:
        return {"success": False, "error": f"Inbox nahi khul paya: {exc}"}
    return {"success": True, "unread": unread, "emails": items}
