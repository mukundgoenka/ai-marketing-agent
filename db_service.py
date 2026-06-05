"""
db_service.py
─────────────
Supabase integration — stores every inbound email, AI reply,
and outbound email, all keyed by the contact's email address.

Table: conversations
  id              uuid (auto)
  contact_email   text   -- the other person's email address (index)
  gmail_thread_id text   -- groups messages in same thread
  gmail_msg_id    text   -- unique Gmail message ID
  direction       text   -- 'inbound' | 'outbound'
  sender          text   -- full From: header
  recipient       text   -- full To: header
  subject         text
  body            text   -- plain text body
  ai_reply        text   -- AI-generated reply (null for outbound)
  created_at      timestamptz (auto)
"""

import os
from datetime import datetime, timezone
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

_client: Client | None = None


def get_client() -> Client:
    """Return a cached Supabase client."""
    global _client
    if _client is None:
        url = os.getenv("SUPABASE_URL")
        key = os.getenv("SUPABASE_KEY")
        if not url or not key:
            raise ValueError("Set SUPABASE_URL and SUPABASE_KEY in .env")
        _client = create_client(url, key)
    return _client


# ── Write operations ──────────────────────────────────────────────────────────

def save_inbound(email_data: dict, ai_reply: str, my_email: str) -> dict:
    """
    Save an inbound email and its AI reply to the database.
    Returns the inserted row.
    """
    contact_email = _extract_email_address(email_data["sender"])

    row = {
        "contact_email":   contact_email,
        "gmail_thread_id": email_data.get("thread_id", ""),
        "gmail_msg_id":    email_data.get("id", ""),
        "direction":       "inbound",
        "sender":          email_data["sender"],
        "recipient":       my_email,
        "subject":         email_data["subject"],
        "body":            email_data["body"],
        "ai_reply":        ai_reply,
    }

    result = get_client().table("conversations").insert(row).execute()
    return result.data[0] if result.data else row


def save_outbound(to_email: str, subject: str, body: str,
                  my_email: str, thread_id: str = "") -> dict:
    """
    Save an outbound (sent) email to the database.
    Returns the inserted row.
    """
    row = {
        "contact_email":   _extract_email_address(to_email),
        "gmail_thread_id": thread_id,
        "gmail_msg_id":    "",
        "direction":       "outbound",
        "sender":          my_email,
        "recipient":       to_email,
        "subject":         subject,
        "body":            body,
        "ai_reply":        None,
    }

    result = get_client().table("conversations").insert(row).execute()
    return result.data[0] if result.data else row


# ── Read operations ───────────────────────────────────────────────────────────

def get_conversation_history(contact_email: str, limit: int = 10) -> list[dict]:
    """
    Fetch recent conversation history with a specific contact.
    Returns list of messages (newest first).
    """
    clean_email = _extract_email_address(contact_email)
    result = (
        get_client()
        .table("conversations")
        .select("direction, sender, subject, body, ai_reply, created_at")
        .eq("contact_email", clean_email)
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )
    return result.data or []


def get_all_contacts(limit: int = 50) -> list[dict]:
    """
    Get a list of all unique contacts and their last message time.
    """
    result = (
        get_client()
        .table("conversations")
        .select("contact_email, subject, direction, created_at")
        .order("created_at", desc=True)
        .limit(limit)
        .execute()
    )

    # Deduplicate by contact_email (keep latest)
    seen = {}
    for row in (result.data or []):
        email = row["contact_email"]
        if email not in seen:
            seen[email] = row
    return list(seen.values())


def get_thread(thread_id: str) -> list[dict]:
    """Fetch all messages in a Gmail thread."""
    result = (
        get_client()
        .table("conversations")
        .select("*")
        .eq("gmail_thread_id", thread_id)
        .order("created_at", desc=False)
        .execute()
    )
    return result.data or []



def msg_already_processed(gmail_msg_id: str) -> bool:
    """
    Check if we've already replied to this exact Gmail message.
    Prevents duplicate replies if the bot restarts.
    """
    if not gmail_msg_id:
        return False
    result = (
        get_client()
        .table("conversations")
        .select("id")
        .eq("gmail_msg_id", gmail_msg_id)
        .limit(1)
        .execute()
    )
    return len(result.data or []) > 0


# ── Helpers ───────────────────────────────────────────────────────────────────

def _extract_email_address(full_address: str) -> str:
    """
    Extract clean email from headers like 'John Doe <john@example.com>'.
    Returns lowercase email address only.
    """
    if "<" in full_address and ">" in full_address:
        return full_address.split("<")[1].split(">")[0].strip().lower()
    return full_address.strip().lower()


def format_history_for_ai(history: list[dict]) -> str:
    """
    Format conversation history into a readable string for the AI prompt.
    """
    if not history:
        return "No previous conversation history."

    lines = ["=== Previous conversation (newest first) ==="]
    for msg in history:
        direction = "YOU SENT" if msg["direction"] == "outbound" else "THEY SENT"
        ts = msg.get("created_at", "")[:10]  # just the date
        lines.append(f"\n[{ts}] {direction}:")
        lines.append(f"Subject: {msg['subject']}")
        lines.append(f"Body: {(msg['body'] or '')[:200]}")
        if msg.get("ai_reply") and msg["direction"] == "inbound":
            lines.append(f"Your reply: {msg['ai_reply'][:200]}")

    return "\n".join(lines)
