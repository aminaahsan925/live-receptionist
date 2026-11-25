"""Storage: JSON files by default; MongoDB Atlas when MONGODB_URI is set.

No credentials are ever committed — the URI comes only from the environment.
If a URI is set but pymongo is missing or the server is unreachable, the
store logs a warning and falls back to JSON so the app still works.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

logger = logging.getLogger("live-receptionist.store")

COLLECTIONS = ("businesses", "sessions", "messages", "bookings", "orders", "issues")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def new_reference(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6].upper()}"


class JsonStore:
    """Simple JSON-file store, one file per collection."""

    def __init__(self, data_dir: str) -> None:
        self.dir = Path(data_dir)
        self.dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, collection: str) -> Path:
        return self.dir / f"{collection}.json"

    def _load(self, collection: str) -> list[dict]:
        path = self._path(collection)
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def _save(self, collection: str, rows: list[dict]) -> None:
        path = self._path(collection)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    def insert(self, collection: str, record: dict) -> dict:
        with self._lock:
            rows = self._load(collection)
            rows.append(record)
            self._save(collection, rows)
        return record

    def update(self, collection: str, record_id: str, updates: dict) -> dict | None:
        with self._lock:
            rows = self._load(collection)
            for row in rows:
                if row.get("id") == record_id:
                    row.update(updates)
                    self._save(collection, rows)
                    return row
        return None

    def get(self, collection: str, record_id: str) -> dict | None:
        for row in self._load(collection):
            if row.get("id") == record_id:
                return row
        return None

    def all(self, collection: str) -> list[dict]:
        return self._load(collection)

    def find(self, collection: str, **filters) -> list[dict]:
        rows = self._load(collection)
        # Direct equality (not str()): boolean filters such as
        # is_demo=True must match stored booleans, not the string "True".
        return [r for r in rows if all(r.get(k) == v for k, v in filters.items())]


class MongoStore:
    """MongoDB store (Atlas). Only used when MONGODB_URI is set and pymongo
    is installed and reachable. Same interface as JsonStore."""

    def __init__(self, uri: str) -> None:
        from pymongo import MongoClient

        self.client = MongoClient(uri, serverSelectionTimeoutMS=5000)
        self.client.admin.command("ping")
        self.db = self.client["live_receptionist"]

    def insert(self, collection: str, record: dict) -> dict:
        self.db[collection].insert_one(dict(record))
        return record

    def update(self, collection: str, record_id: str, updates: dict) -> dict | None:
        result = self.db[collection].find_one_and_update(
            {"id": record_id}, {"$set": updates}, return_document=True
        )
        return dict(result) if result else None

    def get(self, collection: str, record_id: str) -> dict | None:
        row = self.db[collection].find_one({"id": record_id}, {"_id": 0})
        return dict(row) if row else None

    def all(self, collection: str) -> list[dict]:
        return [dict(r) for r in self.db[collection].find({}, {"_id": 0})]

    def find(self, collection: str, **filters: str) -> list[dict]:
        return [dict(r) for r in self.db[collection].find(dict(filters), {"_id": 0})]


def build_store(data_dir: str) -> JsonStore | MongoStore:
    uri = os.environ.get("MONGODB_URI", "").strip()
    if uri:
        try:
            store = MongoStore(uri)
            logger.info("Using MongoDB storage")
            return store
        except Exception as exc:  # noqa: BLE001 — fall back loudly, never crash
            logger.warning("MongoDB unavailable (%s); falling back to JSON storage", exc)
    return JsonStore(data_dir)
