"""Sealed predictions: lock a prediction before the event, prove it later.

Seal = SHA-256 over canonical JSON of
    {kind, category, title, blind, payload, nonce, sealed_at, expires_at, prev_hash, weights_version, engine_version}
- canonical JSON: sorted keys, compact separators, UTF-8
- nonce: 32 random bytes (secrets.token_hex) so identical predictions get different hashes
  and the payload cannot be brute-forced from the hash alone (blind mode)
- prev_hash: hash of the previous sealed record -> hash chain; removing or reordering rows breaks it
- SQLite triggers make sealed_predictions and sealed_outcomes append-only: no UPDATE, no DELETE.
  There is no edit or delete endpoint. Wrong predictions stay in the record.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from ..db import Database, dumps, loads, now_iso

GENESIS = "0" * 64

HORIZON_DAYS = {
    "next_minute": 1, "next_10_minutes": 1, "next_hour": 1, "next_24_hours": 2,
    "next_week": 8, "next_month": 31, "long_term": 365,
}


def canonical(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def seal_hash(record: dict) -> str:
    fields = {k: record[k] for k in ("kind", "category", "title", "blind", "payload", "nonce", "sealed_at",
                                      "expires_at", "prev_hash", "weights_version", "engine_version")}
    return hashlib.sha256(canonical(fields).encode("utf-8")).hexdigest()


def outcome_hash(sealed_hash: str, actual_key: str, notes: str | None, overlooked: list[str], recorded_at: str) -> str:
    return hashlib.sha256(canonical({"sealed_hash": sealed_hash, "actual_key": actual_key, "notes": notes,
                                     "overlooked": overlooked, "recorded_at": recorded_at}).encode("utf-8")).hexdigest()


def parse_time(s: str) -> datetime:
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class SealedStore:
    def __init__(self, db: Database):
        self.db = db

    # ---- write -------------------------------------------------------------
    def seal(self, kind: str, category: str, title: str, payload: dict, weights_version: str, engine_version: str,
             horizon: str | None = None, expires_at: str | None = None, blind: bool = False) -> dict:
        sealed_at = now_iso()
        if expires_at:
            exp = parse_time(expires_at)
            if exp <= parse_time(sealed_at):
                raise ValueError("expires_at must be in the future")
        else:
            exp = parse_time(sealed_at) + timedelta(days=HORIZON_DAYS.get(horizon or "next_month", 31))
        payload_c = json.loads(canonical(payload))  # normalize floats/keys exactly as hashed
        with self.db.connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            last = conn.execute("SELECT hash FROM sealed_predictions ORDER BY id DESC LIMIT 1").fetchone()
            rec = {
                "kind": kind, "category": category, "title": title, "blind": bool(blind), "payload": payload_c,
                "nonce": secrets.token_hex(32), "sealed_at": sealed_at, "expires_at": exp.isoformat(timespec="seconds"),
                "prev_hash": last["hash"] if last else GENESIS, "weights_version": weights_version, "engine_version": engine_version,
            }
            rec["hash"] = seal_hash(rec)
            cur = conn.execute(
                """INSERT INTO sealed_predictions (kind, category, title, blind, payload, nonce, sealed_at, expires_at,
                   prev_hash, hash, weights_version, engine_version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                (kind, category, title, int(blind), canonical(payload_c), rec["nonce"], rec["sealed_at"], rec["expires_at"],
                 rec["prev_hash"], rec["hash"], weights_version, engine_version),
            )
            new_id = cur.lastrowid
        return self.get(new_id)  # blind records stay hidden even in the creation response  # type: ignore[return-value]

    def record_outcome(self, sealed_id: int, actual_key: str, valid_keys: list[str], notes: str | None, overlooked: list[str]) -> dict:
        rec = self.raw(sealed_id)
        if rec is None:
            raise KeyError(sealed_id)
        if actual_key not in valid_keys:
            raise ValueError(f"actual_key must be one of: {', '.join(valid_keys)}")
        recorded_at = now_iso()
        h = outcome_hash(rec["hash"], actual_key, notes, overlooked, recorded_at)
        with self.db.connect() as conn:
            if conn.execute("SELECT 1 FROM sealed_outcomes WHERE sealed_id = ?", (sealed_id,)).fetchone():
                raise FileExistsError(sealed_id)
            conn.execute(
                "INSERT INTO sealed_outcomes (sealed_id, actual_key, notes, overlooked, recorded_at, hash) VALUES (?,?,?,?,?,?)",
                (sealed_id, actual_key, notes, dumps(overlooked), recorded_at, h),
            )
        return self.get(sealed_id, reveal=True)  # type: ignore[return-value]

    # ---- read --------------------------------------------------------------
    def raw(self, sealed_id: int) -> dict | None:
        with self.db.connect() as conn:
            r = conn.execute("SELECT * FROM sealed_predictions WHERE id = ?", (sealed_id,)).fetchone()
            o = conn.execute("SELECT * FROM sealed_outcomes WHERE sealed_id = ?", (sealed_id,)).fetchone()
        return self._raw_row(r, o) if r else None

    def _raw_row(self, r, o) -> dict:
        rec = dict(r)
        rec["blind"] = bool(rec["blind"])
        rec["payload_text"] = rec["payload"]
        rec["payload"] = loads(rec["payload"])
        rec["outcome"] = None
        if o:
            rec["outcome"] = {"actual_key": o["actual_key"], "notes": o["notes"], "overlooked": loads(o["overlooked"]),
                              "recorded_at": o["recorded_at"], "hash": o["hash"]}
        return rec

    def all_raw(self) -> list[dict]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM sealed_predictions ORDER BY id").fetchall()
            outs = {o["sealed_id"]: o for o in conn.execute("SELECT * FROM sealed_outcomes").fetchall()}
        return [self._raw_row(r, outs.get(r["id"])) for r in rows]

    @staticmethod
    def status(rec: dict, now: datetime | None = None) -> str:
        if rec["outcome"]:
            return "resolved"
        now = now or datetime.now(timezone.utc)
        return "awaiting_verification" if parse_time(rec["expires_at"]) <= now else "open"

    def public(self, rec: dict, reveal: bool = False) -> dict:
        hidden = rec["blind"] and rec["outcome"] is None and not reveal
        payload = rec["payload"]
        if hidden:
            payload = {"public": payload.get("public", {}), "hidden": True,
                       "note": "Blind mode: the prediction stays sealed until you record your decision."}
        return {
            "id": rec["id"], "kind": rec["kind"], "category": rec["category"], "title": rec["title"], "blind": rec["blind"],
            "hidden": hidden, "sealed_at": rec["sealed_at"], "expires_at": rec["expires_at"], "hash": rec["hash"],
            "prev_hash": rec["prev_hash"], "nonce": None if hidden else rec["nonce"],
            "weights_version": rec["weights_version"], "engine_version": rec["engine_version"],
            "status": self.status(rec), "payload": payload, "outcome": rec["outcome"],
        }

    def get(self, sealed_id: int, reveal: bool = False) -> dict | None:
        rec = self.raw(sealed_id)
        return self.public(rec, reveal) if rec else None

    def list(self) -> list[dict]:
        return [self.public(r) for r in reversed(self.all_raw())]

    def due(self) -> list[dict]:
        return [self.public(r) for r in self.all_raw() if self.status(r) == "awaiting_verification"]

    # ---- verification ------------------------------------------------------
    def verify(self, sealed_id: int) -> dict:
        rec = self.raw(sealed_id)
        if rec is None:
            raise KeyError(sealed_id)
        all_rows = self.all_raw()
        idx = next(i for i, r in enumerate(all_rows) if r["id"] == sealed_id)
        expected_prev = all_rows[idx - 1]["hash"] if idx > 0 else GENESIS
        stored_text_ok = rec["payload_text"] == canonical(rec["payload"])
        recomputed = seal_hash(rec)
        hash_ok = recomputed == rec["hash"]
        chain_ok = rec["prev_hash"] == expected_prev
        outcome_ok = None
        if rec["outcome"]:
            o = rec["outcome"]
            outcome_ok = outcome_hash(rec["hash"], o["actual_key"], o["notes"], o["overlooked"], o["recorded_at"]) == o["hash"]
        valid = hash_ok and chain_ok and stored_text_ok and outcome_ok is not False
        return {
            "id": sealed_id, "valid": valid, "hash_matches": hash_ok, "chain_intact": chain_ok,
            "canonical_payload": stored_text_ok, "outcome_hash_matches": outcome_ok,
            "stored_hash": rec["hash"], "recomputed_hash": recomputed if not (rec["blind"] and not rec["outcome"]) else ("match" if hash_ok else "mismatch"),
            "sealed_at": rec["sealed_at"], "algorithm": "sha256(canonical_json(record incl. 256-bit nonce, timestamp, prev_hash))",
            "verdict": "Untampered since sealing." if valid else "TAMPERING DETECTED: the stored record no longer matches its seal.",
        }

    def verify_chain(self) -> dict:
        prev = GENESIS
        bad = []
        rows = self.all_raw()
        for r in rows:
            if r["prev_hash"] != prev or seal_hash(r) != r["hash"]:
                bad.append(r["id"])
            prev = r["hash"]
        return {"records": len(rows), "valid": not bad, "invalid_ids": bad}
