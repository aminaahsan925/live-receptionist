"""Live Receptionist — a universal, multilingual AI receptionist for any small business.

A salon/clinic/bakery/academy/restaurant/shop owner enters their own business
details and instantly gets a receptionist visitors can chat with. The
receptionist answers ONLY from the business's own data — it never invents
services, prices or hours.
"""

from __future__ import annotations

import os

VERSION = "1.0.0"

DATA_DIR = os.environ.get("RECEPTIONIST_DATA_DIR", os.path.join(os.path.dirname(__file__), "..", "data"))
