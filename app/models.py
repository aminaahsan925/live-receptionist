"""Pydantic models for the Live Receptionist.

Everything the receptionist says comes from these records. Nothing is
invented: if a field is empty, the receptionist says so honestly.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

BusinessType = Literal["salon", "clinic", "bakery", "academy", "restaurant", "shop", "general"]

# Behaviour per business type: what the receptionist mainly does.
TYPE_BEHAVIOUR: dict[str, str] = {
    "salon": "booking",      # services + appointment booking
    "clinic": "booking",     # services + appointment booking
    "bakery": "order",       # menu items + order taking
    "restaurant": "order",   # menu items + order taking
    "shop": "order",         # products + order taking
    "academy": "enquiry",    # courses + admissions/fees enquiries
    "general": "enquiry",    # items + general enquiries (orders too if asked)
}

TYPE_LABELS: dict[str, str] = {
    "salon": "Salon / Hair & Beauty",
    "clinic": "Clinic / Health",
    "bakery": "Bakery / Café",
    "academy": "Academy / School",
    "restaurant": "Restaurant / Takeaway",
    "shop": "Shop / Store",
    "general": "General / Other business",
}

# What the business's items are called, per type (used in replies).
ITEM_WORD: dict[str, str] = {
    "salon": "service",
    "clinic": "service",
    "bakery": "menu item",
    "restaurant": "menu item",
    "shop": "product",
    "academy": "course",
    "general": "item",
}


class Item(BaseModel):
    """One thing the business sells: a service, a menu item, a course, a product."""

    name: str
    price: str  # kept as text on purpose: "£22", "from £45", "Rs 500"
    duration: str = ""  # e.g. "30 mins" — only meaningful for services/courses


class BusinessCreate(BaseModel):
    name: str
    type: BusinessType = "general"
    items: list[Item] = Field(default_factory=list)
    opening_hours: str = ""  # free text, e.g. "Tue–Sat 9am–6pm. Closed Mondays."
    open_time: str = ""  # "09:00" 24h — used to validate booking times (optional)
    close_time: str = ""  # "18:00" 24h — used to validate booking times (optional)
    closed_days: list[str] = Field(default_factory=list)  # e.g. ["Monday"]
    location: str = ""
    owner_email: str = ""
    owner_phone: str = ""
    policies: str = ""  # optional: refund/exchange/cancellation notes, used for issues
    is_demo: bool = False
    # True for the clearly-labelled SAMPLE demo businesses (fictional
    # names/prices). Dune is a real business, so is_demo=True but
    # is_sample=False. Sample prices must never be shown as real.
    is_sample: bool = False


class Business(BusinessCreate):
    id: str
    created_at: str


class SessionCreate(BaseModel):
    business_id: str


class Session(BaseModel):
    id: str
    business_id: str
    created_at: str
    # Conversation state for multi-step booking / order / issue flows.
    state: dict = Field(default_factory=dict)
    visitor_name: str = ""


class ChatMessage(BaseModel):
    role: Literal["visitor", "receptionist"]
    text: str
    created_at: str


class ChatRequest(BaseModel):
    text: str


class ChatResponse(BaseModel):
    reply: str
    language: str
    action: str = ""  # "", "booking_created", "order_created", "issue_created"
    reference: str = ""


class BookingCreate(BaseModel):
    business_id: str
    session_id: str = ""
    service: str
    date: str  # YYYY-MM-DD
    time: str  # HH:MM 24h
    customer_name: str
    customer_phone: str


class Booking(BookingCreate):
    id: str
    reference: str
    # needs_confirmation -> confirmed / declined (owner, from the dashboard)
    # cancelled (visitor, in chat). Confirmed bookings can still be declined.
    status: str = "confirmed"
    created_at: str


class OrderItem(BaseModel):
    name: str
    quantity: int = 1
    price: str = ""


class OrderCreate(BaseModel):
    business_id: str
    session_id: str = ""
    items: list[OrderItem]
    customer_name: str
    customer_phone: str


class Order(OrderCreate):
    id: str
    reference: str
    status: str = "received"
    created_at: str


class IssueCreate(BaseModel):
    business_id: str
    session_id: str = ""
    problem_type: str = ""  # wrong_order, late_delivery, refund, fee_question, other
    summary: str
    customer_name: str = ""
    customer_contact: str = ""
    reference: str = ""  # order/booking reference, if the visitor gave one


class Issue(IssueCreate):
    id: str
    status: str = "open"  # open = needs callback
    created_at: str
