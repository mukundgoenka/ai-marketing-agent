"""
Gmail API helper — handles authentication, reading, and sending emails.
"""

import os
import base64
import email
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# Permissions needed: read emails + send emails + modify (mark as read)
SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]


def get_gmail_service(credentials_file="credentials.json", token_file="token.json"):
    """Authenticate and return a Gmail API service object."""
    creds = None

    # Load saved token if it exists
    if os.path.exists(token_file):
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)

    # If no valid credentials, ask the user to log in
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)

        # Save token for next time
        with open(token_file, "w") as token:
            token.write(creds.to_json())

    return build("gmail", "v1", credentials=creds)


def get_unread_emails(service, max_results=10):
    """Fetch unread emails from inbox. Returns list of parsed email dicts."""
    results = service.users().messages().list(
        userId="me",
        labelIds=["INBOX", "UNREAD"],
        maxResults=max_results
    ).execute()

    messages = results.get("messages", [])
    emails = []

    for msg in messages:
        full_msg = service.users().messages().get(
            userId="me", id=msg["id"], format="full"
        ).execute()

        parsed = _parse_email(full_msg)
        if parsed:
            emails.append(parsed)

    return emails


def _parse_email(msg):
    """Extract sender, subject, body, and thread ID from a raw Gmail message."""
    headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}

    sender    = headers.get("From", "")
    subject   = headers.get("Subject", "(no subject)")
    thread_id = msg.get("threadId", "")
    msg_id    = msg["id"]
    references = headers.get("References", "")
    in_reply_to = headers.get("In-Reply-To", "")
    message_id_header = headers.get("Message-ID", "")

    # Extract plain text body
    body = _extract_body(msg["payload"])

    return {
        "id": msg_id,
        "thread_id": thread_id,
        "sender": sender,
        "subject": subject,
        "body": body,
        "message_id_header": message_id_header,
        "references": references,
        "in_reply_to": in_reply_to,
    }


def _extract_body(payload):
    """Recursively extract plain text from email payload."""
    body = ""

    if payload.get("mimeType") == "text/plain":
        data = payload.get("body", {}).get("data", "")
        if data:
            body = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")

    elif payload.get("mimeType") == "text/html" and not body:
        data = payload.get("body", {}).get("data", "")
        if data:
            # Strip basic HTML tags for plain text
            import re
            html = base64.urlsafe_b64decode(data).decode("utf-8", errors="ignore")
            body = re.sub(r"<[^>]+>", "", html).strip()

    elif "parts" in payload:
        for part in payload["parts"]:
            extracted = _extract_body(part)
            if extracted:
                body = extracted
                break

    return body.strip()


def send_reply(service, original_email, reply_text, my_email):
    """Send a reply that threads correctly with the original email."""
    # Build the reply message
    msg = MIMEMultipart("alternative")
    msg["To"] = original_email["sender"]
    msg["From"] = my_email
    msg["Subject"] = f"Re: {original_email['subject']}" if not original_email["subject"].startswith("Re:") else original_email["subject"]
    msg["In-Reply-To"] = original_email["message_id_header"]

    # Chain references for proper threading
    refs = original_email["references"]
    if original_email["message_id_header"]:
        refs = (refs + " " + original_email["message_id_header"]).strip()
    msg["References"] = refs

    # Attach plain text body
    msg.attach(MIMEText(reply_text, "plain"))

    # Encode and send
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    service.users().messages().send(
        userId="me",
        body={"raw": raw, "threadId": original_email["thread_id"]}
    ).execute()


def mark_as_read(service, msg_id):
    """Remove UNREAD label from a message."""
    service.users().messages().modify(
        userId="me",
        id=msg_id,
        body={"removeLabelIds": ["UNREAD"]}
    ).execute()


def send_new_email(service, to_email, subject, body_text, my_email):
    """Send a brand new (non-reply) personalized email."""
    msg = MIMEText(body_text, "plain")
    msg["To"] = to_email
    msg["From"] = my_email
    msg["Subject"] = subject

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    result = service.users().messages().send(
        userId="me",
        body={"raw": raw}
    ).execute()
    return result


def forward_email(service, original_email: dict, forward_to: str, my_email: str, note: str = ""):
    """
    Forward an email to another address with context note.
    Used to route meeting/demo requests to the founder.
    """
    original_body = original_email.get("body", "")
    original_from = original_email.get("sender", "")
    subject       = original_email.get("subject", "")

    body = f"""--- MEETING/DEMO REQUEST FORWARDED BY AI AGENT ---

From    : {original_from}
Subject : {subject}
{f"Note    : {note}" if note else ""}

--- Original Message ---
{original_body}
"""

    msg = MIMEText(body, "plain")
    msg["To"]      = forward_to
    msg["From"]    = my_email
    msg["Subject"] = f"[LEAD] {subject} — from {original_from}"

    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")
    service.users().messages().send(
        userId="me",
        body={"raw": raw}
    ).execute()
