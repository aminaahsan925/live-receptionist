"""Tests for the Live Receptionist.

Covers: answering from business data, booking validation, session creation,
multilingual replies, order flows, academy enquiries, and issue logging.
Run with:  py -m pytest   (Windows)   or   pytest   (Linux/macOS)
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.brain import Brain, parse_date, parse_time  # noqa: E402
from app.language import detect_intent, detect_language  # noqa: E402
from app.models import Business, Item  # noqa: E402
from app.store import JsonStore  # noqa: E402


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def tmp_store(tmp_path):
    return JsonStore(str(tmp_path))


@pytest.fixture()
def dune(tmp_store):
    from app.dune_data import DUNE_CLOSED_DAYS, DUNE_SERVICES

    business = Business(
        id="dune1", name="Dune Hair & Beauty", type="salon",
        items=list(DUNE_SERVICES),
        opening_hours="Closed Mondays.",
        closed_days=list(DUNE_CLOSED_DAYS),
        location="15 London Road, Edinburgh EH7 5AT",
        created_at="2026-11-25T00:00:00",
    )
    tmp_store.insert("businesses", business.model_dump())
    return business


@pytest.fixture()
def bakery(tmp_store):
    business = Business(
        id="bake1", name="Rose Bakery", type="bakery",
        items=[
            Item(name="Croissant", price="£2.50"),
            Item(name="Sourdough Loaf", price="£4.50"),
            Item(name="Chocolate Cake", price="£28"),
        ],
        opening_hours="Mon–Sat 8am–6pm.",
        open_time="08:00", close_time="18:00", closed_days=["Sunday"],
        created_at="2026-11-25T00:00:00",
    )
    tmp_store.insert("businesses", business.model_dump())
    return business


@pytest.fixture()
def academy(tmp_store):
    business = Business(
        id="acad1", name="Bright Academy", type="academy",
        items=[
            Item(name="Python Basics Course", price="£99", duration="4 weeks"),
            Item(name="Spoken English Course", price="£79", duration="6 weeks"),
        ],
        opening_hours="Mon–Sat 10am–8pm.",
        created_at="2026-11-25T00:00:00",
    )
    tmp_store.insert("businesses", business.model_dump())
    return business


def new_session(tmp_store, business_id: str) -> dict:
    session = {"id": "sess1", "business_id": business_id, "created_at": "2026-11-25T00:00:00", "state": {}}
    tmp_store.insert("sessions", session)
    return session


def chat(brain: Brain, business: Business, session: dict, text: str) -> dict:
    return brain.handle(business, session, text)


# ---------------------------------------------------------------------------
# Language detection
# ---------------------------------------------------------------------------

def test_detect_english():
    assert detect_language("How much is a haircut?") == "en"


def test_detect_roman_urdu():
    assert detect_language("men's haircut kitne ka hai") == "ro-ur"


def test_detect_roman_punjabi():
    assert detect_language("kiddan, kinne da hai croissant?") == "pa-ro"


def test_detect_urdu_script():
    assert detect_language("بال کٹوانے کی قیمت کیا ہے؟") == "ur"


def test_detect_intent_multilingual():
    assert detect_intent("kitne ka hai", "ro-ur") == "price"
    assert detect_intent("booking karni hai", "ro-ur") == "booking"
    assert detect_intent("order karna hai", "ro-ur") == "order"
    assert detect_intent("mera order galat aaya", "ro-ur") == "issue"


# ---------------------------------------------------------------------------
# Answering from business data
# ---------------------------------------------------------------------------

def test_price_answer_english(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "How much is a men's haircut?")
    # Must be the direct price answer, NOT the "we don't offer that" fallback
    # (which also lists £22 among all services).
    assert "costs £22" in result["reply"]
    assert "30 mins" in result["reply"]
    assert "don't offer" not in result["reply"]


def test_price_answer_roman_urdu(tmp_store, dune):
    """A Roman Urdu price question is answered correctly, in Roman Urdu."""
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "men's haircut kitne ka hai")
    # Direct price answer in Roman Urdu — not the "we don't offer" fallback
    # (which also happens to list £22 among all services).
    assert "ki price £22" in result["reply"]
    assert "don't offer" not in result["reply"]
    assert "offer nahi karte" not in result["reply"]
    assert result["language"] == "ro-ur"


def test_price_answer_urdu_script(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "مینز ہیئر کٹ کی قیمت کیا ہے؟")
    # Direct price answer in Urdu script — not the fallback list.
    assert "کی قیمت £22" in result["reply"]
    assert "معاف" not in result["reply"]
    assert result["language"] == "ur"


def test_unknown_service_handled_honestly(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "How much is a manicure?")
    assert "don't offer" in result["reply"]
    assert "Men's Haircut" in result["reply"]  # offers the real list instead
    assert "£" in result["reply"]


def test_hours_answered_from_business(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "When are you open?")
    assert "Closed Mondays" in result["reply"]


def test_no_invented_facts(tmp_store, dune):
    """The receptionist never invents a price for something not listed."""
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "How much is a pedicure and a facial?")
    assert "£" not in result["reply"] or "don't offer" in result["reply"]


# ---------------------------------------------------------------------------
# Booking flow
# ---------------------------------------------------------------------------

def test_booking_flow_end_to_end(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    # Dune has no open/close times listed -> booking is stored as
    # "needs_confirmation" and the visitor is told the salon will confirm.
    assert "book" in chat(brain, dune, session, "I want to book")["reply"].lower()
    assert "Ladies Blow Dry" in chat(brain, dune, session, "Ladies Blow Dry")["reply"]
    r = chat(brain, dune, session, "tomorrow")
    assert "time" in r["reply"].lower()
    r = chat(brain, dune, session, "10:30")
    assert "name" in r["reply"].lower()
    r = chat(brain, dune, session, "Lana")
    assert "phone" in r["reply"].lower()
    r = chat(brain, dune, session, "07123 456789")
    assert r["action"] == "booking_created"
    assert r["reference"].startswith("BK-")
    assert "Ladies Blow Dry" in r["reply"]
    bookings = tmp_store.all("bookings")
    assert len(bookings) == 1
    assert bookings[0]["customer_name"] == "Lana"
    assert bookings[0]["status"] == "needs_confirmation"


def test_booking_bad_time_rejected(tmp_store, bakery):
    """A time outside opening hours is rejected, not booked."""
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    # Bakery takes orders, but booking flow still validates hours via API:
    # use the direct booking endpoint logic through the brain's helpers.
    from app.brain import time_within_hours

    assert time_within_hours("07:00", bakery) is False
    assert time_within_hours("10:00", bakery) is True
    assert time_within_hours("18:00", bakery) is False  # closing time, not bookable


def test_booking_closed_day_rejected(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    chat(brain, dune, session, "I want to book")
    chat(brain, dune, session, "Men's Haircut")
    # Find the next Monday and try to book it.
    today = date.today()
    days_ahead = (0 - today.weekday()) % 7 or 7
    monday = today + timedelta(days=days_ahead)
    result = chat(brain, dune, session, monday.isoformat())
    assert "closed" in result["reply"].lower()
    assert tmp_store.all("bookings") == []


def test_parse_date_and_time():
    today = date(2026, 11, 25)  # a Wednesday
    assert parse_date("tomorrow", today) == date(2026, 11, 26)
    assert parse_date("Friday", today) == date(2026, 11, 27)
    assert parse_date("2026-12-05", today) == date(2026, 12, 5)
    assert parse_date("kal", today) == date(2026, 11, 26)
    assert parse_time("10:30") == "10:30"
    assert parse_time("2pm") == "14:00"
    assert parse_time("9am") == "09:00"


# ---------------------------------------------------------------------------
# Bakery order flow
# ---------------------------------------------------------------------------

def test_bakery_order_flow(tmp_store, bakery):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    r = chat(brain, bakery, session, "I want to order")
    assert "Croissant" in r["reply"]
    r = chat(brain, bakery, session, "2 croissants and 1 chocolate cake")
    assert "2 × Croissant" in r["reply"]
    assert "1 × Chocolate Cake" in r["reply"]
    r = chat(brain, bakery, session, "yes")
    assert "name" in r["reply"].lower()
    r = chat(brain, bakery, session, "Amina")
    assert "phone" in r["reply"].lower()
    r = chat(brain, bakery, session, "07123 456789")
    assert r["action"] == "order_created"
    assert r["reference"].startswith("OR-")
    orders = tmp_store.all("orders")
    assert len(orders) == 1
    assert orders[0]["customer_name"] == "Amina"
    assert orders[0]["items"][0]["name"] == "Croissant"
    assert orders[0]["items"][0]["quantity"] == 2


def test_bakery_order_roman_urdu(tmp_store, bakery):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    r = chat(brain, bakery, session, "mujhe order karna hai")
    assert "Croissant" in r["reply"]
    r = chat(brain, bakery, session, "2 croissant")
    assert "2 × Croissant" in r["reply"]


# ---------------------------------------------------------------------------
# Academy enquiry
# ---------------------------------------------------------------------------

def test_academy_enquiry(tmp_store, academy):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "acad1")
    r = chat(brain, academy, session, "Python Basics Course ki fee kitni hai?")
    assert "£99" in r["reply"]
    assert "4 weeks" in r["reply"]
    r = chat(brain, academy, session, "What courses do you offer?")
    assert "Python Basics Course" in r["reply"]
    assert "Spoken English Course" in r["reply"]


# ---------------------------------------------------------------------------
# Issue handling
# ---------------------------------------------------------------------------

def test_issue_logged_as_open(tmp_store, bakery):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    r = chat(brain, bakery, session, "My order arrived late and one cake was wrong")
    assert "sorry" in r["reply"].lower() or "what happened" in r["reply"].lower()
    r = chat(brain, bakery, session, "The chocolate cake was missing and delivery was 2 hours late, order OR-ABC123")
    assert "name" in r["reply"].lower() or "phone" in r["reply"].lower()
    r = chat(brain, bakery, session, "Sara 0301 2345678")
    assert r["action"] == "issue_created"
    assert r["reference"].startswith("IS-")
    issues = tmp_store.all("issues")
    assert len(issues) == 1
    assert issues[0]["status"] == "open"
    assert issues[0]["problem_type"] in ("late_delivery", "wrong_order", "other")
    assert "OR-ABC123" in issues[0]["summary"]


def test_issue_with_policy(tmp_store, bakery):
    bakery.policies = "Wrong orders are replaced free. Refunds within 7 days."
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    r = chat(brain, bakery, session, "I want a refund, my order was wrong")
    assert "replaced free" in r["reply"] or "Refund" in r["reply"]


def test_issue_with_policy_full_flow(tmp_store, bakery):
    """Policy quoted first; visitor gives details instead of yes/no; the
    issue must still be logged as open with the real problem text."""
    bakery.policies = "Wrong orders are replaced free. Refunds within 7 days."
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    chat(brain, bakery, session, "My order arrived late and one cake was wrong")
    r = chat(brain, bakery, session,
             "The chocolate cake was missing and delivery was 2 hours late, order OR-ABC123")
    assert "name" in r["reply"].lower() or "phone" in r["reply"].lower()
    r = chat(brain, bakery, session, "Sara 0301 2345678")
    assert r["action"] == "issue_created"
    assert r["reference"].startswith("IS-")
    issues = tmp_store.all("issues")
    assert len(issues) == 1
    assert issues[0]["status"] == "open"
    assert "OR-ABC123" in issues[0]["summary"]
    assert "chocolate cake" in issues[0]["summary"].lower()


# ---------------------------------------------------------------------------
# API: sessions, bookings, dashboard
# ---------------------------------------------------------------------------

@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RECEPTIONIST_DATA_DIR", str(tmp_path))
    import importlib

    import app.main as main

    importlib.reload(main)
    return TestClient(main.app)


def test_api_session_creation_and_chat(client):
    demo = client.get("/api/demo").json()
    assert demo["name"] == "Dune Hair & Beauty"
    assert len(demo["items"]) == 19
    session = client.post("/api/sessions", json={"business_id": demo["id"]}).json()
    assert session["id"]
    reply = client.post(f"/api/sessions/{session['id']}/messages",
                        json={"text": "men's haircut kitne ka hai"}).json()
    assert "£22" in reply["reply"]
    assert reply["language"] == "ro-ur"


def test_api_booking_validation(client):
    demo = client.get("/api/demo").json()
    # Unknown service rejected.
    r = client.post("/api/bookings", json={
        "business_id": demo["id"], "service": "Manicure",
        "date": "2026-12-01", "time": "10:00",
        "customer_name": "Test", "customer_phone": "07123456789"})
    assert r.status_code == 422
    # Past date rejected.
    r = client.post("/api/bookings", json={
        "business_id": demo["id"], "service": "Men's Haircut",
        "date": "2020-01-01", "time": "10:00",
        "customer_name": "Test", "customer_phone": "07123456789"})
    assert r.status_code == 422
    # Good booking stored (Dune hours unknown -> needs_confirmation).
    r = client.post("/api/bookings", json={
        "business_id": demo["id"], "service": "Men's Haircut",
        "date": "2026-12-02", "time": "10:00",
        "customer_name": "Test", "customer_phone": "07123456789"})
    assert r.status_code == 201
    assert r.json()["reference"].startswith("BK-")
    dash = client.get("/api/dashboard").json()
    assert len(dash["bookings"]) == 1


def test_api_business_creation_validation(client):
    r = client.post("/api/businesses", json={"name": "", "type": "salon", "items": []})
    assert r.status_code == 422
    r = client.post("/api/businesses", json={
        "name": "Test Bakery", "type": "bakery",
        "items": [{"name": "Croissant", "price": "£2.50", "duration": ""}]})
    assert r.status_code == 201
    assert r.json()["name"] == "Test Bakery"


def test_api_templates(client):
    tpl = client.get("/api/templates/bakery").json()
    assert len(tpl["items"]) == 3
    assert client.get("/api/templates/nope").status_code == 404
