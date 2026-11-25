# Live Receptionist

A universal, multilingual AI receptionist for any small business — salon,
clinic, bakery, academy, restaurant, shop, or anything else.

A business owner opens the site, types their business name, picks a type,
adds their own items with prices, and instantly gets a live receptionist
visitors can chat with. The receptionist:

- **Answers only from the business's own data** — services, prices, hours.
  It never invents a price, a service, or an opening time.
- **Speaks the visitor's language** — English, Urdu (script), Roman Urdu,
  and Roman Punjabi. It detects the language and replies in the same one.
  (Punjabi written in Shahmukhi script shares the Urdu script, so those
  messages get Urdu-script replies.)
- **Books appointments** for salons and clinics, and **takes orders** for
  bakeries, restaurants and shops. Academies get course and fee enquiries.
- **Visitors can manage bookings in chat** — change the day/time or cancel
  by booking reference (`BK-...`), and ask for the booking status. The
  owner confirms or declines bookings from the dashboard.
- **Remembers the conversation** — ask about a service, then say "book it"
  or "kal ka time?" and the receptionist knows which service and day you
  mean.
- **Real AI brain (optional, free)** — with a free Groq key, the
  receptionist understands free-form messages in any language, not just
  the four covered by the rules. Every AI draft is checked against the
  business's real prices and items first; anything invented is discarded
  and the rule-based answer is used instead.
- **Handles problems** — wrong order, late delivery, refund, fee question.
  If the owner entered a policy that covers it, the receptionist quotes it;
  otherwise it collects the visitor's details and logs an **open issue**
  on the owner dashboard, marked "needs callback".
- **Saves every lead** — every try-it session, booking, order and open
  issue appears on the owner dashboard, with counts, conversion
  (chats → bookings/orders) and recent activity.

No API key is needed. If a `GROQ_API_KEY` is set, Groq powers the real
AI brain for messages the rules cannot handle, and rephrases finished,
fact-checked answers in the visitor's language — facts are never
changed, and the key is never mentioned to the visitor.

Built by **Amina Abru** as a client-winning demo and portfolio piece.

## Live demos

The app ships with four pre-loaded demo businesses:

- **Dune Hair & Beauty, Edinburgh** — a real salon, with its 19 real
  published services and prices (verified 2026-11-24 from the salon's
  own price list). Its opening hours were not published, so they are
  deliberately left blank: the receptionist says so honestly and books
  with a "needs confirmation" status instead of guessing. Dune is closed
  on Mondays.
- **Sunrise Bakery — Sample**, **Bright Future Academy — Sample** and
  **CareFirst Clinic — Sample** — fictional businesses with fictional
  prices, clearly labelled "Sample" everywhere, so visitors can try
  orders, course questions and clinic bookings too.

Try it: ask *"men's haircut kitne ka hai"* — you get £22, in Roman Urdu.
Then say *"book it"* — the receptionist remembers the haircut and asks
for the day.

## Tech

- Python 3.11+ / FastAPI — one app serves the API and the frontend
- Plain HTML/CSS/JS frontend — no framework, no build step
- JSON-file storage by default (`data/`); MongoDB Atlas when
  `MONGODB_URI` is set
- Sentry error monitoring when `SENTRY_DSN` is set
- `pytest` — 49 tests covering language detection, pricing, booking
  validation and management, order flows, academy enquiries, issue
  logging, conversation memory, Groq validation (mocked), sample demos
  and dashboard analytics

## Run locally (Windows PowerShell)

Every line below is a real command — paste one at a time.

