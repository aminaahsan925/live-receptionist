"""Live Receptionist — FastAPI app.

Serves the API and the plain HTML/JS frontend from one app, so it deploys
cleanly to Azure App Service as a single service.

Endpoints:
  GET  /                      landing page (static)
  GET  /api/health            health check
  GET  /api/demo              the pre-loaded demo business (Dune Hair & Beauty)
  POST /api/businesses        create a receptionist for a business
  GET  /api/businesses        list businesses
  GET  /api/businesses/{id}   one business
  GET  /api/templates/{type}  sample template items for a business type
  POST /api/sessions          start a try-it chat session
  GET  /api/sessions/{id}/messages
  POST /api/sessions/{id}/messages   send a visitor message, get the reply
  POST /api/bookings          create a booking directly
  GET  /api/dashboard         lead list: sessions, bookings, orders, issues
"""

from __future__ import annotations

import logging
import os

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import VERSION, brain as brain_mod
from .dune_data import (
    DUNE_CLOSED_DAYS,
    DUNE_EMAIL,
    DUNE_LOCATION,
    DUNE_NAME,
    DUNE_PHONE,
    DUNE_SERVICES,
    DUNE_TYPE,
)
from .models import (
    Booking,
    BookingCreate,
    Business,
    BusinessCreate,
    ChatRequest,
    ChatResponse,
    Issue,
    Order,
    Session,
    SessionCreate,
)
from .store import build_store, new_id, new_reference, now_iso
from .templates import SAMPLE_TEMPLATES, TEMPLATE_HOURS

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("live-receptionist")

# Sentry activates ONLY if SENTRY_DSN is set in the environment.
SENTRY_DSN = os.environ.get("SENTRY_DSN", "").strip()
if SENTRY_DSN:
    try:
        import sentry_sdk

        sentry_sdk.init(dsn=SENTRY_DSN, traces_sample_rate=0.1)
        logger.info("Sentry enabled")
    except Exception as exc:  # noqa: BLE001 — Sentry must never break the app
        logger.warning("Sentry init failed: %s", exc)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.environ.get("RECEPTIONIST_DATA_DIR", os.path.join(BASE_DIR, "data"))
STATIC_DIR = os.path.join(BASE_DIR, "static")

store = build_store(DATA_DIR)
brain = brain_mod.Brain(store)


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_demo_business()
    yield


app = FastAPI(title="Live Receptionist", version=VERSION, lifespan=lifespan)


# ---------------------------------------------------------------------------
# Demo business: Dune Hair & Beauty (real verified data, see dune_data.py)
# ---------------------------------------------------------------------------

def ensure_demo_business() -> dict:
    existing = store.find("businesses", is_demo=True)
    if existing:
        return existing[0]
    demo = BusinessCreate(
        name=DUNE_NAME,
        type=DUNE_TYPE,  # type: ignore[arg-type]
        items=list(DUNE_SERVICES),
        opening_hours="Closed Mondays. Opening hours not published — the salon confirms times by phone.",
        closed_days=list(DUNE_CLOSED_DAYS),
        location=DUNE_LOCATION,
        owner_email=DUNE_EMAIL,
        owner_phone=DUNE_PHONE,
        is_demo=True,
    )
    record = {**demo.model_dump(), "id": new_id(), "created_at": now_iso()}
    store.insert("businesses", record)
    logger.info("Seeded demo business: %s", DUNE_NAME)
    return record


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.get("/chat", include_in_schema=False)
def chat_page() -> FileResponse:
    return FileResponse(os.path.join(STATIC_DIR, "chat.html"))


@app.get("/dashboard", include_in_schema=False)
def dashboard_page() -> FileResponse:
    return FileResponse(os.path.join(STATIC_DIR, "dashboard.html"))


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

@app.get("/api/health")
def health() -> dict:
    storage = "mongodb" if store.__class__.__name__ == "MongoStore" else "json"
    return {"status": "ok", "version": VERSION, "storage": storage}


@app.get("/api/demo")
def demo() -> dict:
    return ensure_demo_business()


@app.post("/api/businesses", status_code=201)
def create_business(payload: BusinessCreate) -> dict:
    if not payload.name.strip():
        raise HTTPException(status_code=422, detail="Business name is required.")
    if not payload.items:
        raise HTTPException(status_code=422, detail="Add at least one item (service, menu item or course).")
    record = {**payload.model_dump(), "id": new_id(), "created_at": now_iso()}
    store.insert("businesses", record)
    return record


