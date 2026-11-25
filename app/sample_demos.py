"""Sample demo businesses (FICTIONAL — clearly labelled "Sample" everywhere).

These exist so a visitor can try the receptionist on different business
types: a bakery that takes orders, an academy that answers course/fee
questions, and a clinic that books appointments. Every name and price
here is invented sample data for the demo only. They must NEVER be
presented as real businesses or real prices. The only real business in
the app is Dune Hair & Beauty (see dune_data.py).
"""

from __future__ import annotations

from .models import BusinessCreate, Item

SAMPLE_BAKERY = BusinessCreate(
    name="Sunrise Bakery — Sample",
    type="bakery",
    items=[
        Item(name="Sample Butter Croissant", price="£2.50"),
        Item(name="Sample Sourdough Loaf", price="£4.50"),
        Item(name="Sample Chocolate Cake (whole)", price="£28"),
        Item(name="Sample Cinnamon Roll", price="£3"),
    ],
    opening_hours="Mon–Sat 8am–6pm. Closed Sundays.",
    open_time="08:00",
    close_time="18:00",
    closed_days=["Sunday"],
    location="1 Sample Street, Sampletown (fictional demo address)",
    policies="Wrong orders are replaced free within 24 hours. Refunds within 7 days.",
    is_demo=True,
    is_sample=True,
)

SAMPLE_ACADEMY = BusinessCreate(
    name="Bright Future Academy — Sample",
    type="academy",
    items=[
        Item(name="Sample Python Basics Course", price="£99", duration="4 weeks"),
        Item(name="Sample Spoken English Course", price="£79", duration="6 weeks"),
        Item(name="Sample GCSE Maths Tuition", price="£40", duration="per month"),
        Item(name="Sample Web Design Course", price="£120", duration="8 weeks"),
    ],
    opening_hours="Mon–Sat 10am–8pm. Closed Sundays.",
    open_time="10:00",
    close_time="20:00",
    closed_days=["Sunday"],
    location="2 Sample Road, Sampletown (fictional demo address)",
    policies="Full refund within 7 days of enrolment. Free trial lesson for new students.",
    is_demo=True,
    is_sample=True,
)

SAMPLE_CLINIC = BusinessCreate(
    name="CareFirst Clinic — Sample",
    type="clinic",
    items=[
        Item(name="Sample GP Consultation", price="£40", duration="30 mins"),
        Item(name="Sample Follow-up Appointment", price="£25", duration="20 mins"),
        Item(name="Sample Health Check", price="£60", duration="45 mins"),
    ],
    opening_hours="Mon–Fri 9am–5pm. Closed weekends.",
    open_time="09:00",
    close_time="17:00",
    closed_days=["Saturday", "Sunday"],
    location="3 Sample Avenue, Sampletown (fictional demo address)",
    policies="Please arrive 10 minutes early. Cancellations are free up to 24 hours before.",
    is_demo=True,
    is_sample=True,
)

SAMPLE_DEMOS: list[BusinessCreate] = [SAMPLE_BAKERY, SAMPLE_ACADEMY, SAMPLE_CLINIC]
