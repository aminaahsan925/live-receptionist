"""Dune Hair & Beauty — verified real service data.

Source: Dune's own published price list, verified 2026-11-24 from their
Treatwell listing and copied from the earlier Dune demo
(~/workspace/ts-spaces/dune-ai-receptionist-demo/index.html).
These are the ONLY real-business prices in this app. Nothing here was
invented. Opening hours were NOT published/confirmed, so they are left
blank on purpose — the receptionist says so honestly instead of guessing.
Dune is closed on Mondays (verified).
"""

from __future__ import annotations

from .models import Item

DUNE_NAME = "Dune Hair & Beauty"
DUNE_TYPE = "salon"
DUNE_LOCATION = "15 London Road, Edinburgh EH7 5AT"
DUNE_PHONE = "0131 661 6238"
DUNE_EMAIL = "dunehairdressing@hotmail.co.uk"
DUNE_CLOSED_DAYS = ["Monday"]

# 19 real services, exactly as published.
DUNE_SERVICES: list[Item] = [
    Item(name="Men's Haircut", price="£22", duration="30 mins"),
    Item(name="Ladies Wet Haircut", price="£32", duration="30 mins"),
    Item(name="Ladies Dry Haircut", price="£32", duration="30 mins"),
    Item(name="Ladies Wash, Haircut & Blow Dry", price="from £45", duration="40–50 mins"),
    Item(name="Ladies Haircut & Blow Dry", price="from £49", duration="45 mins – 1 hr 30"),
    Item(name="Ladies Restyle Haircut", price="£57", duration="45 mins"),
    Item(name="Ladies Blow Dry", price="from £35", duration="25–45 mins"),
    Item(name="Ladies Keratin Blow Dry Treatment", price="from £119", duration="2 hrs"),
    Item(name="Ladies Root Boost Up (perm) & Blow Dry", price="from £150", duration="2 hrs 20 – 2 hrs 55"),
    Item(name="Ladies Half Head Woven Highlights with Blow Dry", price="£87", duration="1 hr 30"),
    Item(name="Ladies Half Head Woven Highlights with Haircut & Blow Dry", price="£97", duration="1 hr 30"),
    Item(name="Ladies Full Head Woven Highlights with Blow Dry", price="£98", duration="2 hrs"),
    Item(name="Ladies Full Head Woven Highlights with Haircut & Blow Dry", price="£110", duration="2 hrs"),
    Item(name="Ladies Conditioning Treatment", price="from £11.90", duration="10 mins"),
    Item(name="Add-on Toner with Colour Service", price="£27", duration="15 mins"),
    Item(name="Ladies Toner with Blow Dry", price="from £36.40", duration="45 mins"),
    Item(name="Ladies Toner with Haircut & Blow Dry", price="from £46.90", duration="45 mins"),
    Item(name="Add-on Olaplex Treatment", price="£27", duration="15 mins"),
    Item(name="Ladies Olaplex Treatment", price="£32", duration="30 mins"),
]
