# AI Marketing Agent — Gmail Auto-Reply Bot

A fully-configurable AI marketing agent that watches your Gmail inbox, generates personalized replies, runs cold email campaigns from CSV/XLSX files, and stores every conversation in Supabase — all controlled from a Streamlit GUI.

## Features

- **AI inbox bot** — Replies to incoming emails as a configurable marketing agent
- **Context-aware** — First-time contacts get a full pitch, returning contacts get a natural follow-up
- **Meeting detection** — Emails mentioning "demo", "schedule", "discovery call" etc. are auto-forwarded to a designated email
- **Cold email campaigns** — Upload `.xlsx` or `.csv` of prospects and the AI writes a unique email for each
- **Streamlit GUI** — Configure agent identity, business details, tone, results, and CTA — no code editing
- **Multi-provider AI** — Works with OpenAI, Anthropic Claude, Groq, or local Ollama
- **Supabase storage** — Every email saved and grouped by contact, viewable from the Conversations tab
- **Smart filters** — Skips no-reply, mailer-daemon, LinkedIn notifications, and your own messages

## Tech Stack

- Python 3.12
- Streamlit (GUI)
- Gmail API (read & send)
- OpenAI / Anthropic / Groq / Ollama (AI backends)
- Supabase (PostgreSQL — conversation history)
- pandas + openpyxl (CSV/XLSX uploads)

## Quick Start

### 1. Clone & install
```bash
git clone https://github.com/YOUR_USERNAME/ai-marketing-agent.git
cd ai-marketing-agent
pip install -r requirements.txt
```

### 2. Get credentials

**Gmail API:**
1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a project → Enable Gmail API
3. OAuth Client ID → Desktop App → Download `credentials.json`
4. Add your Gmail as a Test User in OAuth consent screen
5. Place `credentials.json` in the project root

**Supabase:**
1. Create a free project at [supabase.com](https://supabase.com)
2. Run this SQL in the SQL Editor:
   ```sql
   create table conversations (
     id               uuid primary key default gen_random_uuid(),
     contact_email    text not null,
     gmail_thread_id  text default '',
     gmail_msg_id     text default '',
     direction        text not null check (direction in ('inbound', 'outbound')),
     sender           text not null,
     recipient        text not null,
     subject          text default '',
     body             text default '',
     ai_reply         text,
     created_at       timestamptz default now()
   );
   create index idx_contact_email on conversations(contact_email);
   create index idx_gmail_msg_id  on conversations(gmail_msg_id);
   alter table conversations disable row level security;
   ```
3. Copy your Project URL and `anon` key from Settings → API

**OpenAI (or any provider):**
- Get a key from [platform.openai.com/api-keys](https://platform.openai.com/api-keys)

### 3. Configure
```bash
cp .env.example .env
# Edit .env with your keys
```

### 4. Run the GUI
```bash
streamlit run app.py
```
Open `http://localhost:8501` in your browser.

## How It Works

```
┌──────────────────┐    ┌───────────────────┐    ┌────────────────┐
│  Streamlit GUI   │───▶│  config.json      │◀───│  auto_reply.py │
│  (Agent + Biz)   │    │  (live settings)  │    │  (inbox bot)   │
└──────────────────┘    └───────────────────┘    └────────┬───────┘
                                                          │
                        ┌─────────────────────────────────┘
                        ▼
                ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
                │  Gmail API   │   │  AI Provider │   │  Supabase    │
                │  (read/send) │   │  (OpenAI...) │   │  (history)   │
                └──────────────┘   └──────────────┘   └──────────────┘
```

## GUI Tabs

| Tab | What It Does |
|-----|-------------|
| 🤖 Bot Control | Start/stop the inbox bot, view live logs |
| ⚙️ Agent Settings | Configure agent name, company, mission, tone, results, CTA — auto-builds system prompt |
| 📧 Cold Email Campaign | Upload CSV/XLSX, AI writes unique email per row |
| 💬 Conversations | Browse all stored emails grouped by contact |

## Project Structure

```
gmail-auto-reply/
├── app.py                    # Streamlit GUI
├── auto_reply.py             # Main inbox bot
├── cold_email_campaign.py    # CLI cold email runner
├── send_personalized.py      # Standalone personalized sender
├── config.json               # Agent + business settings (edited via GUI)
├── config_manager.py         # Config read/write + system prompt builder
├── ai_service.py             # Unified AI provider (OpenAI/Claude/Groq/Ollama)
├── gmail_service.py          # Gmail API helpers
├── db_service.py             # Supabase integration
├── agent_prompt.py           # Cold email prompt + meeting keywords
├── sample_prospects.csv      # Example contact list
├── requirements.txt
├── .env.example
└── README.md
```

## Security

- `.env`, `credentials.json`, and `token.json` are gitignored
- Never commit API keys
- Supabase RLS can be re-enabled with a custom policy if multi-user

## License

MIT
