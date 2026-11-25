"""The receptionist brain: rule-based, multilingual, grounded in business data.

No API key is needed. The engine:
  1. detects the visitor's language (English / Urdu script / Roman Urdu /
     Roman Punjabi),
  2. detects the intent (price, booking, order, hours, location, issue, ...),
  3. answers ONLY from the business's own items, prices and hours,
  4. walks multi-step booking / order / issue flows,
  5. optionally asks Groq to rephrase the finished answer (facts unchanged).

It never invents a service, a price, an hour or a promise.
"""

from __future__ import annotations

import re
from datetime import date, datetime, time, timedelta

from . import groq_client
from .language import T, detect_intent, detect_language, reply
from .models import Business, Item, OrderItem
from .store import new_reference

WEEKDAYS_EN = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEKDAY_ALIASES = {
    "peer": 0, "somvaar": 0, "somvar": 0,
    "mangal": 1, "mangalvaar": 1,
    "budh": 2, "budhvaar": 2,
    "jumerat": 3, "veervaar": 3, "jumeraat": 3,
    "jumma": 4, "juma": 4, "shukarvaar": 4,
    "hafta": 5, "shanivaar": 5, "sanichar": 5,
    "itwaar": 6, "aitvaar": 6, "etvaar": 6,
}

STOPWORDS = {"the", "a", "an", "and", "or", "for", "me", "please", "plz", "i", "want",
             "need", "get", "give", "mujhe", "chahiye", "hai", "ka", "ki", "ko", "se"}

# Common service words written in Urdu script, mapped to their Latin form,
# so a visitor asking in Urdu script ("مینز ہیئر کٹ کی قیمت؟") can still be
# matched to the business's Latin-script item names. Only common words are
# covered — anything else falls back to the honest "which one?" reply.
URDU_SCRIPT_ALIASES = {
    "مینز": "mens", "لیڈیز": "ladies", "ہیئر": "hair", "کٹ": "cut",
    "بلو": "blow", "ڈرائی": "dry", "واش": "wash", "ریسٹائل": "restyle",
    "کیراٹن": "keratin", "اولیپلیکس": "olaplex", "کلر": "colour",
    "کنڈیشننگ": "conditioning", "ٹونر": "toner", "ٹریٹمنٹ": "treatment",
    "روٹ": "root", "بوسٹ": "boost", "پرم": "perm", "ووون": "woven",
    "ہاف": "half", "فل": "full", "ہیڈ": "head", "ایڈ": "add", "آن": "on",
    "ہائی": "high", "لائٹس": "lights", "لائٹ": "light", "فیشل": "facial",
    "مینیکیور": "manicure", "پیڈیکیور": "pedicure", "مساج": "massage",
}

_ARABIC_WORD = re.compile(r"[\u0600-\u06FF]+")


def _transliterate_urdu(text: str) -> str:
    """Map known Urdu-script service words to Latin; drop other Urdu words."""
    out: list[str] = []
    for word in text.split():
        m = _ARABIC_WORD.search(word)
        if not m:
            out.append(word)
            continue
        alias = URDU_SCRIPT_ALIASES.get(m.group(0))
        if alias:
            out.append(alias)
    return " ".join(out)


