"""Multilingual support: language detection + multilingual intents + replies.

Languages covered:
  - en    : English
  - ur    : Urdu in Urdu (Arabic) script — also covers Punjabi written in
            Shahmukhi script, which uses the same script and is largely
            mutually intelligible in writing. The two cannot be told apart
            reliably from short messages, so Urdu-script replies are used.
  - ro-ur : Roman Urdu (Urdu written in Latin letters)
  - pa-ro : Roman Punjabi (Punjabi written in Latin letters)

Detection:
  1. Arabic-script characters (U+0600–U+06FF, U+0750–U+077F, U+FB50–U+FDFF,
     U+FE70–U+FEFF) -> "ur".
  2. Otherwise, Roman Punjabi marker words -> "pa-ro".
  3. Otherwise, Roman Urdu marker words -> "ro-ur".
  4. Otherwise -> "en".

Any other language (e.g. French, Arabic) falls back to English replies, and
the receptionist still answers from the business data. If GROQ_API_KEY is
set, Groq rephrases in the visitor's language (see groq_client.py).

Replies are keyed by language; every intent has a reply in every covered
language so the visitor is always answered in the language they used.
"""

from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

_ARABIC_SCRIPT = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")

ROMAN_PUNJABI_MARKERS = {
    "kiddan", "kinne", "kithay", "kado", "kidhar", "kiwen", "kiwein",
    "tusi", "tussi", "mainu", "menu", "sanu", "tera", "mera", "merea",
    "kiven", "kithon", "kiddon", "karo", "karni", "chaida", "chahida",
    "daso", "dasso", "ki", "kuj", "hora", "wadda", "sasta", "mehnga",
    "ajj", "kall", "parson", "sat", "sri", "akal", "waheguru",
}

ROMAN_URDU_MARKERS = {
    "kitne", "kitna", "kab", "kahan", "kidhar", "kaisay", "kaise", "kya",
    "chahiye", "batao", "bataein", "bataen", "bataiye", "hai", "hain",
    "karni", "karna", "karna", "karo", "mujhe", "mera", "meri", "aap",
    "aapko", "aapka", "kab", "khulta", "khulna", "band", "kitni", "ka",
    "ki", "karo", "hai", "mein", "main", "raha", "rahi", "rahe", "kuch",
    "aaj", "kal", "parson", "jumma", "hafta", "itwaar", "salam",
    "assalam", "walaikum", "shukriya", "meherbani", "zaroor",
}


def detect_language(text: str) -> str:
    """Return 'en', 'ur', 'ro-ur' or 'pa-ro' for a visitor message."""
    if not text:
        return "en"
    if _ARABIC_SCRIPT.search(text):
        return "ur"
    words = set(re.findall(r"[a-z]+", text.lower()))
    if words & ROMAN_PUNJABI_MARKERS:
        return "pa-ro"
    if words & ROMAN_URDU_MARKERS:
        return "ro-ur"
    return "en"


# ---------------------------------------------------------------------------
# Multilingual intent keywords
# ---------------------------------------------------------------------------

