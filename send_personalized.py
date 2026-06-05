"""
send_personalized.py
────────────────────
Send personalized outbound emails to a list of people.
Claude writes a unique email for each person based on their details.

Usage:
  python send_personalized.py

Edit the CONTACTS list below with your recipients.
"""

import os
import sys
import io
from dotenv import load_dotenv

# Fix Windows emoji encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from gmail_service import get_gmail_service, send_new_email
from ai_service    import generate_text, AI_PROVIDER, AI_MODEL
from db_service    import save_outbound

load_dotenv()

MY_EMAIL         = os.getenv("MY_EMAIL", "gggoyanka@gmail.com")
YOUR_NAME        = os.getenv("YOUR_NAME", "Mukun")
CREDENTIALS_FILE = os.getenv("GMAIL_CREDENTIALS_FILE", "credentials.json")

# ─── EDIT THIS LIST ───────────────────────────────────────────────────────────
CONTACTS = [
    {
        "name": "Rahul",
        "email": "rahul@example.com",
        "context": "We met at a tech meetup last week. He works at a startup building AI tools.",
    },
    {
        "name": "Priya",
        "email": "priya@example.com",
        "context": "Old college friend. She recently started a new job at Google.",
    },
]

# ─── CAMPAIGN GOAL ────────────────────────────────────────────────────────────
CAMPAIGN_GOAL = """
I want to reconnect with these people and catch up.
Keep the email short, warm, and personal. Reference their specific context naturally.
"""
# ──────────────────────────────────────────────────────────────────────────────

EMAIL_SUBJECT = "Catching up!"  # Change this to your subject line


def generate_personalized_email(contact: dict) -> str:
    """Use the configured AI to write a unique email for each contact."""
    system_prompt = f"You are {YOUR_NAME}, writing personalized outbound emails."
    user_message  = f"""Write a personalized email from {YOUR_NAME} to {contact['name']}.

Context about {contact['name']}: {contact['context']}

Goal: {CAMPAIGN_GOAL}

Rules:
- Address them by first name
- Make it feel personal, not templated
- Keep it under 150 words
- End with: Best, {YOUR_NAME}
- Only write the email body — no subject line
"""
    return generate_text(system_prompt, user_message)


def main():
    print("=" * 50)
    print("  Personalized Email Sender  |  Claude AI")
    print("=" * 50)
    print(f"  From     : {MY_EMAIL}")
    print(f"  Subject  : {EMAIL_SUBJECT}")
    print(f"  Contacts : {len(CONTACTS)}")
    print(f"  Provider : {AI_PROVIDER}  |  Model: {AI_MODEL}")
    print("=" * 50)

    print("\n🔐 Connecting to Gmail...")
    service = get_gmail_service(credentials_file=CREDENTIALS_FILE)
    print("✅ Gmail connected!\n")

    for i, contact in enumerate(CONTACTS, 1):
        print(f"\n[{i}/{len(CONTACTS)}] Preparing email for {contact['name']} ({contact['email']})...")

        body = generate_personalized_email(contact)
        print(f"  Preview: {body[:100]}...")

        confirm = input(f"  Send to {contact['email']}? (y/n): ").strip().lower()
        if confirm == "y":
            send_new_email(service, contact["email"], EMAIL_SUBJECT, body, MY_EMAIL)
            save_outbound(contact["email"], EMAIL_SUBJECT, body, MY_EMAIL)
            print(f"  [OK] Sent & saved to Supabase for {contact['name']}!")
        else:
            print(f"  ⏭  Skipped {contact['name']}.")

    print("\n🎉 Done!")


if __name__ == "__main__":
    main()
