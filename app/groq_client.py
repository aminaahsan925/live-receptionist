"""Optional Groq client — only used when GROQ_API_KEY is set.

Groq is NEVER required. Without a key the rule-based engine answers alone
and the visitor is never told about any key.

With a key, Groq does two things:
  1. answer_with_groq() — the real AI brain for messages the rule engine
     cannot handle (unusual phrasings, languages outside the four covered
     by the rules). The model gets the business's REAL data in the prompt
     and is told to use ONLY those facts.
  2. rephrase_with_groq() — rephrases a finished, fact-checked rule-based
     answer in the visitor's language (facts unchanged).

Every LLM draft is checked by validate_llm_reply() before it is shown:
any price (or item) the model mentions must exist in the business's own
data. A draft that invents anything is discarded and the rule-based
answer is used instead.
"""

from __future__ import annotations

import logging
import os
import re

import httpx

logger = logging.getLogger("live-receptionist.groq")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "llama-3.3-70b-versatile"

LANG_NAMES = {
    "en": "English",
    "ur": "Urdu (Urdu script)",
    "ro-ur": "Roman Urdu",
    "pa-ro": "Roman Punjabi",
}


def groq_available() -> bool:
    return bool(os.environ.get("GROQ_API_KEY", "").strip())


def _call_groq(messages: list[dict], temperature: float, max_tokens: int) -> str | None:
    """One Groq chat call. Returns the model's text, or None on any failure
    (callers always fall back to the rule-based engine)."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        return None
    try:
        with httpx.Client(timeout=20) as client:
            resp = client.post(
                GROQ_URL,
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": GROQ_MODEL,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
            )
            resp.raise_for_status()
            text = resp.json()["choices"][0]["message"]["content"].strip()
            return text or None
    except Exception as exc:  # noqa: BLE001 — any Groq problem = silent fallback
        logger.warning("Groq call failed (%s); using rule-based reply", exc)
        return None


def business_facts_text(business) -> str:
    """The business's real data, as plain text for the LLM prompt. This is
    the ONLY source of facts the model is allowed to use."""
    lines = [
        f"Business name: {business.name}",
        f"Business type: {business.type}",
    ]
    if business.items:
        lines.append("Items offered (name — price — duration):")
        for item in business.items:
            line = f"  - {item.name} — {item.price}"
            if item.duration:
                line += f" ({item.duration})"
            lines.append(line)
    else:
        lines.append("Items offered: none listed.")
    if business.opening_hours:
        lines.append(f"Opening hours: {business.opening_hours}")
    else:
        lines.append("Opening hours: NOT listed — say you do not know them, never guess.")
    if business.closed_days:
        lines.append(f"Closed on: {', '.join(business.closed_days)}")
    if business.location:
        lines.append(f"Location: {business.location}")
    if business.policies:
        lines.append(f"Business policies: {business.policies}")
    return "\n".join(lines)


def answer_with_groq(business, history: list[dict], message: str, language: str) -> str | None:
    """Let the LLM draft a reply to a free-form message, grounded in the
    business's real data. Returns None when Groq is unavailable or fails."""
    if not groq_available():
        return None
    lang_name = LANG_NAMES.get(language, "the visitor's own language")
    system = (
        f"You are the friendly receptionist for {business.name}. "
        f"Reply in {lang_name} — but if the visitor wrote in a different "
        "language, reply in THEIR language instead. Keep the reply short "
        "(2–4 sentences) and helpful.\n\n"
        "FACTS ABOUT THIS BUSINESS — use ONLY these facts. Never invent a "
        "service, item, price, opening hour, location or promise. If the "
        "visitor asks about something that is not listed below, say honestly "
        "that the business does not offer it, and offer the closest listed "
        "alternative. Never quote a price that is not listed below.\n\n"
        f"{business_facts_text(business)}\n\n"
        "If the visitor wants to book or order, ask which item and which "
        "day/time, and for their name and phone number — do not complete a "
        "booking yourself. If they report a problem, apologise, ask what "
        "happened, and ask for their name and contact so the owner can call "
        "back. Never mention that you are an AI, a language model, or Groq."
    )
    messages: list[dict] = [{"role": "system", "content": system}]
    for turn in history[-6:]:
        role = "user" if turn.get("role") == "visitor" else "assistant"
        messages.append({"role": role, "content": turn.get("text", "")})
    messages.append({"role": "user", "content": message})
    return _call_groq(messages, temperature=0.3, max_tokens=500)