# Each intent maps to keyword sets per language. Matching is substring-based
# on the lower-cased message, so "kitne ka hai" matches "kitne ka".
INTENT_KEYWORDS: dict[str, dict[str, list[str]]] = {
    "greeting": {
        "en": ["hello", "hi", "hey", "good morning", "good afternoon", "good evening"],
        "ro-ur": ["salam", "assalam", "aoa", "salam alaikum"],
        "ur": ["سلام", "السلام"],
        "pa-ro": ["sat sri akal", "sasriakal", "sat sri", "salaam"],
    },
    "price": {
        "en": ["price", "cost", "how much", "rate", "charges", "fee", "fees", "what does it cost"],
        "ro-ur": ["kitne ka", "kitna", "kitni", "price", "rate", "charges", "fee", "fees", "paisa", "daam", "qemat", "keemat"],
        "ur": ["قیمت", "کتنے کا", "کتنا", "فیس", "چارجز", "ریٹ"],
        "pa-ro": ["kinne da", "kinna", "kinni", "price", "rate", "mul", "daam", "qemat"],
    },
    "booking": {
        "en": ["book", "booking", "appointment", "reserve", "schedule", "slot", "make an appointment"],
        "ro-ur": ["booking", "appointment", "book karna", "book karni", "time lena", "time chahiye", "slot"],
        "ur": ["بکنگ", "اپائنٹمنٹ", "وقت", "بک کرنا"],
        "pa-ro": ["booking", "appointment", "book karna", "book karni", "time lena", "wakt"],
    },
    "order": {
        "en": ["order", "deliver", "delivery", "takeaway", "i'd like to order", "i want to order"],
        "ro-ur": ["order", "order karna", "order karna hai", "mangwana", "mangwana hai", "delivery"],
        "ur": ["آرڈر", "منگوانا", "ڈیلیوری"],
        "pa-ro": ["order", "order karna", "mangwana", "delivery"],
    },
    "hours": {
        "en": ["hours", "timing", "open", "close", "closing", "when are you open", "what time", "opening"],
        "ro-ur": ["timing", "timings", "khulta", "khulna", "band", "kis time", "kab khulta", "kab band", "kholta"],
        "ur": ["ٹائمنگ", "اوقات", "کھلتا", "بند", "کب کھلتا"],
        "pa-ro": ["timing", "khulda", "band", "kis time", "kado khulda", "wakt"],
    },
    "location": {
        "en": ["where", "location", "address", "how do i get", "directions"],
        "ro-ur": ["kahan", "kidhar", "address", "location", "kahan hai", "kis jagah"],
        "ur": ["کہاں", "پتہ", "ایڈریس", "لوکیشن"],
        "pa-ro": ["kithay", "kidhar", "kithay hai", "address", "location"],
    },
    "issue": {
        "en": ["problem", "wrong", "late", "refund", "complaint", "issue", "mistake", "bad", "not happy",
               "didn't arrive", "never arrived", "broken", "damaged", "overcharged", "charged twice"],
        "ro-ur": ["masla", "masla hai", "galat", "ghalat", "late", "refund", "shikayat", "kharab", "nahi mila",
                  "nahi aaya", "paisa wapis", "ghalti", "pareshani", "kharaab"],
        "ur": ["مسئلہ", "غلط", "شکایت", "ریفنڈ", "دیر", "خراب", "نہیں ملا", "غلطی"],
        "pa-ro": ["masla", "galat", "shikayat", "kharab", "late", "refund", "nahi milya", "ghalti"],
    },
    "list": {
        "en": ["menu", "services", "list", "what do you", "show me", "what have you got", "options", "courses"],
        "ro-ur": ["menu", "kya kya", "kya hai", "list", "dikhao", "services", "courses", "kya milta"],
        "ur": ["مینیو", "کیا کیا", "لسٹ", "سروسز", "کورسز"],
        "pa-ro": ["menu", "ki ki", "ki hai", "list", "dikhao", "services"],
    },
    "human": {
        "en": ["human", "real person", "owner", "speak to someone", "manager", "call me", "phone me"],
        "ro-ur": ["insan", "malik", "owner", "manager", "asli banda", "call", "baat karni"],
        "ur": ["انسان", "مالک", "مینجر", "بات کرنی"],
        "pa-ro": ["insan", "malik", "owner", "manager", "gal karni"],
    },
    "thanks": {
        "en": ["thank", "thanks"],
        "ro-ur": ["shukriya", "meherbani"],
        "ur": ["شکریہ"],
        "pa-ro": ["shukriya", "dhanwad", "meherbani"],
    },
}


def detect_intent(text: str, language: str) -> str:
    """Return the best-matching intent for a message, or 'unknown'."""
    lowered = text.lower()
    # Check in a deliberate order: issues first (strong keywords), then
    # booking BEFORE order ("I want to book" must not match an order),
    # then price, hours, location, list.
    for intent in ("issue", "booking", "order", "price", "hours", "location", "list", "human", "thanks", "greeting"):
        for lang in (language, "en"):
            for kw in INTENT_KEYWORDS[intent].get(lang, []):
                if kw in lowered:
                    return intent
    return "unknown"


# ---------------------------------------------------------------------------
# Reply templates — same meaning in every covered language.
# {name} = business name, {item} = item word (service/menu item/course...),
# {items} = formatted list, {price} = price string, {hours} = opening hours.
# ---------------------------------------------------------------------------