@app.get("/api/businesses")
def list_businesses() -> list[dict]:
    return store.all("businesses")


@app.get("/api/businesses/{business_id}")
def get_business(business_id: str) -> dict:
    record = store.get("businesses", business_id)
    if not record:
        raise HTTPException(status_code=404, detail="Business not found.")
    return record


@app.get("/api/templates/{business_type}")
def get_template(business_type: str) -> dict:
    if business_type not in SAMPLE_TEMPLATES:
        raise HTTPException(status_code=404, detail="Unknown business type.")
    return {
        "type": business_type,
        "items": [item.model_dump() for item in SAMPLE_TEMPLATES[business_type]],
        "opening_hours": TEMPLATE_HOURS[business_type],
    }


@app.post("/api/sessions", status_code=201)
def create_session(payload: SessionCreate) -> dict:
    business = store.get("businesses", payload.business_id)
    if not business:
        raise HTTPException(status_code=404, detail="Business not found.")
    record = Session(id=new_id(), business_id=payload.business_id,
                     created_at=now_iso()).model_dump()
    store.insert("sessions", record)
    return record


def _business_or_404(business_id: str) -> Business:
    record = store.get("businesses", business_id)
    if not record:
        raise HTTPException(status_code=404, detail="Business not found.")
    return Business(**record)


@app.get("/api/sessions/{session_id}/messages")
def list_messages(session_id: str) -> list[dict]:
    session = store.get("sessions", session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    return store.find("messages", session_id=session_id)


@app.post("/api/sessions/{session_id}/messages")
def send_message(session_id: str, payload: ChatRequest) -> ChatResponse:
    session = store.get("sessions", session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found.")
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=422, detail="Message is empty.")
    business = _business_or_404(session["business_id"])
    store.insert("messages", {"id": new_id(), "session_id": session_id,
                              "role": "visitor", "text": text, "created_at": now_iso()})
    result = brain.handle(business, session, text)
    store.update("sessions", session_id, {"state": session.get("state") or {}})
    store.insert("messages", {"id": new_id(), "session_id": session_id,
                              "role": "receptionist", "text": result["reply"],
                              "created_at": now_iso()})
    return ChatResponse(**result)


@app.post("/api/bookings", status_code=201)
def create_booking(payload: BookingCreate) -> dict:
    """Direct booking endpoint (used by the dashboard/tests and by the
    booking form). Validates service, date and time against the business."""
    business = _business_or_404(payload.business_id)
    names = [item.name.lower() for item in business.items]
    if payload.service.lower() not in names:
        raise HTTPException(status_code=422, detail=f"Unknown service: {payload.service}")
    try:
        from datetime import date as _date

        day = _date.fromisoformat(payload.date)
    except ValueError:
        raise HTTPException(status_code=422, detail="Date must be YYYY-MM-DD.") from None
    if day < _date.today():
        raise HTTPException(status_code=422, detail="Date is in the past.")
    if business.closed_days and day.strftime("%A") in business.closed_days:
        raise HTTPException(status_code=422, detail=f"Closed on {day.strftime('%A')}.")
    within = brain_mod.time_within_hours(payload.time, business)
    if within is False:
        raise HTTPException(status_code=422, detail="Time is outside opening hours.")
    record = Booking(**{**payload.model_dump(), "id": new_id(),
                        "reference": new_reference("BK"),
                        "status": "needs_confirmation" if within is None else "confirmed",
                        "created_at": now_iso()}).model_dump()
    store.insert("bookings", record)
    return record


@app.get("/api/dashboard")
def dashboard() -> dict:
    """The lead list: every try-it session, booking, order and open issue."""
    return {
        "sessions": sorted(store.all("sessions"), key=lambda r: r["created_at"], reverse=True),
        "bookings": sorted(store.all("bookings"), key=lambda r: r["created_at"], reverse=True),
        "orders": sorted(store.all("orders"), key=lambda r: r["created_at"], reverse=True),
        "issues": sorted(store.all("issues"), key=lambda r: r["created_at"], reverse=True),
        "businesses": store.all("businesses"),
    }


@app.post("/api/issues/{issue_id}/resolve")
def resolve_issue(issue_id: str) -> dict:
    updated = store.update("issues", issue_id, {"status": "resolved"})
    if not updated:
        raise HTTPException(status_code=404, detail="Issue not found.")
    return updated
