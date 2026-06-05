"""
cold_email_campaign.py
──────────────────────
Upload a .xlsx or .csv file with prospect contacts.
AI generates a unique personalized cold email for each person.
Sends via Gmail and saves every email to Supabase.

Required columns (case-insensitive):
  email       — recipient email address (REQUIRED)
  name        — first name (optional but recommended)
  company     — company name (optional)
  industry    — their industry (optional)
  role        — their job title/role (optional)
  pain_point  — known pain point (optional)

Run:
  python cold_email_campaign.py --file prospects.xlsx
  python cold_email_campaign.py --file prospects.csv --subject "Custom subject"
  python cold_email_campaign.py --file prospects.xlsx --auto   (no confirmation prompt)
"""

import os
import sys
import io
import argparse
import pandas as pd
from dotenv import load_dotenv

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
load_dotenv()

from gmail_service import get_gmail_service, send_new_email
from ai_service    import generate_text
from db_service    import save_outbound, get_client
from agent_prompt  import COLD_EMAIL_SYSTEM, COMPANY_NAME, FOUNDER_NAME

MY_EMAIL  = os.getenv("MY_EMAIL", "yyo74584@gmail.com")
YOUR_NAME = os.getenv("YOUR_NAME", "Mukund Goenka")

DEFAULT_SUBJECT = f"AI can automate this for {COMPANY_NAME}"


def load_contacts(file_path: str) -> pd.DataFrame:
    """Load .xlsx or .csv and normalize column names."""
    ext = os.path.splitext(file_path)[1].lower()
    if ext in [".xlsx", ".xls"]:
        df = pd.read_excel(file_path)
    elif ext == ".csv":
        df = pd.read_csv(file_path)
    else:
        raise ValueError(f"Unsupported file type: {ext}. Use .xlsx or .csv")

    # Normalize column names to lowercase
    df.columns = [c.strip().lower() for c in df.columns]

    if "email" not in df.columns:
        raise ValueError("File must have an 'email' column.")

    # Drop rows with no email
    df = df.dropna(subset=["email"])
    df = df[df["email"].str.strip() != ""]
    return df


def build_cold_email(contact: dict) -> str:
    """Ask AI to write a personalized cold email for this contact."""
    name       = contact.get("name", "there")
    company    = contact.get("company", "your company")
    industry   = contact.get("industry", "your industry")
    role       = contact.get("role", "your role")
    pain_point = contact.get("pain_point", "manual, time-consuming processes")

    user_message = f"""Write a cold outreach email to this prospect:

Name      : {name}
Company   : {company}
Industry  : {industry}
Role      : {role}
Pain point: {pain_point}

Write a personalized cold email that speaks directly to their context.
Max 150 words. No subject line. Sign off as: {FOUNDER_NAME} | {COMPANY_NAME}"""

    return generate_text(COLD_EMAIL_SYSTEM, user_message)


def already_emailed(email: str) -> bool:
    """Check Supabase if we already sent a cold email to this address."""
    result = (
        get_client()
        .table("conversations")
        .select("id")
        .eq("contact_email", email.lower().strip())
        .eq("direction", "outbound")
        .limit(1)
        .execute()
    )
    return len(result.data or []) > 0


def run_campaign(file_path: str, subject: str, auto_send: bool = False):
    print("=" * 60)
    print(f"  Cold Email Campaign  |  {COMPANY_NAME}")
    print("=" * 60)
    print(f"  File    : {file_path}")
    print(f"  Subject : {subject}")
    print(f"  From    : {MY_EMAIL}")
    print(f"  Mode    : {'AUTO (no confirmation)' if auto_send else 'MANUAL (confirm each)'}")
    print("=" * 60)

    # Load contacts
    df = load_contacts(file_path)
    print(f"\nLoaded {len(df)} contacts from file.\n")

    # Connect Gmail + Supabase
    print("Connecting to Gmail...")
    service = get_gmail_service()
    print("Gmail connected!")

    print("Connecting to Supabase...")
    get_client()
    print("Supabase connected!\n")

    sent = skipped = failed = 0

    for i, row in df.iterrows():
        contact = {k: str(v).strip() if pd.notna(v) else "" for k, v in row.items()}
        to_email = contact["email"].strip()
        name     = contact.get("name", to_email)

        print(f"[{i+1}/{len(df)}] {name} <{to_email}>")

        # Skip if already emailed
        if already_emailed(to_email):
            print(f"  SKIP — already emailed previously.\n")
            skipped += 1
            continue

        # Generate personalized email
        print(f"  Generating personalized email...")
        try:
            body = build_cold_email(contact)
        except Exception as e:
            print(f"  ERROR generating email: {e}\n")
            failed += 1
            continue

        print(f"  Preview: {body[:120]}...")

        # Confirm or auto-send
        if not auto_send:
            confirm = input(f"  Send to {to_email}? (y/n/q to quit): ").strip().lower()
            if confirm == "q":
                print("\nCampaign paused by user.")
                break
            if confirm != "y":
                print(f"  Skipped.\n")
                skipped += 1
                continue

        # Send email
        try:
            send_new_email(service, to_email, subject, body, MY_EMAIL)
            save_outbound(to_email, subject, body, MY_EMAIL)
            print(f"  SENT + SAVED to Supabase!\n")
            sent += 1
        except Exception as e:
            print(f"  ERROR sending: {e}\n")
            failed += 1

    print("=" * 60)
    print(f"  Campaign complete!")
    print(f"  Sent   : {sent}")
    print(f"  Skipped: {skipped}")
    print(f"  Failed : {failed}")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Cold Email Campaign")
    parser.add_argument("--file",    required=True,  help="Path to .xlsx or .csv file")
    parser.add_argument("--subject", default=DEFAULT_SUBJECT, help="Email subject line")
    parser.add_argument("--auto",    action="store_true",     help="Send without confirmation")
    args = parser.parse_args()

    if not os.path.exists(args.file):
        print(f"ERROR: File not found: {args.file}")
        sys.exit(1)

    run_campaign(args.file, args.subject, auto_send=args.auto)
