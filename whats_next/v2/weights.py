"""Versioned, configurable EXPERIMENTAL weights.

Weights are never edited in place: every change (manual or tuned) is a new
version row. The active version is the newest row whose status is default,
manual or accepted. Rejected tuning attempts are kept for transparency.
"""

from __future__ import annotations

import copy

from ..db import Database, dumps, loads, now_iso

ENGINES = ["historical", "sequential", "behavioral", "statistical"]
ALL_ENGINES = ENGINES + ["combined"]

DEFAULT_VERSION = "v2.0.0-default"
DEFAULT_CONFIG: dict = {
    "engine_weights": {"historical": 1.0, "sequential": 1.0, "behavioral": 0.8, "statistical": 0.5},
    "other_reserve_base": 0.05,          # probability kept for "not modeled"
    "unknown_widening_per_impact": 0.08, # mix toward uniform per unit of unanswered impact
    "unknown_widening_cap": 0.4,
    "plausibility_floor": 0.05,          # min probability for "unexpected but plausible"
    "behavioral_temperature": 0.25,
    "historical_laplace": 0.5,
    "profile_weight": 1.0,               # behavioral engine profile nudge multiplier
}
ACTIVE_STATUSES = ("default", "manual", "accepted")


def validate(config: dict) -> dict:
    out = copy.deepcopy(DEFAULT_CONFIG)
    for k, v in config.items():
        if k not in out:
            raise ValueError(f"unknown weight key: {k}")
        if k == "engine_weights":
            for e, w in v.items():
                if e not in ENGINES:
                    raise ValueError(f"unknown engine: {e}")
                if not (0 <= float(w) <= 5):
                    raise ValueError("engine weights must be within 0..5")
                out[k][e] = float(w)
        else:
            if not (0 <= float(v) <= 5):
                raise ValueError(f"{k} out of range")
            out[k] = float(v)
    if sum(out["engine_weights"].values()) <= 0:
        raise ValueError("at least one engine weight must be > 0")
    return out


class WeightRepository:
    def __init__(self, db: Database):
        self.db = db
        with db.connect() as conn:
            if not conn.execute("SELECT 1 FROM weight_configs WHERE version = ?", (DEFAULT_VERSION,)).fetchone():
                conn.execute(
                    "INSERT INTO weight_configs (version, config, source, parent, status, metrics, created_at) VALUES (?,?,?,?,?,?,?)",
                    (DEFAULT_VERSION, dumps(DEFAULT_CONFIG), "default", None, "default", dumps({"note": "hand-set experimental priors"}), now_iso()),
                )

    def _row(self, r) -> dict:
        return {"version": r["version"], "config": loads(r["config"]), "source": r["source"], "parent": r["parent"],
                "status": r["status"], "metrics": loads(r["metrics"]), "created_at": r["created_at"],
                "probability_kind": "experimental"}

    def history(self) -> list[dict]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT rowid, * FROM weight_configs ORDER BY rowid").fetchall()
        return [self._row(r) for r in rows]

    def active(self) -> dict:
        with self.db.connect() as conn:
            r = conn.execute(
                f"SELECT * FROM weight_configs WHERE status IN ({','.join('?' * len(ACTIVE_STATUSES))}) ORDER BY rowid DESC LIMIT 1",
                ACTIVE_STATUSES,
            ).fetchone()
        return self._row(r)

    def get(self, version: str) -> dict | None:
        with self.db.connect() as conn:
            r = conn.execute("SELECT * FROM weight_configs WHERE version = ?", (version,)).fetchone()
        return self._row(r) if r else None

    def next_version(self, source: str) -> str:
        n = len(self.history())
        return f"v2.0.{n}-{source}"

    def add(self, config: dict, source: str, status: str, parent: str | None, metrics: dict | None = None) -> dict:
        cfg = validate(config)
        version = self.next_version(source)
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO weight_configs (version, config, source, parent, status, metrics, created_at) VALUES (?,?,?,?,?,?,?)",
                (version, dumps(cfg), source, parent, status, dumps(metrics or {}), now_iso()),
            )
        return self.get(version)  # type: ignore[return-value]
