"""
ai_service.py
─────────────
Unified AI provider — swap between Ollama, Groq, OpenAI, or Anthropic
by changing AI_PROVIDER in your .env file.

Supported providers:
  ollama    → local models (llama3, mistral, gemma, phi3, etc.)  FREE
  groq      → cloud Llama/Mixtral via Groq API                   FREE tier
  openai    → GPT-4o, GPT-3.5-turbo                              PAID
  anthropic → Claude                                              PAID
"""

import os
from dotenv import load_dotenv

load_dotenv()

AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama").lower()
AI_MODEL    = os.getenv("AI_MODEL", "llama3.2")


def generate_text(system_prompt: str, user_message: str) -> str:
    """
    Call the configured AI provider and return the generated text.
    Raises ValueError if the provider is not supported.
    """
    if AI_PROVIDER == "ollama":
        return _call_ollama(system_prompt, user_message)
    elif AI_PROVIDER == "groq":
        return _call_groq(system_prompt, user_message)
    elif AI_PROVIDER == "openai":
        return _call_openai(system_prompt, user_message)
    elif AI_PROVIDER == "anthropic":
        return _call_anthropic(system_prompt, user_message)
    else:
        raise ValueError(f"Unknown AI_PROVIDER: '{AI_PROVIDER}'. Choose: ollama, groq, openai, anthropic")


# ── Ollama (local) ────────────────────────────────────────────────────────────

def _call_ollama(system_prompt: str, user_message: str) -> str:
    """
    Calls a local Ollama model.
    Install Ollama: https://ollama.com
    Pull a model:  ollama pull llama3.2
    """
    try:
        import ollama
    except ImportError:
        raise ImportError("Run: pip install ollama")

    host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
    client = ollama.Client(host=host)

    response = client.chat(
        model=AI_MODEL,
        messages=[
            {"role": "system",  "content": system_prompt},
            {"role": "user",    "content": user_message},
        ]
    )
    return response["message"]["content"].strip()


# ── Groq (free cloud — fast Llama/Mixtral) ───────────────────────────────────

def _call_groq(system_prompt: str, user_message: str) -> str:
    """
    Groq cloud API — free tier, very fast.
    Get key: https://console.groq.com/keys
    Good models: llama-3.3-70b-versatile, mixtral-8x7b-32768, gemma2-9b-it
    """
    try:
        from groq import Groq
    except ImportError:
        raise ImportError("Run: pip install groq")

    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("Set GROQ_API_KEY in .env")

    client = Groq(api_key=api_key)
    response = client.chat.completions.create(
        model=AI_MODEL,
        messages=[
            {"role": "system",  "content": system_prompt},
            {"role": "user",    "content": user_message},
        ],
        max_tokens=1024,
    )
    return response.choices[0].message.content.strip()


# ── OpenAI ────────────────────────────────────────────────────────────────────

def _call_openai(system_prompt: str, user_message: str) -> str:
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError("Run: pip install openai")

    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("Set OPENAI_API_KEY in .env")

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=AI_MODEL,
        messages=[
            {"role": "system",  "content": system_prompt},
            {"role": "user",    "content": user_message},
        ],
        max_tokens=1024,
    )
    return response.choices[0].message.content.strip()


# ── Anthropic (Claude) ────────────────────────────────────────────────────────

def _call_anthropic(system_prompt: str, user_message: str) -> str:
    try:
        import anthropic
    except ImportError:
        raise ImportError("Run: pip install anthropic")

    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise ValueError("Set ANTHROPIC_API_KEY in .env")

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model=AI_MODEL,
        max_tokens=1024,
        system=system_prompt,
        messages=[{"role": "user", "content": user_message}],
    )
    return response.content[0].text.strip()