```powershell
cd live-receptionist
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m pytest
py -m uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000 in your browser.

On macOS / Linux the same steps are:

```bash
cd live-receptionist
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest
python -m uvicorn app.main:app --reload
```

## Configuration (.env)

Copy `.env.example` to `.env` and fill in only what you use. All three
are optional — the app works fully without any of them.

```text
GROQ_API_KEY=    # optional: real AI brain (free tier) — see below
MONGODB_URI=     # optional: MongoDB Atlas instead of JSON files
SENTRY_DSN=      # optional: Sentry error monitoring
```

Never commit `.env`. It is already in `.gitignore`, along with `data/`.

## Free Groq key (2 minutes, no card)

The real AI brain needs a free Groq API key. Without it the app still
works fully on the rule-based engine — the key only adds understanding
of unusual phrasings and other languages.

1. Go to https://console.groq.com and sign up (email or Google/GitHub).
2. Open **API Keys** → **Create API Key**. Copy it once — Groq shows it
   only once.
3. Put it in your `.env` file: `GROQ_API_KEY=gsk_...`
4. On Azure, add the same value as an Application Setting instead
   (never put the key in the repo).

The free tier is enough for the demo and for a small business's pilot.
Groq's model is `llama-3.3-70b-versatile`. Every draft the model writes
is validated against the business's real prices and items before it is
shown — see `app/groq_client.py:validate_llm_reply`.

## Voice (listen-only)

Visitors who prefer listening to reading can hear the receptionist
instead. Every receptionist reply in the chat has a **🔊 Listen**
button that reads that reply out loud (tap again to stop), and a
**Read aloud** toggle in the chat header speaks each new reply
automatically.

- Uses the browser's built-in SpeechSynthesis — no API key, no server
  cost, nothing is recorded or sent anywhere.
- The voice matches the reply's language: Urdu voice for Urdu and
  Roman Urdu (so Roman Urdu sounds right), Punjabi voice when the
  device has one, English otherwise. If the device has no matching
  voice it falls back to the default voice.
- Listen-only by design: there is no microphone, no speech
  recognition, and no permissions prompt. The visitor always types.
- If the browser has no speech synthesis at all, the buttons are
  hidden and the chat shows a short note ("Voice playback is not
  supported in this browser — try Chrome").

Voice quality depends on the visitor's browser and device — an Urdu
voice may not exist on every device, and some browsers only load
voices after the first tap. See `static/app.js` (`pickVoice`,
`speakText`).

## API

| Method | Path | What it does |
|---|---|---|
| GET | `/api/health` | Health check |
| GET | `/api/demo` | The pre-loaded demo business (Dune) |
| GET | `/api/demos` | All demo businesses: Dune + 3 labelled samples |
| POST | `/api/businesses` | Create a receptionist for a business |
| GET | `/api/businesses` | List businesses |
| GET | `/api/templates/{type}` | Sample items for a business type |
| POST | `/api/sessions` | Start a try-it chat session |
| POST | `/api/sessions/{id}/messages` | Send a message, get the reply |
| POST | `/api/bookings` | Create a booking (validated) |
| POST | `/api/bookings/{id}/confirm` | Owner confirms a booking |
| POST | `/api/bookings/{id}/decline` | Owner declines a booking |
| GET | `/api/dashboard` | Lead list + analytics (counts, conversion, recent activity) |
| POST | `/api/issues/{id}/resolve` | Mark an issue resolved |

Booking management in chat: a visitor can say "cancel my booking
BK-XXXXXX", "change my booking to Friday", or "what is the status of my
booking BK-XXXXXX". Without a reference the receptionist asks for it, or
uses the booking from the same conversation.

Booking validation: the service must exist, the date must not be in the
past or on a closed day, and the time must be inside opening hours when
the business listed them. If hours were not listed, the booking is still
taken but marked `needs_confirmation` and the visitor is told the owner
will confirm the time.

## Deploy to Azure App Service (student credit: $100, no card)

You already have Azure for Students claimed ($100 credit, expires
26 July 2027). Deploy from the Azure portal:

1. In the Azure portal, create an **App Service → Web App**.
   Runtime stack: **Python 3.12**, region: UK South (near your clients),
   plan: **Free (F1)** while testing, then Basic B1 if you need
   always-on.
2. Deployment centre → connect your GitHub repo
   (`aminaahsan925/live-receptionist`) and let it deploy from `main`.
   Or use **Local Git / ZIP deploy** from your machine.
3. In the app's **Configuration → Application settings**, add:
   - `SCM_DO_BUILD_DURING_DEPLOYMENT` = `true`
   - `WEBSITES_PORT` = `8000`
   - Optional: `GROQ_API_KEY`, `MONGODB_URI`, `SENTRY_DSN`
4. Add a startup command: `uvicorn app.main:app --host 0.0.0.0 --port 8000`
5. Browse to `https://<your-app-name>.azurewebsites.net`.

Or with the Azure CLI (after `az login`):

```bash
az webapp up --name live-receptionist-amina --resource-group live-receptionist-rg --runtime "PYTHON:3.12" --sku F1
az webapp config appsettings set --name live-receptionist-amina --resource-group live-receptionist-rg --settings SCM_DO_BUILD_DURING_DEPLOYMENT=true WEBSITES_PORT=8000
az webapp config set --name live-receptionist-amina --resource-group live-receptionist-rg --startup-file "uvicorn app.main:app --host 0.0.0.0 --port 8000"
```

Notes:

- The app needs a `startup.sh` / startup command because App Service
  does not guess the FastAPI entry point.
- JSON storage works on App Service but does not survive a redeploy or
  scale-out — for the live site, set `MONGODB_URI` to your Atlas
  cluster (free $50 student credit) so leads are kept safely.
- Keep the App Service plan on Free/B1 while the $100 credit lasts;
  the app uses no paid Azure services by default.

## Honest limits

- Language coverage is rule-based, not a translation model: English,
  Urdu script, Roman Urdu and Roman Punjabi are covered for the common
  intents (price, booking, order, hours, location, problem). Other
  languages fall back to English replies — unless a Groq key is set, in
  which case the AI brain answers in the visitor's language, still
  grounded in the business's real data and validated before it is shown.
- Punjabi in Shahmukhi script is answered in Urdu script — the two share
  a script and cannot be told apart reliably from short messages.
- Date parsing understands today / tomorrow / weekday names /
  YYYY-MM-DD and the Roman Urdu equivalents (aaj, kal, parson, Jumma…).
  Unusual date phrasings ask the visitor to rephrase.
- Booking times are validated against the hours the owner entered. If
  the owner left hours blank, times are accepted and flagged for the
  owner to confirm — never silently treated as confirmed.
- The AI brain only answers when the rules cannot: bookings, orders and
  issue flows stay rule-based so references and validations are exact.
  A Groq draft that quotes a price or item not in the business data is
  discarded and the rule-based answer is used instead.
- Sentry wiring is present but untested live (no DSN — it activates
  only with one). MongoDB storage is code-reviewed, not live-tested
  (no URI; falls back to JSON with a warning if unreachable).
