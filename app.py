"""
app.py  —  Gmail AI Marketing Agent GUI
Run:  streamlit run app.py
"""

import os, sys, json, tempfile, subprocess
import streamlit as st
import pandas as pd
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(__file__))

from config_manager import load_config, save_config, get_system_prompt
from db_service      import get_client, get_all_contacts, get_conversation_history

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI Marketing Agent",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Session state ─────────────────────────────────────────────────────────────
if "bot_process" not in st.session_state: st.session_state.bot_process = None
if "log_file"    not in st.session_state: st.session_state.log_file    = None

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://img.icons8.com/fluency/96/bot.png", width=60)
    cfg = load_config()
    st.title(cfg["agent"]["agent_name"])
    st.caption(f"**Company:** {cfg['agent']['company_name']}")
    st.caption(f"**Founder:** {cfg['agent']['founder_name']}")
    st.divider()

    running = (
        st.session_state.bot_process is not None and
        st.session_state.bot_process.poll() is None
    )
    if running:
        st.success("🟢 Bot is RUNNING")
    else:
        st.error("🔴 Bot is STOPPED")

    st.divider()
    st.caption("AI Marketing Agent · Powered by OpenAI")

# ── Tabs (4 only) ─────────────────────────────────────────────────────────────
tab_bot, tab_agent, tab_cold, tab_convos = st.tabs([
    "🤖 Bot Control",
    "⚙️  Agent Settings",
    "📧 Cold Email Campaign",
    "💬 Conversations",
])