T: dict[str, dict[str, str]] = {
    "greeting": {
        "en": "Hello! Welcome to {name}. How can I help you today? You can ask about our {item}s and prices, our opening hours, or make a booking or an order.",
        "ro-ur": "Assalam-o-Alaikum! {name} mein khush amdeed. Main aap ki kya madad kar sakta/sakti hoon? Aap hamari {item}s, prices, timing ke baare mein pooch sakte hain, ya booking/order kar sakte hain.",
        "ur": "السلام علیکم! {name} میں خوش آمدید۔ میں آپ کی کیا مدد کر سکتا/سکتی ہوں؟ آپ ہماری {item}s، قیمتوں، اوقات کے بارے میں پوچھ سکتے ہیں، یا بکنگ/آرڈر کر سکتے ہیں۔",
        "pa-ro": "Sat Sri Akal! {name} vich tuhada swagat hai. Main tuhadi ki madad kar sakda/sakdi haan? Tusi saade {item}s, price, timing baare puch sakde ho, ya booking/order kar sakde ho.",
    },
    "list_items": {
        "en": "Here is what we offer at {name}:\n{items}\nJust ask me about any {item} — for example its price — or say 'book' or 'order' to get started.",
        "ro-ur": "Ye hai jo hum {name} mein offer karte hain:\n{items}\nKisi bhi {item} ke baare mein poochein — masalan us ki price — ya shuru karne ke liye 'book' ya 'order' likhein.",
        "ur": "یہ ہے جو ہم {name} میں پیش کرتے ہیں:\n{items}\nکسی بھی {item} کے بارے میں پوچھیں — مثلاً اس کی قیمت — یا شروع کرنے کے لیے 'بکنگ' یا 'آرڈر' لکھیں۔",
        "pa-ro": "Eh hai jo asi {name} vich offer karde haan:\n{items}\nKise vi {item} baare pucho — jiven us di price — ya shuru karan layi 'book' ya 'order' likho.",
    },
    "price_answer": {
        "en": "The {item_name} costs {price}{duration}. Would you like to book it or order it?",
        "ro-ur": "{item_name} ki price {price} hai{duration}. Kya aap is ki booking ya order karna chahenge?",
        "ur": "{item_name} کی قیمت {price} ہے{duration}۔ کیا آپ اس کی بکنگ یا آرڈر کرنا چاہیں گے؟",
        "pa-ro": "{item_name} di price {price} hai{duration}. Ki tusi is di booking ya order karna chahoge?",
    },
    "duration_suffix": {
        "en": " and takes {duration}",
        "ro-ur": " aur is mein {duration} lagte hain",
        "ur": " اور اس میں {duration} لگتے ہیں",
        "pa-ro": " te is vich {duration} lagde ne",
    },
    "unknown_item": {
        "en": "I'm sorry, we don't offer '{asked}' — I can only answer from {name}'s own list. Here is what we do offer:\n{items}\nWhich one would you like?",
        "ro-ur": "Maaf kijiye, hum '{asked}' offer nahi karte — main sirf {name} ki apni list se jawab de sakta/sakti hoon. Ye hai jo hum offer karte hain:\n{items}\nAap ko konsa chahiye?",
        "ur": "معاف کیجیے، ہم '{asked}' پیش نہیں کرتے — میں صرف {name} کی اپنی فہرست سے جواب دے سکتا/سکتی ہوں۔ یہ ہے جو ہم پیش کرتے ہیں:\n{items}\nآپ کو کون سا چاہیے؟",
        "pa-ro": "Maaf karo, asi '{asked}' offer nahi karde — main sirf {name} di apni list ton jawab de sakda/sakdi haan. Eh hai jo asi offer karde haan:\n{items}\nTuhanu kehra chahida hai?",
    },
    "hours_answer": {
        "en": "Our opening hours are: {hours}",
        "ro-ur": "Hamari timing ye hai: {hours}",
        "ur": "ہمارے اوقات یہ ہیں: {hours}",
        "pa-ro": "Saadi timing eh hai: {hours}",
    },
    "hours_unknown": {
        "en": "I don't have {name}'s opening hours listed here, so I won't guess. I can take your details and the owner will confirm the hours — or ask me about services, prices, or a booking.",
        "ro-ur": "Mere paas {name} ki timing yahan darj nahi hai, is liye main andaza nahi lagaonga/lagaongi. Main aap ki details le sakta/sakti hoon aur owner timing confirm kar dega — ya aap services, prices ya booking ke baare mein pooch sakte hain.",
        "ur": "میرے پاس {name} کے اوقات یہاں درج نہیں ہیں، اس لیے میں اندازہ نہیں لگاؤں گا۔ میں آپ کی تفصیل لے سکتا/سکتی ہوں اور مالک اوقات کی تصدیق کر دے گا — یا آپ سروسز، قیمتوں یا بکنگ کے بارے میں پوچھ سکتے ہیں۔",
        "pa-ro": "Mere kol {name} di timing ethe darj nahi hai, is layi main andaza nahi lawanga. Main tuhadi details le sakda/sakdi haan te malik timing confirm kar dega — ya tusi services, price ya booking baare puch sakde ho.",
    },
    "location_answer": {
        "en": "You can find us at: {location}",
        "ro-ur": "Hum yahan hain: {location}",
        "ur": "آپ ہمیں یہاں پا سکتے ہیں: {location}",
        "pa-ro": "Tusi sanu ethe mil sakde ho: {location}",
    },
    "location_unknown": {
        "en": "I don't have {name}'s address listed here, so I won't guess. I can take your details and the owner will share it — or ask me about services, prices, or a booking.",
        "ro-ur": "Mere paas {name} ka address yahan darj nahi hai, is liye main andaza nahi lagaonga/lagaongi. Main aap ki details le sakta/sakti hoon aur owner address bhej dega.",
        "ur": "میرے پاس {name} کا پتہ یہاں درج نہیں ہے، اس لیے میں اندازہ نہیں لگاؤں گا۔ میں آپ کی تفصیل لے سکتا/سکتی ہوں اور مالک پتہ بھیج دے گا۔",
        "pa-ro": "Mere kol {name} da address ethe darj nahi hai, is layi main andaza nahi lawanga. Main tuhadi details le sakda/sakdi haan te malik address bhej dega.",
    },
    "ask_item_booking": {
        "en": "Of course — which {item} would you like to book?\n{items}",
        "ro-ur": "Zaroor — aap konsi {item} book karna chahenge?\n{items}",
        "ur": "ضرور — آپ کون سی {item} بک کرنا چاہیں گے؟\n{items}",
        "pa-ro": "Zaroor — tusi kehri {item} book karna chahoge?\n{items}",
    },
    "ask_item_order": {
        "en": "Of course — what would you like to order? Here is our menu:\n{items}\nJust tell me the item and quantity, for example '2 croissants'.",
        "ro-ur": "Zaroor — aap kya order karna chahenge? Ye hamara menu hai:\n{items}\nBas item aur quantity batayein, masalan '2 croissant'.",
        "ur": "ضرور — آپ کیا آرڈر کرنا چاہیں گے؟ یہ ہمارا مینیو ہے:\n{items}\nبس آئٹم اور مقدار بتائیں، مثلاً '2 کروساں'۔",
        "pa-ro": "Zaroor — tusi ki order karna chahoge? Eh saada menu hai:\n{items}\nBas item te quantity daso, jiven '2 croissant'.",
    },
    "ask_date": {
        "en": "Great — {item_name} it is. Which day would you like? You can say 'today', 'tomorrow', a weekday like 'Friday', or a date like 2026-12-05.",
        "ro-ur": "Bohat acha — {item_name} theek hai. Kis din chahiye? Aap 'aaj', 'kal', 'Jumma' jaisa din, ya tareekh jaise 2026-12-05 likh sakte hain.",
        "ur": "بہت اچھا — {item_name} ٹھیک ہے۔ کس دن چاہیے؟ آپ 'آج'، 'کل'، 'جمعہ' جیسا دن، یا تاریخ جیسے 2026-12-05 لکھ سکتے ہیں۔",
        "pa-ro": "Bohat wadhiya — {item_name} theek hai. Kis din chahida hai? Tusi 'ajj', 'kall', 'Jumma' warga din, ya tareekh jiven 2026-12-05 likh sakde ho.",
    },
    "ask_time": {
        "en": "And what time on {date}? For example '10:30' or '2pm'.",
        "ro-ur": "{date} ko kis time? Masalan '10:30' ya '2pm'.",
        "ur": "{date} کو کس وقت؟ مثلاً '10:30' یا '2pm'۔",
        "pa-ro": "{date} nu kis time? Jiven '10:30' ya '2pm'.",
    },
    "ask_name": {
        "en": "Perfect. What name should I book it under?",
        "ro-ur": "Behtareen. Kis naam se book karoon?",
        "ur": "بہترین۔ کس نام سے بک کروں؟",
        "pa-ro": "Wadhiya. Kis naam te book karaa?",
    },
    "ask_phone": {
        "en": "Thanks {name2}. And a phone number so the business can confirm?",
        "ro-ur": "Shukriya {name2}. Aur phone number taake business confirm kar sake?",
        "ur": "شکریہ {name2}۔ اور فون نمبر تاکہ کاروبار تصدیق کر سکے؟",
        "pa-ro": "Shukriya {name2}. Te phone number taan jo business confirm kar sake?",
    },
    "booking_confirmed": {
        "en": "All booked! {item_name} on {date} at {time}, for {name2}. Your booking reference is {ref}. The business will confirm by phone. Anything else I can help with?",
        "ro-ur": "Ho gaya! {item_name}, {date} ko {time} par, {name2} ke naam se book ho gaya. Aap ka booking reference {ref} hai. Business phone par confirm karega. Aur kuch madad chahiye?",
        "ur": "ہو گیا! {item_name}، {date} کو {time} پر، {name2} کے نام سے بک ہو گیا۔ آپ کا بکنگ ریفرنس {ref} ہے۔ کاروبار فون پر تصدیق کرے گا۔ اور کچھ مدد چاہیے؟",
        "pa-ro": "Ho gaya! {item_name}, {date} nu {time} te, {name2} de naam te book ho gaya. Tuhada booking reference {ref} hai. Business phone te confirm karega. Hor kuj madad chahidi hai?",
    },
    "booking_needs_confirmation": {
        "en": "Noted! {item_name} on {date} at {time}, for {name2}. Your reference is {ref}. The business hasn't listed its exact hours here, so the owner will call you to confirm the time. Anything else I can help with?",
        "ro-ur": "Note kar liya! {item_name}, {date} ko {time} par, {name2} ke naam se. Aap ka reference {ref} hai. Business ne yahan apne exact hours nahi likhe, is liye owner time confirm karne ke liye aap ko call karega. Aur kuch madad chahiye?",
        "ur": "نوٹ کر لیا! {item_name}، {date} کو {time} پر، {name2} کے نام سے۔ آپ کا ریفرنس {ref} ہے۔ کاروبار نے یہاں اپنے درست اوقات نہیں لکھے، اس لیے مالک وقت کی تصدیق کے لیے آپ کو کال کرے گا۔ اور کچھ مدد چاہیے؟",
        "pa-ro": "Note kar leya! {item_name}, {date} nu {time} te, {name2} de naam te. Tuhada reference {ref} hai. Business ne ethe apne exact hours nahi likhe, is layi malik time confirm karan layi tuhanu call karega. Hor kuj madad chahidi hai?",
    },
    "bad_time": {
        "en": "I'm sorry — {time} is outside our opening hours ({hours}). Could you pick another time?",
        "ro-ur": "Maaf kijiye — {time} hamari timing ({hours}) se bahar hai. Kya aap koi aur time chun sakte hain?",
        "ur": "معاف کیجیے — {time} ہمارے اوقات ({hours}) سے باہر ہے۔ کیا آپ کوئی اور وقت منتخب کر سکتے ہیں؟",
        "pa-ro": "Maaf karo — {time} saadi timing ({hours}) ton bahar hai. Ki tusi hor time chun sakde ho?",
    },
    "closed_day": {
        "en": "I'm sorry — we are closed on {day}. Could you pick another day?",
        "ro-ur": "Maaf kijiye — hum {day} ko band hote hain. Kya aap koi aur din chun sakte hain?",
        "ur": "معاف کیجیے — ہم {day} کو بند ہوتے ہیں۔ کیا آپ کوئی اور دن منتخب کر سکتے ہیں؟",
        "pa-ro": "Maaf karo — asi {day} nu band hunde haan. Ki tusi hor din chun sakde ho?",
    },
    "bad_date": {
        "en": "I couldn't understand that date. Could you say it again — for example 'tomorrow', 'Friday', or 2026-12-05?",
        "ro-ur": "Main wo tareekh samajh nahi paya/payi. Dobara batayein — masalan 'kal', 'Jumma', ya 2026-12-05?",
        "ur": "میں وہ تاریخ سمجھ نہیں پایا/پائی۔ دوبارہ بتائیں — مثلاً 'کل'، 'جمعہ'، یا 2026-12-05؟",
        "pa-ro": "Main oh tareekh samajh nahi paya/payee. Dobara daso — jiven 'kall', 'Jumma', ya 2026-12-05?",
    },
    "order_confirm": {
        "en": "Got it — {summary}. Is that right? Reply 'yes' to confirm, or tell me what to change.",
        "ro-ur": "Samajh gaya/gayi — {summary}. Kya ye theek hai? Confirm karne ke liye 'yes' likhein, ya batayein kya badalna hai.",
        "ur": "سمجھ گیا/گئی — {summary}۔ کیا یہ ٹھیک ہے؟ تصدیق کے لیے 'yes' لکھیں، یا بتائیں کیا بدلنا ہے۔",
        "pa-ro": "Samajh gaya/gayee — {summary}. Ki eh theek hai? Confirm karan layi 'yes' likho, ya daso ki badalna hai.",
    },
    "order_done": {
        "en": "Thank you! Your order is in — {summary}. Your order reference is {ref}. The business will confirm it shortly. Anything else I can help with?",
        "ro-ur": "Shukriya! Aap ka order mil gaya — {summary}. Aap ka order reference {ref} hai. Business jald confirm karega. Aur kuch madad chahiye?",
        "ur": "شکریہ! آپ کا آرڈر مل گیا — {summary}۔ آپ کا آرڈر ریفرنس {ref} ہے۔ کاروبار جلد تصدیق کرے گا۔ اور کچھ مدد چاہیے؟",
        "pa-ro": "Shukriya! Tuhada order mil gaya — {summary}. Tuhada order reference {ref} hai. Business jald confirm karega. Hor kuj madad chahidi hai?",
    },
    "order_no_items": {
        "en": "I couldn't match that to anything on our menu. Here is what we have:\n{items}\nTell me the item and quantity, for example '2 croissants'.",
        "ro-ur": "Main is ko hamare menu se match nahi kar paya/payi. Ye hai jo humare paas hai:\n{items}\nItem aur quantity batayein, masalan '2 croissant'.",
        "ur": "میں اس کو ہمارے مینیو سے ملان نہیں کر پایا/پائی۔ یہ ہے جو ہمارے پاس ہے:\n{items}\nآئٹم اور مقدار بتائیں، مثلاً '2 کروساں'۔",
        "pa-ro": "Main is nu saade menu naal match nahi kar paya/payee. Eh hai jo saade kol hai:\n{items}\nItem te quantity daso, jiven '2 croissant'.",
    },
    "issue_ask": {
        "en": "I'm sorry to hear that. Please tell me what happened, in your own words — and if you have an order or booking reference, include it.",
        "ro-ur": "Ye sun kar afsos hua. Apne alfaz mein batayein kya hua — aur agar order ya booking ka reference hai to wo bhi likh dein.",
        "ur": "یہ سن کر افسوس ہوا۔ اپنے الفاظ میں بتائیں کیا ہوا — اور اگر آرڈر یا بکنگ کا ریفرنس ہے تو وہ بھی لکھ دیں۔",
        "pa-ro": "Eh sun ke afsos hoya. Apne lafzan vich daso ki hoya — te je order ya booking da reference hai taan oh vi likh deyo.",
    },
    "issue_ask_contact": {
        "en": "Thank you — I've noted that down. What is your name, and a phone number or email where the owner can reach you?",
        "ro-ur": "Shukriya — main ne note kar liya. Aap ka naam kya hai, aur phone number ya email jis par owner aap se rabta kar sake?",
        "ur": "شکریہ — میں نے نوٹ کر لیا۔ آپ کا نام کیا ہے، اور فون نمبر یا ای میل جس پر مالک آپ سے رابطہ کر سکے؟",
        "pa-ro": "Shukriya — main note kar leya. Tuhada naam ki hai, te phone number ya email jis te malik tuhade naal rabta kar sake?",
    },
    "issue_done": {
        "en": "Done — I've logged this as an open issue for the owner, reference {ref}. The owner will contact you about it. Is there anything else I can help with?",
        "ro-ur": "Ho gaya — main ne ye owner ke liye open issue ke tor par darj kar diya hai, reference {ref}. Owner is par aap se rabta karega. Aur kuch madad chahiye?",
        "ur": "ہو گیا — میں نے یہ مالک کے لیے کھلے مسئلے کے طور پر درج کر دیا ہے، ریفرنس {ref}۔ مالک اس بارے میں آپ سے رابطہ کرے گا۔ اور کچھ مدد چاہیے؟",
        "pa-ro": "Ho gaya — main eh malik layi khulla issue wajon darj kar ditta hai, reference {ref}. Malik is baare tuhade naal rabta karega. Hor kuj madad chahidi hai?",
    },
    "issue_policy": {
        "en": "Here's what the business says about this: {policy} If that doesn't solve it, tell me and I'll log it for the owner to call you back.",
        "ro-ur": "Business is baare mein ye kehta hai: {policy} Agar is se hal na ho to batayein, main owner ke liye darj kar doonga/doongi taake wo aap ko call kare.",
        "ur": "کاروبار اس بارے میں یہ کہتا ہے: {policy} اگر اس سے حل نہ ہو تو بتائیں، میں مالک کے لیے درج کر دوں گا/گی تاکہ وہ آپ کو کال کرے۔",
        "pa-ro": "Business is baare eh kehnda hai: {policy} Je is naal hal na hove taan daso, main malik layi darj kar devanga taan jo oh tuhanu call kare.",
    },
    "human": {
        "en": "Of course — I'll pass this to the owner. Please leave your name and phone number, and the owner will call you back.",
        "ro-ur": "Zaroor — main ye owner tak pahuncha doonga/doongi. Apna naam aur phone number chhor dein, owner aap ko call karega.",
        "ur": "ضرور — میں یہ مالک تک پہنچا دوں گا/گی۔ اپنا نام اور فون نمبر چھوڑ دیں، مالک آپ کو کال کرے گا۔",
        "pa-ro": "Zaroor — main eh malik tak pahuncha devanga. Apna naam te phone number chhad deyo, malik tuhanu call karega.",
    },
    "thanks": {
        "en": "You're welcome! Anything else I can help with?",
        "ro-ur": "Koi baat nahi! Aur kuch madad chahiye?",
        "ur": "کوئی بات نہیں! اور کچھ مدد چاہیے؟",
        "pa-ro": "Koi gal nahi! Hor kuj madad chahidi hai?",
    },
    "fallback": {
        "en": "I want to help, but I can only answer from {name}'s own information — services and prices, opening hours, bookings, orders, and problems. Could you ask about one of those? Or leave your name and number and the owner will call you back.",
        "ro-ur": "Main madad karna chahta/chahti hoon, lekin main sirf {name} ki apni maloomat se jawab de sakta/sakti hoon — services aur prices, timing, booking, order, aur masail. Kya aap in mein se kisi ke baare mein pooch sakte hain? Ya apna naam aur number chhor dein, owner aap ko call karega.",
        "ur": "میں مدد کرنا چاہتا/چاہتی ہوں، لیکن میں صرف {name} کی اپنی معلومات سے جواب دے سکتا/سکتی ہوں — سروسز اور قیمتیں، اوقات، بکنگ، آرڈر، اور مسائل۔ کیا آپ ان میں سے کسی کے بارے میں پوچھ سکتے ہیں؟ یا اپنا نام اور نمبر چھوڑ دیں، مالک آپ کو کال کرے گا۔",
        "pa-ro": "Main madad karna chahunda/chahundi haan, par main sirf {name} di apni maloomat ton jawab de sakda/sakdi haan — services te price, timing, booking, order, te masle. Ki tusi inha vichon kise baare puch sakde ho? Ya apna naam te number chhad deyo, malik tuhanu call karega.",
    },
    "ask_which_item": {
        "en": "Which one did you mean?\n{items}",
        "ro-ur": "Aap ka matlab konsa tha?\n{items}",
        "ur": "آپ کا مطلب کون سا تھا؟\n{items}",
        "pa-ro": "Tuhada matlab kehra si?\n{items}",
    },
    "ask_booking_ref": {
        "en": "Of course — what is your booking reference? It looks like BK-XXXXXX and was in your confirmation message.",
        "ro-ur": "Zaroor — aap ka booking reference kya hai? Ye BK-XXXXXX jaisa hota hai aur aap ke confirmation message mein tha.",
        "ur": "ضرور — آپ کا بکنگ ریفرنس کیا ہے؟ یہ BK-XXXXXX جیسا ہوتا ہے اور آپ کے تصدیقی پیغام میں تھا۔",
        "pa-ro": "Zaroor — tuhada booking reference ki hai? Eh BK-XXXXXX warga hunda hai te tuhade confirmation message vich si.",
    },
    "booking_not_found": {
        "en": "I couldn't find a booking with reference {ref}. Please check the reference — it looks like BK-XXXXXX — or give me the name and phone number the booking was made under.",
        "ro-ur": "Mujhe {ref} reference wali booking nahi mili. Reference dobara check karein — ye BK-XXXXXX jaisa hota hai — ya wo naam aur phone number batayein jis par booking hui thi.",
        "ur": "مجھے {ref} ریفرنس والی بکنگ نہیں ملی۔ ریفرنس دوبارہ چیک کریں — یہ BK-XXXXXX جیسا ہوتا ہے — یا وہ نام اور فون نمبر بتائیں جس پر بکنگ ہوئی تھی۔",
        "pa-ro": "Mainu {ref} reference wali booking nahi mili. Reference dobara check karo — eh BK-XXXXXX warga hunda hai — ya oh naam te phone number daso jis te booking hoyi si.",
    },
    "booking_status": {
        "en": "Your booking {ref}: {item_name} on {date} at {time}, for {name2}. Status: {status_text}.",
        "ro-ur": "Aap ki booking {ref}: {item_name}, {date} ko {time} par, {name2} ke naam se. Status: {status_text}.",
        "ur": "آپ کی بکنگ {ref}: {item_name}، {date} کو {time} پر، {name2} کے نام سے۔ حیثیت: {status_text}۔",
        "pa-ro": "Tuhadi booking {ref}: {item_name}, {date} nu {time} te, {name2} de naam te. Status: {status_text}.",
    },
    "status_needs_confirmation": {
        "en": "waiting for the owner to confirm the time",
        "ro-ur": "owner se time confirm hone ka intezar hai",
        "ur": "مالک سے وقت کی تصدیق کا انتظار ہے",
        "pa-ro": "malik ton time confirm hon da intezar hai",
    },
    "status_confirmed": {
        "en": "confirmed — see you then",
        "ro-ur": "confirm ho gayi hai",
        "ur": "تصدیق ہو گئی ہے",
        "pa-ro": "confirm ho gayi hai",
    },
    "status_declined": {
        "en": "declined by the business — please pick another time",
        "ro-ur": "business ne mana kar diya hai — koi aur time chun lein",
        "ur": "کاروبار نے منع کر دیا ہے — کوئی اور وقت منتخب کریں",
        "pa-ro": "business ne mana kar ditta hai — hor time chun lo",
    },
    "status_cancelled": {
        "en": "cancelled",
        "ro-ur": "cancel ho gayi hai",
        "ur": "منسوخ ہو گئی ہے",
        "pa-ro": "cancel ho gayi hai",
    },
    "booking_cancelled": {
        "en": "Done — your booking {ref} ({item_name} on {date} at {time}) is cancelled. Would you like to book a different time instead?",
        "ro-ur": "Ho gaya — aap ki booking {ref} ({item_name}, {date} ko {time}) cancel ho gayi. Kya aap koi aur time book karna chahenge?",
        "ur": "ہو گیا — آپ کی بکنگ {ref} ({item_name}، {date} کو {time}) منسوخ ہو گئی۔ کیا آپ کوئی اور وقت بک کرنا چاہیں گے؟",
        "pa-ro": "Ho gaya — tuhadi booking {ref} ({item_name}, {date} nu {time}) cancel ho gayi. Ki tusi hor time book karna chahoge?",
    },
    "booking_already_cancelled": {
        "en": "That booking {ref} is already cancelled. Would you like to make a new booking instead?",
        "ro-ur": "Wo booking {ref} pehle se cancel hai. Kya aap nayi booking karna chahenge?",
        "ur": "وہ بکنگ {ref} پہلے سے منسوخ ہے۔ کیا آپ نئی بکنگ کرنا چاہیں گے؟",
        "pa-ro": "Oh booking {ref} pehlan ton cancel hai. Ki tusi nayi booking karna chahoge?",
    },
    "booking_change_ask_date": {
        "en": "No problem — let's change booking {ref} ({item_name}). Which new day would you like? You can say 'tomorrow', 'Friday', or a date like 2026-12-05.",
        "ro-ur": "Koi baat nahi — chaliye booking {ref} ({item_name}) badalte hain. Konsa naya din chahiye? Aap 'kal', 'Jumma', ya tareekh jaise 2026-12-05 likh sakte hain.",
        "ur": "کوئی بات نہیں — چلیے بکنگ {ref} ({item_name}) بدلتے ہیں۔ کون سا نیا دن چاہیے؟ آپ 'کل'، 'جمعہ'، یا تاریخ جیسے 2026-12-05 لکھ سکتے ہیں۔",
        "pa-ro": "Koi gal nahi — chalo booking {ref} ({item_name}) badalde haan. Kehra nawa din chahida hai? Tusi 'kall', 'Jumma', ya tareekh jiven 2026-12-05 likh sakde ho.",
    },
    "booking_change_ask_time": {
        "en": "And what time on {date}? For example '10:30' or '2pm'.",
        "ro-ur": "{date} ko kis time? Masalan '10:30' ya '2pm'.",
        "ur": "{date} کو کس وقت؟ مثلاً '10:30' یا '2pm'۔",
        "pa-ro": "{date} nu kis time? Jiven '10:30' ya '2pm'.",
    },
    "booking_changed": {
        "en": "Done — your booking {ref} is now {item_name} on {date} at {time}. The owner will confirm the new time. Anything else I can help with?",
        "ro-ur": "Ho gaya — aap ki booking {ref} ab {item_name}, {date} ko {time} par hai. Owner naya time confirm karega. Aur kuch madad chahiye?",
        "ur": "ہو گیا — آپ کی بکنگ {ref} اب {item_name}، {date} کو {time} پر ہے۔ مالک نیا وقت کی تصدیق کرے گا۔ اور کچھ مدد چاہیے؟",
        "pa-ro": "Ho gaya — tuhadi booking {ref} hun {item_name}, {date} nu {time} te hai. Malik nawa time confirm karega. Hor kuj madad chahidi hai?",
    },
}


def reply(key: str, language: str, **kwargs: str) -> str:
    """Render a reply template in the visitor's language."""
    lang = language if language in T.get(key, {}) else "en"
    template = T[key].get(lang, T[key]["en"])
    try:
        return template.format(**kwargs)
    except KeyError:
        return template