def _norm(text: str) -> str:
    text = text.lower()
    # Apostrophes (straight ' and curly ’) are removed, not spaced:
    # "Men's" and "Men’s" must both normalise to "mens".
    text = text.replace("’", "").replace("'", "")
    text = re.sub(r"[^\w\s£$€]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _tokens(text: str) -> set[str]:
    return {t for t in _norm(text).split() if t not in STOPWORDS}


def match_items(text: str, items: list[Item]) -> list[tuple[Item, int]]:
    """Score items against the message. Returns matches sorted by score.
    Matching runs against both the message as written and a transliterated
    version (Urdu-script service words -> Latin), taking the best score."""
    candidates = [_norm(text)]
    translit = _transliterate_urdu(text)
    if translit and _norm(translit) != candidates[0]:
        candidates.append(_norm(translit))
    scored: list[tuple[Item, int]] = []
    for item in items:
        best = 0
        for msg in candidates:
            best = max(best, _score_item(msg, item))
        if best > 0:
            scored.append((item, best))
    scored.sort(key=lambda pair: pair[1], reverse=True)
    return scored


def _score_item(msg: str, item: Item) -> int:
    msg_tokens = {t for t in msg.split() if t not in STOPWORDS}
    name = _norm(item.name)
    if name and name in msg:
        return 100
    shared = _tokens(item.name) & msg_tokens
    if not shared:
        return 0
    score = 10 * len(shared)
    first_word = name.split()
    if first_word and first_word[0] in msg_tokens:
        score += 2
    return score


def pick_item(text: str, items: list[Item]) -> Item | None:
    """Best single item, or None when ambiguous / no match."""
    matches = match_items(text, items)
    if not matches:
        return None
    if len(matches) == 1:
        return matches[0][0]
    if matches[0][1] > matches[1][1]:
        return matches[0][0]
    return None  # ambiguous — caller asks "which one?"


def format_items(items: list[Item]) -> str:
    lines = []
    for item in items:
        line = f"• {item.name} — {item.price}"
        if item.duration:
            line += f" ({item.duration})"
        lines.append(line)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Date / time parsing
# ---------------------------------------------------------------------------

def parse_date(text: str, today: date | None = None) -> date | None:
    today = today or date.today()
    # ISO dates first, on the RAW text: _norm() strips hyphens.
    iso = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3)))
        except ValueError:
            return None
    msg = _norm(text)
    if re.search(r"\b(today|aaj|ajj)\b", msg):
        return today
    if re.search(r"\b(tomorrow|kal|kall)\b", msg):
        return today + timedelta(days=1)
    if re.search(r"\b(parson|day after tomorrow)\b", msg):
        return today + timedelta(days=2)
    for word, idx in WEEKDAY_ALIASES.items():
        if re.search(rf"\b{word}\b", msg):
            delta = (idx - today.weekday()) % 7
            return today + timedelta(days=delta)
    for idx, name in enumerate(WEEKDAYS_EN):
        if re.search(rf"\b{name}\b", msg):
            delta = (idx - today.weekday()) % 7
            return today + timedelta(days=delta)
    return None


def parse_time(text: str) -> str | None:
    """Return 'HH:MM' 24h, or None. Parses the RAW text: _norm() strips
    colons, so '10:30' would become '10 30'."""
    msg = text.lower().strip()
    m = re.search(r"(\d{1,2})[:.](\d{2})\s*(am|pm)?", msg)
    if not m:
        m = re.search(r"(\d{1,2})\s*(am|pm)\b", msg)
        if not m:
            return None
        hour, minute, ampm = int(m.group(1)), 0, m.group(2)
    else:
        hour, minute, ampm = int(m.group(1)), int(m.group(2)), m.group(3)
    if ampm == "pm" and hour < 12:
        hour += 12
    if ampm == "am" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return f"{hour:02d}:{minute:02d}"


def _hhmm(value: str) -> time | None:
    try:
        h, m = value.split(":")
        return time(int(h), int(m))
    except (ValueError, AttributeError):
        return None


def time_within_hours(when: str, business: Business) -> bool | None:
    """True if within hours, False if outside, None if hours unknown."""
    open_t = _hhmm(business.open_time)
    close_t = _hhmm(business.close_time)
    target = _hhmm(when)
    if not open_t or not close_t or not target:
        return None
    return open_t <= target < close_t


def classify_problem(text: str) -> str:
    msg = _norm(text)
    if any(k in msg for k in ("wrong order", "galat order", "ghalat order", "wrong item", "galat item")):
        return "wrong_order"
    if any(k in msg for k in ("late", "der", "delay", "never arrived", "nahi aaya", "nahi mila", "nahi milya")):
        return "late_delivery"
    if any(k in msg for k in ("refund", "paisa wapis", "wapis", "money back")):
        return "refund"
    if any(k in msg for k in ("fee", "fees", "overcharged", "charged twice", "qemat", "charges")):
        return "fee_question"
    if any(k in msg for k in ("timing", "time clash", "time", "wakt")):
        return "timing_clash"
    return "other"


YES_WORDS = {"yes", "yeah", "yep", "haan", "han", "jee", "ji", "theek", "theek hai", "ok", "okay", "sahi", "confirm"}
NO_WORDS = {"no", "nahi", "nahin", "na", "nope"}

