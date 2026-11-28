"""Legal consent screens, served verbatim from the repo-root markdown files.

The files are the single source of truth. Each has a version; the SHA-256 of
the exact text is stored with every acceptance so a later text change is
detectable. Bump the version here whenever a file changes.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from ..db import Database, now_iso

ROOT = Path(__file__).resolve().parents[2]

DOCUMENTS = [
    {"id": "disclaimer", "file": "DISCLAIMER.md", "version": "1.0", "order": 1},
    {"id": "acceptable_use", "file": "ACCEPTABLE_USE.md", "version": "1.0", "order": 2},
]
CHECKBOX_MARK = "☐"


def load_document(doc: dict) -> dict:
    text = (ROOT / doc["file"]).read_text(encoding="utf-8")
    lines = text.rstrip("\n").split("\n")
    idx = max(i for i, line in enumerate(lines) if line.strip().startswith(CHECKBOX_MARK))
    checkbox = lines[idx].strip()[len(CHECKBOX_MARK):].strip()
    body = "\n".join(lines[:idx]).rstrip("\n")
    title = next(line.strip() for line in lines if line.strip())
    return {
        "id": doc["id"], "version": doc["version"], "order": doc["order"], "file": doc["file"],
        "title": title, "full_text": text, "body": body, "checkbox_label": checkbox,
        "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def documents() -> list[dict]:
    return [load_document(d) for d in sorted(DOCUMENTS, key=lambda d: d["order"])]


class ConsentStore:
    def __init__(self, db: Database):
        self.db = db

    def accept(self, client_id: str, document: str, version: str) -> dict:
        docs = {d["id"]: d for d in documents()}
        if document not in docs:
            raise KeyError(document)
        d = docs[document]
        if version != d["version"]:
            raise ValueError(f"Current version of {document} is {d['version']}")
        ts = now_iso()
        with self.db.connect() as conn:
            conn.execute("INSERT INTO consents (client_id, document, version, sha256, accepted_at) VALUES (?,?,?,?,?)",
                         (client_id, document, version, d["sha256"], ts))
        return {"client_id": client_id, "document": document, "version": version, "sha256": d["sha256"], "accepted_at": ts}

    def status(self, client_id: str) -> dict:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM consents WHERE client_id = ? ORDER BY id", (client_id,)).fetchall()
        current = {d["id"]: d for d in documents()}
        accepted = {}
        for r in rows:
            d = current.get(r["document"])
            if d and r["version"] == d["version"] and r["sha256"] == d["sha256"]:
                accepted[r["document"]] = {"version": r["version"], "accepted_at": r["accepted_at"]}
        pending = [k for k in current if k not in accepted]
        return {"client_id": client_id, "accepted": accepted, "pending": pending, "all_accepted": not pending}
