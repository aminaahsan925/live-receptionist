"""Optional Groq client — only used when GROQ_API_KEY is set.

Groq is NEVER required. Without a key the rule-based engine answers alone
and the visitor is never told about any key. With a key, Groq only rephrases
a fact-checked draft answer in the visitor's language — it is instructed to
use ONLY the facts given to it and never invent prices, items or hours.
"""

from __future__ import annotations

import logging
import os

import httpx

logger = logging.getLogger("live-receptionist.groq")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"


def groq_available() -> bool:
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def rephrase_with_groq(draft: str, language: str, business_name: str) -> str | None:
    """Rephrase a draft answer in the visitor's language. Returns None on
    any failure so the caller falls back to the rule-based draft."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    lang_name = {"en": "English", "ur": "Urdu (Urdu script)", "ro-ur": "Roman Urdu",
                 "pa-ro": "Roman Punjabi"}.get(language, "English")
    system = (
        f"You are the receptionist for {business_name}. Rephrase the draft reply "
        f"below in {lang_name}, keeping every fact EXACTLY the same — same prices, "
        "same items, same times, same reference numbers. Do NOT add any new facts, "
        "services, prices or promises. Do NOT mention that you are an AI or that "
        "any rephrasing happened. Keep the reply short and friendly."
    )
    try:
        with httpx.Client(timeout=15) as client:
            resp = client.post(
                GROQ_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": GROQ_MODEL,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": draft},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 400,
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()
            return text or None
    except Exception as exc:  # noqa: BLE001 — any Groq problem = silent fallback
        logger.warning("Groq rephrase failed (%s); using rule-based reply", exc)
        return None