# ════════════════════════════════════════════════════════════════════════════
# TAB 1 — BOT CONTROL
# ════════════════════════════════════════════════════════════════════════════
with tab_bot:
    st.header("🤖 Bot Control")
    st.caption("Start or stop the auto-reply agent. It watches your Gmail and replies as your AI agent.")

    col1, col2, col3 = st.columns([1, 1, 2])

    with col1:
        if st.button("▶  Start Bot", use_container_width=True, type="primary", disabled=running):
            log_path = os.path.join(tempfile.gettempdir(), "agent_bot.log")
            st.session_state.log_file = log_path
            log_f = open(log_path, "w", encoding="utf-8")
            proc  = subprocess.Popen(
                [sys.executable, os.path.join(os.path.dirname(__file__), "auto_reply.py")],
                stdout=log_f, stderr=log_f,
                cwd=os.path.dirname(__file__),
            )
            st.session_state.bot_process = proc
            st.success("Bot started!")
            st.rerun()

    with col2:
        if st.button("⏹  Stop Bot", use_container_width=True, type="secondary", disabled=not running):
            st.session_state.bot_process.terminate()
            st.session_state.bot_process = None
            st.warning("Bot stopped.")
            st.rerun()

    with col3:
        cfg_now = load_config()
        st.info(
            f"Checks inbox every **{cfg_now['agent']['check_interval']}s** · "
            f"Meetings forwarded to **{cfg_now['agent']['forward_email']}**"
        )

    st.divider()
    st.subheader("📋 Live Logs")

    if st.button("🔄 Refresh Logs"):
        pass

    if st.session_state.log_file and os.path.exists(st.session_state.log_file):
        with open(st.session_state.log_file, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        st.code("".join(lines[-60:]) or "No logs yet...", language="bash")
    else:
        st.code("Bot not started yet. Click ▶ Start Bot above.", language="bash")


# ════════════════════════════════════════════════════════════════════════════
# TAB 2 — AGENT SETTINGS  (includes live prompt preview)
# ════════════════════════════════════════════════════════════════════════════
with tab_agent:
    st.header("⚙️ Agent & Business Settings")
    st.caption("Fill in your details — the AI system prompt is built automatically from these fields.")

    cfg = load_config()

    with st.form("agent_settings_form"):

        # ── Agent Identity ────────────────────────────────────────────────
        st.subheader("🤖 Agent Identity")
        c1, c2 = st.columns(2)
        with c1:
            agent_name   = st.text_input("Agent Name",
                                          value=cfg["agent"]["agent_name"],
                                          help="The AI persona name shown in replies (e.g. Astra, Alex)")
            founder_name = st.text_input("Your Name (Founder / Sender)",
                                          value=cfg["agent"]["founder_name"])
        with c2:
            company_name  = st.text_input("Company Name",   value=cfg["agent"]["company_name"])
            forward_email = st.text_input("Forward Meetings To",
                                           value=cfg["agent"]["forward_email"],
                                           help="Meeting/demo requests are auto-forwarded here")

        check_interval = st.slider("Inbox Check Interval (seconds)",
                                    min_value=30, max_value=300,
                                    value=cfg["agent"]["check_interval"], step=10)

        # ── Business Details ──────────────────────────────────────────────
        st.divider()
        st.subheader("🏢 Business Details")

        mission = st.text_area("Mission Statement",
                                value=cfg["business"]["mission"], height=80,
                                help="One paragraph describing what your business does")

        differentiators = st.text_area("What Sets You Apart (one point per line)",
                                        value=cfg["business"]["differentiators"], height=130,
                                        help="Each line becomes a bullet in the system prompt")

        c3, c4 = st.columns(2)
        with c3:
            industries = st.text_input("Target Industries (comma separated)",
                                        value=cfg["business"]["industries"])
        with c4:
            tone = st.text_input("Agent Tone & Style",
                                  value=cfg["business"].get("tone", "consultative and concise"),
                                  help="e.g. 'warm and professional' or 'direct and data-driven'")

        results = st.text_area("Proven Results (one per line — shown to prospects)",
                                value=cfg["business"].get("results", ""), height=110,
                                help="e.g. '80% reduction in fraud for an insurance client'")

        cta = st.text_input("Call To Action",
                             value=cfg["business"].get("cta",
                                "a 30-minute discovery call with our AI architect — no commitment"),
                             help="What you want prospects to do next")

        # ── Cold Email Settings ───────────────────────────────────────────
        st.divider()
        st.subheader("📧 Cold Email Defaults")
        c5, c6 = st.columns(2)
        with c5:
            cold_subject = st.text_input("Default Subject Line",
                                          value=cfg["cold_email"]["default_subject"])
        with c6:
            auto_send = st.checkbox("Auto-send without preview",
                                     value=cfg["cold_email"]["auto_send"])

        # ── Meeting Keywords ──────────────────────────────────────────────
        st.divider()
        st.subheader("📅 Meeting Detection Keywords")
        st.caption("Emails containing any of these words/phrases are forwarded to your meeting email.")
        keywords_text = st.text_area("Keywords (one per line)",
                                      value="\n".join(cfg["meeting_keywords"]), height=130)

        # ── Save button ───────────────────────────────────────────────────
        st.divider()
        saved = st.form_submit_button("💾 Save Settings", type="primary", use_container_width=True)

        if saved:
            cfg["agent"]["agent_name"]        = agent_name.strip()
            cfg["agent"]["founder_name"]      = founder_name.strip()
            cfg["agent"]["company_name"]      = company_name.strip()
            cfg["agent"]["forward_email"]     = forward_email.strip()
            cfg["agent"]["check_interval"]    = check_interval
            cfg["business"]["mission"]        = mission.strip()
            cfg["business"]["differentiators"]= differentiators.strip()
            cfg["business"]["industries"]     = industries.strip()
            cfg["business"]["tone"]           = tone.strip()
            cfg["business"]["results"]        = results.strip()
            cfg["business"]["cta"]            = cta.strip()
            cfg["cold_email"]["default_subject"] = cold_subject.strip()
            cfg["cold_email"]["auto_send"]    = auto_send
            cfg["meeting_keywords"]           = [k.strip() for k in keywords_text.splitlines() if k.strip()]
            save_config(cfg)
            st.success("✅ Settings saved! Bot picks these up on the next email — no restart needed.")
            st.rerun()

    # ── Live system prompt preview (outside form) ─────────────────────────
    st.divider()
    with st.expander("👁️ Preview Generated System Prompt", expanded=False):
        try:
            st.code(get_system_prompt(), language="markdown")
        except Exception as e:
            st.error(f"Could not build prompt: {e}")


# ════════════════════════════════════════════════════════════════════════════
# TAB 3 — COLD EMAIL CAMPAIGN
# ════════════════════════════════════════════════════════════════════════════
with tab_cold:
    st.header("📧 Cold Email Campaign")
    st.caption("Upload a CSV or XLSX file. The AI writes a unique personalized email for each prospect.")

    cfg = load_config()

    uploaded = st.file_uploader(
        "Upload prospect list (.xlsx or .csv)",
        type=["xlsx", "xls", "csv"],
        help="Required column: email · Optional: name, company, industry, role, pain_point"
    )

    if uploaded:
        try:
            df = pd.read_csv(uploaded) if uploaded.name.endswith(".csv") else pd.read_excel(uploaded)
            df.columns = [c.strip().lower() for c in df.columns]

            if "email" not in df.columns:
                st.error("❌ File must have an 'email' column.")
            else:
                df = df.dropna(subset=["email"])
                df = df[df["email"].str.strip() != ""]
                st.success(f"✅ Loaded **{len(df)} contacts**")
                st.dataframe(df, use_container_width=True)

                st.divider()
                c1, c2 = st.columns(2)
                with c1:
                    subject   = st.text_input("Email Subject", value=cfg["cold_email"]["default_subject"])
                with c2:
                    auto_send = st.checkbox("Auto-send all without preview",
                                             value=cfg["cold_email"]["auto_send"])

                if st.button("🚀 Run Cold Email Campaign", type="primary", use_container_width=True):
                    from gmail_service import get_gmail_service, send_new_email
                    from ai_service    import generate_text
                    from db_service    import save_outbound
                    from agent_prompt  import COLD_EMAIL_SYSTEM

                    try:
                        service  = get_gmail_service()
                        my_email = os.getenv("MY_EMAIL", "yyo74584@gmail.com")
                        fn       = cfg["agent"]["founder_name"]
                        cn       = cfg["agent"]["company_name"]
                        progress = st.progress(0)
                        status   = st.empty()
                        results  = []

                        for i, (_, row) in enumerate(df.iterrows()):
                            contact  = {k: str(v).strip() if pd.notna(v) else "" for k, v in row.items()}
                            to_email = contact["email"].strip()
                            name     = contact.get("name", to_email)

                            status.info(f"[{i+1}/{len(df)}] Generating for {name}...")

                            cold_sys = (
                                f"You are an expert sales consultant for {cn}, founded by {fn}.\n"
                                f"Mission: {cfg['business']['mission']}\n"
                                f"Write short, personalized cold outreach emails. Max 150 words. "
                                f"No subject line. Sign off as: {fn} | {cn}"
                            )
                            user_msg = (
                                f"Write a cold email to:\n"
                                f"Name: {contact.get('name','Unknown')}\n"
                                f"Company: {contact.get('company','their company')}\n"
                                f"Industry: {contact.get('industry','their industry')}\n"
                                f"Role: {contact.get('role','Decision Maker')}\n"
                                f"Pain point: {contact.get('pain_point','manual, time-consuming processes')}\n\n"
                                f"Be specific, personal, and end with a clear low-friction CTA."
                            )
                            body = generate_text(cold_sys, user_msg)

                            if not auto_send:
                                with st.expander(f"📧 Preview — {name} <{to_email}>"):
                                    st.write(body)
                                    if st.button(f"Send to {to_email}", key=f"send_{i}"):
                                        send_new_email(service, to_email, subject, body, my_email)
                                        save_outbound(to_email, subject, body, my_email)
                                        st.success(f"Sent!")
                            else:
                                send_new_email(service, to_email, subject, body, my_email)
                                save_outbound(to_email, subject, body, my_email)
                                results.append({"Contact": name, "Email": to_email, "Status": "✅ Sent"})

                            progress.progress((i + 1) / len(df))

                        if auto_send:
                            status.success(f"🎉 Campaign done! Sent {len(results)} emails.")
                            st.dataframe(pd.DataFrame(results), use_container_width=True)
                        else:
                            status.success("All previewed. Click Send on each one above.")

                    except Exception as e:
                        st.error(f"Error: {e}")
        except Exception as e:
            st.error(f"Could not read file: {e}")
    else:
        st.info("👆 Upload a file to get started.")
        sample = pd.DataFrame({
            "name":       ["Rahul Sharma", "Priya Patel"],
            "email":      ["rahul@company.com", "priya@legalco.com"],
            "company":    ["FinServ India", "LegalEdge LLP"],
            "industry":   ["Finance", "Legal"],
            "role":       ["Head of Ops", "Partner"],
            "pain_point": ["Manual document processing", "Slow contract review"],
        })
        st.download_button("⬇️ Download Sample CSV Template",
                           sample.to_csv(index=False).encode(),
                           file_name="sample_prospects.csv", mime="text/csv")


# ════════════════════════════════════════════════════════════════════════════
# TAB 4 — CONVERSATIONS
# ════════════════════════════════════════════════════════════════════════════
with tab_convos:
    st.header("💬 Conversations")
    st.caption("All emails stored in Supabase, grouped by contact.")

    if st.button("🔄 Refresh"):
        pass

    try:
        contacts = get_all_contacts(limit=50)

        if not contacts:
            st.info("No conversations yet. Start the bot or run a cold email campaign.")
        else:
            total    = len(contacts)
            inbound  = sum(1 for c in contacts if c["direction"] == "inbound")
            outbound = total - inbound

            m1, m2, m3 = st.columns(3)
            m1.metric("Total Contacts",    total)
            m2.metric("Replied (inbound)",  inbound)
            m3.metric("Cold Sent (outbound)", outbound)

            st.divider()

            search = st.text_input("🔍 Search by email or subject", "")

            for c in contacts:
                email_addr = c["contact_email"]
                last_subj  = c.get("subject", "")
                direction  = c.get("direction", "")
                ts         = c.get("created_at", "")[:10]
                icon       = "📥" if direction == "inbound" else "📤"

                if search and search.lower() not in email_addr.lower() and search.lower() not in last_subj.lower():
                    continue

                with st.expander(f"{icon}  {email_addr}   —   {last_subj[:50]}   ({ts})"):
                    history = get_conversation_history(email_addr, limit=10)
                    for msg in reversed(history):
                        d     = msg["direction"]
                        label = "📥 RECEIVED" if d == "inbound" else "📤 SENT"
                        ts2   = msg.get("created_at", "")[:16].replace("T", " ")
                        bg    = "#1e3a5f" if d == "inbound" else "#1a3a1a"
                        body  = (msg.get("body") or "")[:300]
                        reply = (msg.get("ai_reply") or "")[:300]

                        st.markdown(f"""
<div style="background:{bg};padding:12px;border-radius:8px;margin:6px 0;font-size:0.85rem">
  <strong>{label}</strong> &nbsp;·&nbsp; {ts2}<br>
  <strong>Subject:</strong> {msg.get('subject','')}<br>
  <strong>Body:</strong> {body}
  {"<br><strong>AI Reply:</strong> " + reply if reply else ""}
</div>""", unsafe_allow_html=True)

    except Exception as e:
        st.error(f"Could not load conversations: {e}")
        st.caption("Make sure Supabase is connected and `conversations` table exists.")
