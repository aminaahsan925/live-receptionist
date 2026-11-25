"""Tests for the power-ups (v1.1.0).

Covers: Groq real-AI brain (mocked — never a real key), booking
management (change/cancel/status), sample demo businesses, conversation
memory, dashboard analytics, and the new booking confirm/decline API.
Run with:  py -m pytest   (Windows)   or   pytest   (Linux/macOS)
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import app.groq_client as groq_client  # noqa: E402
from app.brain import Brain  # noqa: E402
from app.models import Business, Item  # noqa: E402
from app.store import JsonStore  # noqa: E402


# ---------------------------------------------------------------------------
# Fixtures (same shape as the original suite, kept local to this file)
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


def new_session(tmp_store, business_id: str) -> dict:
    session = {"id": "sess1", "business_id": business_id, "created_at": "2026-11-25T00:00:00", "state": {}}
    tmp_store.insert("sessions", session)
    return session


def chat(brain: Brain, business: Business, session: dict, text: str) -> dict:
    return brain.handle(business, session, text)


def insert_booking(tmp_store, business_id: str, ref: str = "BK-ABC123",
                   service: str = "Men's Haircut", day: str | None = None,
                   time: str = "10:30", status: str = "needs_confirmation") -> dict:
    day = day or (date.today() + timedelta(days=1)).isoformat()
    booking = {
        "id": "b-test01", "business_id": business_id, "session_id": "sess1",
        "service": service, "date": day, "time": time,
        "customer_name": "Lana", "customer_phone": "07123456789",
        "reference": ref, "status": status, "created_at": "2026-11-25T00:00:00",
    }
    tmp_store.insert("bookings", booking)
    return booking


def book_via_chat(brain, business, session) -> str:
    """Run the full booking flow and return the reference."""
    chat(brain, business, session, "I want to book")
    chat(brain, business, session, "Ladies Blow Dry")
    chat(brain, business, session, "tomorrow")
    chat(brain, business, session, "10:30")
    chat(brain, business, session, "Lana")
    result = chat(brain, business, session, "07123 456789")
    assert result["action"] == "booking_created"
    return result["reference"]


# ---------------------------------------------------------------------------
# 1. Groq validation — invented facts are rejected
# ---------------------------------------------------------------------------

def test_validate_llm_reply_accepts_real_price(tmp_store, dune):
    draft = "The Men's Haircut costs £22 and takes 30 mins. Would you like to book it?"
    assert groq_client.validate_llm_reply(draft, dune) is True


def test_validate_llm_reply_rejects_invented_price(tmp_store, dune):
    draft = "Sure! Bridal Makeup costs £50 and takes 1 hour."
    assert groq_client.validate_llm_reply(draft, dune) is False


def test_validate_llm_reply_rejects_invented_item_with_price(tmp_store, dune):
    draft = "Our Bridal Makeup Package is £99 and includes a full makeover."
    assert groq_client.validate_llm_reply(draft, dune) is False


def test_validate_llm_reply_accepts_plain_prose(tmp_store, dune):
    assert groq_client.validate_llm_reply("Hello! How can I help you today?", dune) is True


def test_validate_llm_reply_rejects_too_long(tmp_store, dune):
    assert groq_client.validate_llm_reply("x" * 2000, dune) is False


# ---------------------------------------------------------------------------
# 1. Groq brain — mocked client, never a real key
# ---------------------------------------------------------------------------

def test_llm_used_for_unusual_phrasing(tmp_store, dune, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        groq_client, "answer_with_groq",
        lambda *a, **k: "We don't offer bridal hair, but our Ladies Blow Dry is from £35. Would you like to book it?")
    monkeypatch.setattr(groq_client, "rephrase_with_groq", lambda *a, **k: None)
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "do you do bridal hair for weddings?")
    assert result["action"] == "llm_answer"
    assert "Ladies Blow Dry" in result["reply"]
    assert "£35" in result["reply"]


def test_llm_hallucination_falls_back_to_rules(tmp_store, dune, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        groq_client, "answer_with_groq",
        lambda *a, **k: "Sure! Bridal Makeup costs £50 and takes 1 hour.")
    monkeypatch.setattr(groq_client, "rephrase_with_groq", lambda *a, **k: None)
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "do you do bridal makeup?")
    # The invented £50 must NOT reach the visitor.
    assert "£50" not in result["reply"]
    assert result["action"] != "llm_answer"
    assert "own information" in result["reply"]


def test_llm_answers_other_languages(tmp_store, dune, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setattr(
        groq_client, "answer_with_groq",
        lambda *a, **k: "La coupe pour homme (Men's Haircut) coûte £22 et dure 30 minutes.")
    monkeypatch.setattr(groq_client, "rephrase_with_groq", lambda *a, **k: None)
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "Combien coûte une coupe de cheveux pour homme ?")
    assert result["action"] == "llm_answer"
    assert "£22" in result["reply"]


def test_no_groq_key_means_no_llm_call(tmp_store, dune, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)

    def _boom(*a, **k):
        raise AssertionError("Groq must not be called without a key")

    monkeypatch.setattr(groq_client, "answer_with_groq", _boom)
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "do you do bridal makeup?")
    assert "own information" in result["reply"]
    assert result["action"] != "llm_answer"


# ---------------------------------------------------------------------------
# 2. Booking management in chat
# ---------------------------------------------------------------------------

def test_booking_cancel_by_ref(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    insert_booking(tmp_store, "dune1")
    result = chat(brain, dune, session, "Please cancel my booking BK-ABC123")
    assert result["action"] == "booking_cancelled"
    assert "BK-ABC123" in result["reply"]
    assert tmp_store.get("bookings", "b-test01")["status"] == "cancelled"


def test_booking_cancel_uses_context_ref(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    ref = book_via_chat(brain, dune, session)
    result = chat(brain, dune, session, "actually, cancel my booking")
    assert result["action"] == "booking_cancelled"
    assert ref in result["reply"]


def test_booking_cancel_asks_for_ref_when_unknown(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "cancel my booking please")
    assert "reference" in result["reply"].lower()
    assert "BK-" in result["reply"]
    # Now give the reference: the booking must be found and cancelled.
    insert_booking(tmp_store, "dune1")
    result = chat(brain, dune, session, "BK-ABC123")
    assert result["action"] == "booking_cancelled"


def test_booking_change_flow(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    ref = book_via_chat(brain, dune, session)
    # Friday from 2026-11-26 (Thursday) is 2026-11-27.
    result = chat(brain, dune, session, "change my booking to Friday")
    assert "time" in result["reply"].lower()
    result = chat(brain, dune, session, "11:00")
    assert result["action"] == "booking_changed"
    assert ref in result["reply"]
    booking = tmp_store.all("bookings")[0]
    assert booking["date"] == "2026-11-27"
    assert booking["time"] == "11:00"


def test_booking_change_to_closed_day_rejected(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    book_via_chat(brain, dune, session)
    result = chat(brain, dune, session, "change my booking to Monday")
    assert "closed" in result["reply"].lower()
    assert tmp_store.all("bookings")[0]["date"] != "2026-11-30"


def test_booking_status_query(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    insert_booking(tmp_store, "dune1")
    result = chat(brain, dune, session, "what is the status of my booking BK-ABC123?")
    assert "BK-ABC123" in result["reply"]
    assert "waiting for the owner" in result["reply"]
    assert "Men's Haircut" in result["reply"]


def test_booking_not_found(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    result = chat(brain, dune, session, "cancel BK-ZZZ999")
    assert "couldn't find" in result["reply"]
    assert "BK-ZZZ999" in result["reply"]


def test_booking_already_cancelled(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    insert_booking(tmp_store, "dune1", status="cancelled")
    result = chat(brain, dune, session, "cancel BK-ABC123")
    assert "already cancelled" in result["reply"]


# ---------------------------------------------------------------------------
# 6. Conversation memory
# ---------------------------------------------------------------------------

def test_memory_book_it(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    r = chat(brain, dune, session, "How much is a men's haircut?")
    assert "£22" in r["reply"]
    r = chat(brain, dune, session, "book it")
    assert "Men's Haircut" in r["reply"]
    assert "day" in r["reply"].lower()


def test_memory_book_it_with_date(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    chat(brain, dune, session, "How much is a ladies blow dry?")
    r = chat(brain, dune, session, "book it for tomorrow")
    assert "time" in r["reply"].lower()
    assert session["state"]["flow"] == "booking"
    assert session["state"]["item"] == "Ladies Blow Dry"


def test_memory_kal_ka_time(tmp_store, dune):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "dune1")
    chat(brain, dune, session, "men's haircut kitne ka hai")
    r = chat(brain, dune, session, "aur kal ka time?")
    assert "time" in r["reply"].lower()
    assert session["state"]["flow"] == "booking"
    assert session["state"]["item"] == "Men's Haircut"


def test_memory_order_it(tmp_store, bakery):
    brain = Brain(tmp_store)
    session = new_session(tmp_store, "bake1")
    r = chat(brain, bakery, session, "how much is a croissant?")
    assert "£2.50" in r["reply"]
    r = chat(brain, bakery, session, "order it")
    assert "1 × Croissant" in r["reply"]


# ---------------------------------------------------------------------------
# API: demos, booking confirm/decline, analytics
# ---------------------------------------------------------------------------

@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("RECEPTIONIST_DATA_DIR", str(tmp_path))
    import importlib

    import app.main as main

    importlib.reload(main)
    return TestClient(main.app)


def test_api_demos(client):
    demos = client.get("/api/demos").json()
    assert len(demos) == 4
    dune_demo = demos[0]
    assert dune_demo["name"] == "Dune Hair & Beauty"
    assert dune_demo["is_sample"] is False
    assert len(dune_demo["items"]) == 19
    samples = demos[1:]
    assert all(d["is_sample"] is True for d in samples)
    assert all("Sample" in d["name"] for d in samples)
    names = [d["name"] for d in samples]
    assert any("Bakery" in n for n in names)
    assert any("Academy" in n for n in names)
    assert any("Clinic" in n for n in names)
    bakery_demo = next(d for d in samples if "Bakery" in d["name"])
    assert any("Croissant" in i["name"] for i in bakery_demo["items"])


def test_api_booking_confirm_decline(client):
    demo = client.get("/api/demo").json()
    payload = {"business_id": demo["id"], "service": "Men's Haircut",
               "date": "2026-12-02", "time": "10:00",
               "customer_name": "Test", "customer_phone": "07123456789"}
    booking = client.post("/api/bookings", json=payload).json()
    assert booking["status"] == "needs_confirmation"
    r = client.post(f"/api/bookings/{booking['id']}/confirm")
    assert r.status_code == 200
    assert r.json()["status"] == "confirmed"
    # A second booking can be declined.
    booking2 = client.post("/api/bookings", json=payload).json()
    r = client.post(f"/api/bookings/{booking2['id']}/decline")
    assert r.status_code == 200
    assert r.json()["status"] == "declined"
    # Unknown booking -> 404.
    assert client.post("/api/bookings/nope/confirm").status_code == 404


def test_api_dashboard_analytics(client):
    demo = client.get("/api/demo").json()
    session = client.post("/api/sessions", json={"business_id": demo["id"]}).json()
    client.post(f"/api/sessions/{session['id']}/messages",
                json={"text": "men's haircut kitne ka hai"})
    client.post("/api/bookings", json={
        "business_id": demo["id"], "session_id": session["id"], "service": "Men's Haircut",
        "date": "2026-12-02", "time": "10:00",
        "customer_name": "Test", "customer_phone": "07123456789"})
    dash = client.get("/api/dashboard").json()
    analytics = dash["analytics"]
    assert analytics["counts"]["sessions"] == 1
    assert analytics["counts"]["bookings"] == 1
    assert analytics["counts"]["orders"] == 0
    assert analytics["counts"]["open_issues"] == 0
    assert analytics["converted_sessions"] == 1
    assert analytics["conversion_percent"] == 100.0
    assert len(analytics["recent_activity"]) == 1
    assert analytics["recent_activity"][0]["kind"] == "booking"
    assert analytics["per_business"][demo["id"]]["sessions"] == 1