# ---------------------------------------------------------------------------
# Validation: an LLM draft must not invent facts.
# ---------------------------------------------------------------------------

_PRICE_RE = re.compile(r"(?:£|\$|€|Rs\.?|PKR)\s*([\d,]+(?:\.\d{1,2})?)")


def _numbers_in_price(price_text: str) -> set[float]:
    """All numbers appearing in a business price string, e.g. 'from £45'
    -> {45.0}, '£11.90' -> {11.9}."""
    nums: set[float] = set()
    for raw in re.findall(r"[\d,]+(?:\.\d{1,2})?", price_text):
        try:
            nums.add(float(raw.replace(",", "")))
        except ValueError:
            continue
    return nums


def validate_llm_reply(draft: str, business, visitor_text: str = "") -> bool:
    """True when a draft is safe to show: every price it quotes exists in
    the business's own data, and any priced item it names is a real one.
    Any doubt -> False (caller falls back to the rule-based answer)."""
    if not draft or len(draft) > 1500:
        return False
    allowed_numbers: set[float] = set()
    known_words: set[str] = set()
    for item in business.items:
        allowed_numbers |= _numbers_in_price(item.price)
        known_words |= set(re.findall(r"[a-z]+", item.name.lower()))
    visitor_words = set(re.findall(r"[a-z]+", visitor_text.lower()))
    generic = {"good", "morning", "afternoon", "evening", "hello", "thank",
               "thanks", "monday", "tuesday", "wednesday", "thursday",
               "friday", "saturday", "sunday", "january", "february",
               "march", "april", "may", "june", "july", "august",
               "september", "october", "november", "december"}
    # Every price quoted must exist in the business's own price list.
    for match in _PRICE_RE.finditer(draft):
        try:
            value = float(match.group(1).replace(",", ""))
        except ValueError:
            return False
        if value not in allowed_numbers:
            logger.info("LLM draft rejected: invented price %s", match.group(0))
            return False
    # In a sentence that quotes a price, any multi-word Capitalised Phrase
    # is a claimed item name — it must be a real item (or something the
    # visitor themselves named). This catches "Bridal Makeup costs £50"
    # while letting greetings and plain prose through.
    for sentence in re.split(r"[.!?\n]", draft):
        if not _PRICE_RE.search(sentence):
            continue
        for phrase in re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)\b", sentence):
            words = set(re.findall(r"[a-z]+", phrase.lower()))
            if words & (known_words | visitor_words | generic):
                continue
            logger.info("LLM draft rejected: invented item %r in %r",
                        phrase, sentence.strip()[:80])
            return False
    return True


def rephrase_with_groq(draft: str, language: str, business_name: str) -> str | None:
    """Rephrase a draft answer in the visitor's language. Returns None on
    any failure so the caller falls back to the rule-based draft."""
    if not groq_available():
        return None
    lang_name = LANG_NAMES.get(language, "English")
    system = (
        f"You are the receptionist for {business_name}. Rephrase the draft reply "
        f"below in {lang_name}, keeping every fact EXACTLY the same — same prices, "
        "same items, same times, same reference numbers. Do NOT add any new facts, "
        "services, prices or promises. Do NOT mention that you are an AI or that "
        "any rephrasing happened. Keep the reply short and friendly."
    )
    return _call_groq(
        [
            {"role": "system", "content": system},
            {"role": "user", "content": draft},
        ],
        temperature=0.3,
        max_tokens=400,
    )
