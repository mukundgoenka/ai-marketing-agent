"""
auto_reply.py
─────────────
AI Marketing Agent inbox bot.
- First-time contact  → full sales pitch (pain point → solution → CTA)
- Returning contact   → AI continues conversation naturally using history
- Meeting/demo request → forwarded to founder + AI still replies
- Duplicate message   → skipped via Gmail message ID check

Run:  python auto_reply.py
"""

import os
import sys
import io
import time
from dotenv import load_dotenv

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
load_dotenv()

from gmail_service  import get_gmail_service, get_unread_emails, send_reply, mark_as_read, forward_email
from ai_service     import generate_text, AI_PROVIDER, AI_MODEL
from db_service     import save_inbound, msg_already_processed, get_conversation_history, format_history_for_ai
from agent_prompt   import is_meeting_request
from config_manager import get_system_prompt, load_config

MY_EMAIL         = os.getenv("MY_EMAIL", "yyo74584@gmail.com")
CREDENTIALS_FILE = os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json")

def _cfg():
    return load_config()

def AGENT_NAME():    return _cfg()["agent"]["agent_name"]
def COMPANY_NAME():  return _cfg()["agent"]["company_name"]
def FOUNDER_NAME():  return _cfg()["agent"]["founder_name"]
def FORWARD_EMAIL(): return _cfg()["agent"]["forward_email"]
def CHECK_INTERVAL():return int(_cfg()["agent"]["check_interval"])


# ── Skip list ─────────────────────────────────────────────────────────────────
SKIP_SENDERS = [
    "no-reply", "noreply", "mailer-daemon", "postmaster",
    "do-not-reply", "donotreply", "notifications-noreply",
    "messages-noreply", "mail delivery", "auto-reply",
    "bounce", "unsubscribe",
]

def should_skip(sender: str, subject: str) -> bool:
    s    = sender.lower()
    subj = subject.lower()
    # Skip system senders
    if any(k in s for k in SKIP_SENDERS):
        return True
    # Never reply to yourself
    if MY_EMAIL.lower() in s:
        return True
    # Skip delivery failures and out-of-office
    if any(k in subj for k in ["delivery status notification", "undeliverable",
                                "out of office", "automatic reply"]):
        return True
    return False


# ── Smart AI reply — adapts to new vs returning contact ───────────────────────
def generate_reply(sender: str, subject: str, body: str, history: list) -> str:
    """
    Always uses AI. Behaviour changes based on history:
    - No history  → first-contact pitch (pain point, solution, CTA)
    - Has history → continues conversation naturally, no repeated pitch
    """
    system = get_system_prompt()   # live from config, changes reflect instantly
    an     = AGENT_NAME()
    cn     = COMPANY_NAME()

    if not history:
        # ── First contact: full consultative pitch ────────────────────────
        user_msg = f"""=== FIRST EMAIL FROM THIS PROSPECT ===
FROM   : {sender}
SUBJECT: {subject}
BODY   :
{body}

Instructions:
- This is a brand new prospect — treat it as the first touchpoint
- Identify their specific pain point from the email
- Match the most relevant solution from our portfolio
- Reference a real result we achieved for a similar client
- Close with the discovery call CTA
- Do NOT include a subject line — just the reply body
- Keep it under 200 words"""

    else:
        # ── Returning contact: continue conversation naturally ─────────────
        history_text = format_history_for_ai(history)
        user_msg = f"""{history_text}

=== NEW MESSAGE FROM THIS CONTACT ===
FROM   : {sender}
SUBJECT: {subject}
BODY   :
{body}

Instructions:
- This person has contacted us before — DO NOT repeat the full sales pitch
- Read the conversation history and respond naturally to what they just said
- If they asked a question, answer it specifically
- If they showed interest, gently move toward scheduling the discovery call
- If they are following up, acknowledge it and add value
- Keep it conversational, warm, and concise
- Do NOT include a subject line — just the reply body"""

    return generate_text(system, user_msg)


# ── Main inbox processor ──────────────────────────────────────────────────────
def process_inbox(service):
    print("\n[*] Checking inbox...")
    unread = get_unread_emails(service, max_results=10)

    if not unread:
        print("    No unread emails.")
        return

    print(f"    Found {len(unread)} unread email(s).")

    for email_data in unread:
        sender  = email_data["sender"]
        subject = email_data["subject"]
        body    = email_data["body"]
        msg_id  = email_data["id"]

        print(f"\n[EMAIL] From    : {sender}")
        print(f"        Subject : {subject}")
        print(f"        Body    : {body[:100]}{'...' if len(body) > 100 else ''}")

        # 1. Skip system/no-reply/self emails
        if should_skip(sender, subject):
            print("        [SKIP] System / no-reply / self.")
            mark_as_read(service, msg_id)
            continue

        if not body:
            print("        [SKIP] Empty body.")
            mark_as_read(service, msg_id)
            continue

        # 2. Prevent duplicate replies (bot restart protection)
        if msg_already_processed(msg_id):
            print("        [SKIP] Already replied to this message.")
            mark_as_read(service, msg_id)
            continue

        # 3. Forward meeting / demo requests to founder
        if is_meeting_request(subject, body):
            fwd = FORWARD_EMAIL()
            print(f"        [MEETING] Forwarding lead to {fwd}...")
            forward_email(service, email_data, fwd, MY_EMAIL,
                          note="Prospect is interested in scheduling a meeting or demo.")
            print(f"        [FORWARDED] Done.")

        # 4. Load conversation history from Supabase
        history = get_conversation_history(sender, limit=8)
        if history:
            print(f"        [HISTORY] {len(history)} previous message(s) — continuing conversation.")
        else:
            print(f"        [NEW] First contact — sending full pitch.")

        # 5. Generate AI reply (adapts automatically to new vs returning)
        print("        [AI] Generating reply...")
        reply_text = generate_reply(sender, subject, body, history)
        print(f"        [REPLY] {reply_text[:180]}...")

        # 6. Send the reply
        send_reply(service, email_data, reply_text, MY_EMAIL)
        mark_as_read(service, msg_id)
        print(f"        [SENT] Reply delivered to {sender}")

        # 7. Save to Supabase
        saved = save_inbound(email_data, reply_text, MY_EMAIL)
        print(f"        [DB] Saved — contact: {saved.get('contact_email', '?')}")


# ── Entry point ───────────────────────────────────────────────────────────────
def main():
    print("=" * 60)
    print(f"  {AGENT_NAME().upper()} — AI Marketing Agent | {COMPANY_NAME()}")
    print("=" * 60)
    print(f"  Inbox    : {MY_EMAIL}")
    print(f"  AI       : {AI_PROVIDER} / {AI_MODEL}")
    print(f"  Interval : every {CHECK_INTERVAL()}s")
    print(f"  Meetings : forwarded to {FORWARD_EMAIL()}")
    print("  Press Ctrl+C to stop")
    print("=" * 60)

    print("\n[*] Connecting to Gmail...")
    service = get_gmail_service(credentials_file=CREDENTIALS_FILE)
    print("[OK] Gmail connected!")

    print("[*] Connecting to Supabase...")
    from db_service import get_client
    get_client()
    print("[OK] Supabase connected!\n")

    while True:
        try:
            process_inbox(service)
        except Exception as e:
            print(f"[ERROR] {e}")
        print(f"\n[...] Next check in {CHECK_INTERVAL()}s  (Ctrl+C to stop)")
        time.sleep(CHECK_INTERVAL())


if __name__ == "__main__":
    main()
