"""Sample templates per business type.

These are CLEARLY labelled sample data for the owner to replace with their
own real items and prices. No sample price is attributed to any real
business. The owner edits every value in the form before creating their
receptionist.
"""

from __future__ import annotations

from .models import Item

# Prices use £ because the first target clients are UK salons/clinics.
# The owner changes currency and values to match their own business.
SAMPLE_TEMPLATES: dict[str, list[Item]] = {
    "salon": [
        Item(name="Sample Haircut", price="£20", duration="30 mins"),
        Item(name="Sample Cut & Blow Dry", price="£35", duration="1 hour"),
        Item(name="Sample Colour", price="£50", duration="2 hours"),
    ],
    "clinic": [
        Item(name="Sample Consultation", price="£40", duration="30 mins"),
        Item(name="Sample Follow-up Appointment", price="£25", duration="20 mins"),
        Item(name="Sample Treatment Session", price="£60", duration="45 mins"),
    ],
    "bakery": [
        Item(name="Sample Croissant", price="£2.50"),
        Item(name="Sample Sourdough Loaf", price="£4.50"),
        Item(name="Sample Chocolate Cake (whole)", price="£28"),
    ],
    "academy": [
        Item(name="Sample Python Basics Course", price="£99", duration="4 weeks"),
        Item(name="Sample Spoken English Course", price="£79", duration="6 weeks"),
        Item(name="Sample Matric Science Tuition", price="£50", duration="per month"),
    ],
    "restaurant": [
        Item(name="Sample Margherita Pizza", price="£9"),
        Item(name="Sample Chicken Burger", price="£7.50"),
        Item(name="Sample Family Meal Deal", price="£24"),
    ],
    "shop": [
        Item(name="Sample Cotton T-Shirt", price="£12"),
        Item(name="Sample Ceramic Mug", price="£8"),
        Item(name="Sample Tote Bag", price="£10"),
    ],
    "general": [
        Item(name="Sample Service A", price="£30", duration="1 hour"),
        Item(name="Sample Service B", price="£45", duration="1 hour"),
    ],
}

TEMPLATE_HOURS: dict[str, str] = {
    "salon": "Tue–Sat 9am–6pm. Closed Sundays and Mondays.",
    "clinic": "Mon–Fri 9am–5pm. Closed weekends.",
    "bakery": "Mon–Sat 8am–6pm. Closed Sundays.",
    "academy": "Mon–Sat 10am–8pm. Closed Sundays.",
    "restaurant": "Every day 11am–11pm.",
    "shop": "Mon–Sat 10am–8pm. Closed Sundays.",
    "general": "Mon–Sat 9am–6pm.",
}
