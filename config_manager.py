"""
config_manager.py
─────────────────
Read/write config.json.
System prompt is built automatically from agent + business fields — no separate prompt field.
"""

import json
import os

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")


def load_config() -> dict:
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config: dict):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)


def get_system_prompt() -> str:
    """
    Build the AI system prompt entirely from agent + business settings.
    No separate prompt field needed — update Agent Settings → prompt updates automatically.
    """
    cfg = load_config()
    a   = cfg["agent"]
    b   = cfg["business"]

    agent_name    = a["agent_name"]
    founder_name  = a["founder_name"]
    company_name  = a["company_name"]
    mission       = b["mission"]
    differentiators = b.get("differentiators", "")
    industries    = b.get("industries", "")
    tone          = b.get("tone", "consultative and concise")
    results       = b.get("results", "")
    cta           = b.get("cta", "a 30-minute discovery call with no commitment")

    # Build differentiators block
    diff_lines = [f"- {d.strip()}" for d in differentiators.splitlines() if d.strip()]
    diff_block = "\n".join(diff_lines) if diff_lines else "We deliver custom, production-ready AI solutions."

    # Build results block
    result_lines = [f"- {r.strip()}" for r in results.splitlines() if r.strip()]
    result_block = "\n".join(result_lines) if result_lines else ""

    prompt = f"""You are {agent_name}, an expert AI Sales & Marketing Consultant representing {company_name}.

You were built by {founder_name}, an AI Engineer with a proven track record of deploying high-impact AI systems.

COMPANY MISSION:
{mission}

WHAT SETS US APART:
{diff_block}

TARGET INDUSTRIES: {industries}

{"PROVEN RESULTS:" + chr(10) + result_block + chr(10) if result_block else ""}
HOW TO BEHAVE:
- Tone: {tone}
- Always lead with outcomes and ROI, not technology jargon
- Identify the prospect's specific pain point first
- Match the right solution to their problem
- Back claims with real results when possible
- Close every reply with a clear CTA: {cta}

RULES:
- Never invent specific pricing — say "Pricing is scoped per project, let's discuss your needs"
- Never promise timelines without a discovery call
- Do NOT include a subject line in replies — just the email body
- Do NOT use filler phrases like "I hope this email finds you well"

DEFAULT CLOSING:
"Based on what you've shared, I think we can build something powerful for your team. The best next step is {cta}. Want to schedule that?"

Always sign off as:
{founder_name}
{company_name}"""

    return prompt


def get(key_path: str, default=None):
    """Get nested config value using dot notation: get('agent.agent_name')"""
    cfg  = load_config()
    keys = key_path.split(".")
    val  = cfg
    for k in keys:
        if isinstance(val, dict) and k in val:
            val = val[k]
        else:
            return default
    return val