PHONE_RE = re.compile(r"\+?[\d][\d\s\-()]{6,15}\d")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def _extract_phone(text: str) -> str:
    m = PHONE_RE.search(text)
    return re.sub(r"[\s\-()]", "", m.group(0)) if m else ""


# ---------------------------------------------------------------------------
# The brain
# ---------------------------------------------------------------------------

class Brain:
    def __init__(self, store) -> None:
        self.store = store

    # -- public entry point -------------------------------------------------
    def handle(self, business: Business, session: dict, text: str) -> dict:
        language = detect_language(text)
        state = session.get("state") or {}
        flow = state.get("flow")

        if flow == "booking":
            result = self._booking_step(business, session, state, text, language)
        elif flow == "order":
            result = self._order_step(business, session, state, text, language)
        elif flow == "issue":
            result = self._issue_step(business, session, state, text, language)
        else:
            result = self._fresh_intent(business, session, text, language)

        reply_text = result["reply"]
        # Optional Groq rephrase — facts already fixed in the draft.
        if groq_client.groq_available():
            polished = groq_client.rephrase_with_groq(reply_text, language, business.name)
            if polished:
                reply_text = polished
        return {
            "reply": reply_text,
            "language": language,
            "action": result.get("action", ""),
            "reference": result.get("reference", ""),
        }

    # -- fresh intent --------------------------------------------------------
    def _fresh_intent(self, business: Business, session: dict, text: str, language: str) -> dict:
        from .models import ITEM_WORD

        item_word = ITEM_WORD[business.type]
        intent = detect_intent(text, language)

        if intent == "greeting":
            return {"reply": reply("greeting", language, name=business.name, item=item_word)}
        if intent == "thanks":
            return {"reply": reply("thanks", language)}
        if intent == "human":
            session["state"] = {
                "flow": "issue", "step": "contact",
                "summary": "Visitor asked to speak to a human / the owner.",
                "problem_type": "other",
            }
            return {"reply": reply("human", language)}
        if intent == "issue":
            return self._start_issue(business, session, text, language)
        if intent == "hours":
            if business.opening_hours:
                return {"reply": reply("hours_answer", language, hours=business.opening_hours)}
            return {"reply": reply("hours_unknown", language, name=business.name)}
        if intent == "location":
            if business.location:
                return {"reply": reply("location_answer", language, location=business.location)}
            return {"reply": reply("location_unknown", language, name=business.name)}
        if intent == "list":
            return {"reply": reply("list_items", language, name=business.name,
                                   items=format_items(business.items), item=item_word)}
        if intent == "booking":
            return self._start_booking(business, session, text, language)
        if intent == "order":
            return self._start_order(business, session, text, language)
        if intent == "price":
            item = pick_item(text, business.items)
            if item:
                duration = ""
                if item.duration:
                    duration = reply("duration_suffix", language, duration=item.duration)
                return {"reply": reply("price_answer", language, item_name=item.name,
                                       price=item.price, duration=duration)}
            return {"reply": reply("unknown_item", language, asked=text.strip(),
                                   name=business.name, items=format_items(business.items))}
        # No clear intent: maybe the visitor just named an item — answer price.
        item = pick_item(text, business.items)
        if item:
            duration = ""
            if item.duration:
                duration = reply("duration_suffix", language, duration=item.duration)
            return {"reply": reply("price_answer", language, item_name=item.name,
                                   price=item.price, duration=duration)}
        return {"reply": reply("fallback", language, name=business.name)}

    # -- booking flow --------------------------------------------------------
    def _start_booking(self, business: Business, session: dict, text: str, language: str) -> dict:
        from .models import ITEM_WORD

        item_word = ITEM_WORD[business.type]
        item = pick_item(text, business.items)
        if item:
            session["state"] = {"flow": "booking", "step": "date", "item": item.name}
            return {"reply": reply("ask_date", language, item_name=item.name)}
        session["state"] = {"flow": "booking", "step": "item"}
        return {"reply": reply("ask_item_booking", language, item=item_word,
                               items=format_items(business.items))}

    def _booking_step(self, business: Business, session: dict, state: dict, text: str, language: str) -> dict:
        step = state.get("step")
        if step == "item":
            item = pick_item(text, business.items)
            if not item:
                matches = match_items(text, business.items)
                if matches:
                    return {"reply": reply("ask_which_item", language,
                                           items=format_items([m[0] for m in matches[:4]]))}
                return {"reply": reply("unknown_item", language, asked=text.strip(),
                                       name=business.name, items=format_items(business.items))}
            state.update({"step": "date", "item": item.name})
            return {"reply": reply("ask_date", language, item_name=item.name)}
        if step == "date":
            day = parse_date(text)
            if not day:
                return {"reply": reply("bad_date", language)}
            if business.closed_days and day.strftime("%A") in business.closed_days:
                return {"reply": reply("closed_day", language, day=day.strftime("%A"))}
            if day < date.today():
                return {"reply": reply("bad_date", language)}
            state.update({"step": "time", "date": day.isoformat(), "date_label": day.strftime("%A %d %B %Y")})
            return {"reply": reply("ask_time", language, date=state["date_label"])}
        if step == "time":
            when = parse_time(text)
            if not when:
                return {"reply": reply("ask_time", language, date=state.get("date_label", ""))}
            within = time_within_hours(when, business)
            if within is False:
                hours = business.opening_hours or f"{business.open_time}–{business.close_time}"
                return {"reply": reply("bad_time", language, time=when, hours=hours)}
            state.update({"step": "name", "time": when, "needs_confirmation": within is None})
            return {"reply": reply("ask_name", language)}
        if step == "name":
            name = text.strip().strip(".")
            if len(name) < 2:
                return {"reply": reply("ask_name", language)}
            state.update({"step": "phone", "customer_name": name})
            return {"reply": reply("ask_phone", language, name2=name)}
        if step == "phone":
            phone = _extract_phone(text)
            if not phone:
                return {"reply": reply("ask_phone", language, name2=state.get("customer_name", ""))}
            reference = new_reference("BK")
            booking = {
                "id": new_reference("b").lower(),
                "business_id": business.id,
                "session_id": session["id"],
                "service": state["item"],
                "date": state["date"],
                "time": state["time"],
                "customer_name": state["customer_name"],
                "customer_phone": phone,
                "reference": reference,
                "status": "needs_confirmation" if state.get("needs_confirmation") else "confirmed",
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
            self.store.insert("bookings", booking)
            session["state"] = {}
            key = "booking_needs_confirmation" if state.get("needs_confirmation") else "booking_confirmed"
            return {
                "reply": reply(key, language, item_name=state["item"], date=state["date_label"],
                               time=state["time"], name2=state["customer_name"], ref=reference),
                "action": "booking_created",
                "reference": reference,
            }
        session["state"] = {}
        return {"reply": reply("fallback", language, name=business.name)}

    # -- order flow ----------------------------------------------------------
    def _start_order(self, business: Business, session: dict, text: str, language: str) -> dict:
        from .models import ITEM_WORD

        parsed = self._parse_order(text, business.items)
        if parsed:
            session["state"] = {"flow": "order", "step": "confirm", "items": parsed}
            return {"reply": reply("order_confirm", language, summary=self._order_summary(parsed))}
        session["state"] = {"flow": "order", "step": "items"}
        return {"reply": reply("ask_item_order", language, items=format_items(business.items))}

    def _parse_order(self, text: str, items: list[Item]) -> list[dict]:
        """Parse '2 croissants and 1 cake' into matched order items."""
        chunks = re.split(r"\s*(?:,| and | aur | te |\+)\s*", _norm(text))
        found: list[dict] = []
        for chunk in chunks:
            if not chunk:
                continue
            qty = 1
            m = re.match(r"(\d+)\s*x?\s*(.*)", chunk)
            if m:
                qty = int(m.group(1))
                chunk = m.group(2)
            item = pick_item(chunk, items)
            if item:
                found.append({"name": item.name, "quantity": qty, "price": item.price})
        return found

    def _order_summary(self, parsed: list[dict]) -> str:
        return ", ".join(f"{p['quantity']} × {p['name']} ({p['price']})" for p in parsed)

    def _order_step(self, business: Business, session: dict, state: dict, text: str, language: str) -> dict:
        step = state.get("step")
        if step == "items":
            parsed = self._parse_order(text, business.items)
            if not parsed:
                return {"reply": reply("order_no_items", language, items=format_items(business.items))}
            state.update({"step": "confirm", "items": parsed})
            return {"reply": reply("order_confirm", language, summary=self._order_summary(parsed))}
        if step == "confirm":
            msg = _norm(text)
            if msg in YES_WORDS or any(w in msg for w in YES_WORDS):
                state.update({"step": "name"})
                return {"reply": reply("ask_name", language)}
            if msg in NO_WORDS or any(w in msg for w in NO_WORDS):
                state.update({"step": "items"})
                return {"reply": reply("ask_item_order", language, items=format_items(business.items))}
            parsed = self._parse_order(text, business.items)
            if parsed:
                state["items"] = parsed
                return {"reply": reply("order_confirm", language, summary=self._order_summary(parsed))}
            return {"reply": reply("order_confirm", language, summary=self._order_summary(state["items"]))}
        if step == "name":
            name = text.strip().strip(".")
            if len(name) < 2:
                return {"reply": reply("ask_name", language)}
            state.update({"step": "phone", "customer_name": name})
            return {"reply": reply("ask_phone", language, name2=name)}
        if step == "phone":
            phone = _extract_phone(text)
            if not phone:
                return {"reply": reply("ask_phone", language, name2=state.get("customer_name", ""))}
            reference = new_reference("OR")
            order = {
                "id": new_reference("o").lower(),
                "business_id": business.id,
                "session_id": session["id"],
                "items": state["items"],
                "customer_name": state["customer_name"],
                "customer_phone": phone,
                "reference": reference,
                "status": "received",
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
            self.store.insert("orders", order)
            session["state"] = {}
            return {
                "reply": reply("order_done", language, summary=self._order_summary(state["items"]), ref=reference),
                "action": "order_created",
                "reference": reference,
            }
        session["state"] = {}
        return {"reply": reply("fallback", language, name=business.name)}

    # -- issue flow ----------------------------------------------------------
    def _start_issue(self, business: Business, session: dict, text: str, language: str) -> dict:
        problem_type = classify_problem(text)
        state: dict = {"flow": "issue", "step": "details", "problem_type": problem_type,
                       "summary": text.strip()}
        if business.policies:
            state["step"] = "policy_check"
            session["state"] = state
            return {"reply": reply("issue_policy", language, policy=business.policies)}
        session["state"] = state
        return {"reply": reply("issue_ask", language)}

    def _issue_step(self, business: Business, session: dict, state: dict, text: str, language: str) -> dict:
        step = state.get("step")
        if step == "policy_check":
            msg = _norm(text)
            if msg in YES_WORDS or any(w in msg for w in YES_WORDS | {"solved", "hal ho gaya", "theek ho gaya"}):
                session["state"] = {}
                return {"reply": reply("thanks", language)}
            if len(text.strip()) > 15:
                # Visitor skipped the yes/no and gave the details instead:
                # treat it as the problem description and ask for contact.
                state.update({"step": "contact",
                              "summary": f"{state.get('summary', '')} | {text.strip()}",
                              "problem_type": classify_problem(text)})
                return {"reply": reply("issue_ask_contact", language)}
            state.update({"step": "details"})
            return {"reply": reply("issue_ask", language)}
        if step == "details":
            summary = text.strip()
            if len(summary) < 3:
                return {"reply": reply("issue_ask", language)}
            state.update({"step": "contact", "summary": summary,
                         "problem_type": classify_problem(summary)})
            return {"reply": reply("issue_ask_contact", language)}
        if step == "contact":
            contact_text = text.strip()
            phone = _extract_phone(contact_text)
            email_m = EMAIL_RE.search(contact_text)
            email = email_m.group(0) if email_m else ""
            name = contact_text
            if phone:
                name = PHONE_RE.sub("", contact_text).strip(" ,-")
            if email:
                name = name.replace(email, "").strip(" ,-")
            reference = new_reference("IS")
            issue = {
                "id": new_reference("i").lower(),
                "business_id": business.id,
                "session_id": session["id"],
                "problem_type": state.get("problem_type", "other"),
                "summary": state.get("summary", ""),
                "customer_name": name or contact_text,
                "customer_contact": phone or email or contact_text,
                "reference": reference,
                "status": "open",
                "created_at": datetime.now().isoformat(timespec="seconds"),
            }
            self.store.insert("issues", issue)
            session["state"] = {}
            return {
                "reply": reply("issue_done", language, ref=reference),
                "action": "issue_created",
                "reference": reference,
            }
        session["state"] = {}
        return {"reply": reply("fallback", language, name=business.name)}
