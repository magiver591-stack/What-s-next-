"""SQLite storage. JSON columns keep the schema flexible during Phase 1.

See docs/SCHEMA.md. Swap for PostgreSQL in production (planned, Phase 2+).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS characters (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    data        TEXT NOT NULL,          -- JSON: full CharacterIn profile
    outcome_history TEXT NOT NULL DEFAULT '[]', -- JSON: confirmed outcomes the user chose to apply
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS scenarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    data        TEXT NOT NULL,          -- JSON: ScenarioIn
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    scenario_id     INTEGER NOT NULL REFERENCES scenarios(id) ON DELETE CASCADE,
    character_id    INTEGER,           -- nullable: character may be deleted later
    character_name  TEXT NOT NULL,
    horizon         TEXT NOT NULL,
    engine_version  TEXT NOT NULL,
    input_snapshot  TEXT NOT NULL,     -- JSON: profile + scenario exactly as used
    output          TEXT NOT NULL,     -- JSON: ranked predictions, chaos, missing info
    created_at      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outcomes (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    prediction_id       INTEGER NOT NULL UNIQUE REFERENCES predictions(id) ON DELETE CASCADE,
    actual_key          TEXT NOT NULL,
    actual_description  TEXT,
    explanation         TEXT,
    overlooked          TEXT NOT NULL DEFAULT '[]',
    top1_hit            INTEGER NOT NULL,
    prob_of_actual      REAL NOT NULL,
    brier               REAL NOT NULL,
    baseline_brier      REAL NOT NULL,
    applied_to_profile  INTEGER NOT NULL DEFAULT 0,
    recorded_at         TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_predictions_scenario ON predictions(scenario_id);

-- ===================== V2 =====================
-- Versioned experimental weight configurations (append-only by convention).
CREATE TABLE IF NOT EXISTS weight_configs (
    version     TEXT PRIMARY KEY,
    config      TEXT NOT NULL,          -- JSON
    source      TEXT NOT NULL,          -- default | manual | tuned
    parent      TEXT,
    status      TEXT NOT NULL,          -- active-eligible: default | manual | accepted ; or rejected
    metrics     TEXT NOT NULL DEFAULT '{}', -- JSON: train/holdout Brier, split ids
    created_at  TEXT NOT NULL
);

-- Sealed predictions: tamper-evident, append-only (triggers forbid UPDATE/DELETE).
CREATE TABLE IF NOT EXISTS sealed_predictions (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    kind            TEXT NOT NULL,      -- forecast | self
    category        TEXT NOT NULL,
    title           TEXT NOT NULL,
    blind           INTEGER NOT NULL DEFAULT 0,
    payload         TEXT NOT NULL,      -- canonical JSON (sorted keys, compact)
    nonce           TEXT NOT NULL,      -- 32 random bytes, hex
    sealed_at       TEXT NOT NULL,      -- ISO 8601 UTC
    expires_at      TEXT NOT NULL,      -- verification due
    prev_hash       TEXT NOT NULL,      -- hash chain
    hash            TEXT NOT NULL UNIQUE,
    weights_version TEXT NOT NULL,
    engine_version  TEXT NOT NULL
);
CREATE TRIGGER IF NOT EXISTS sealed_predictions_no_update BEFORE UPDATE ON sealed_predictions
BEGIN SELECT RAISE(ABORT, 'sealed predictions are append-only'); END;
CREATE TRIGGER IF NOT EXISTS sealed_predictions_no_delete BEFORE DELETE ON sealed_predictions
BEGIN SELECT RAISE(ABORT, 'sealed predictions are append-only'); END;

CREATE TABLE IF NOT EXISTS sealed_outcomes (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    sealed_id    INTEGER NOT NULL UNIQUE REFERENCES sealed_predictions(id),
    actual_key   TEXT NOT NULL,
    notes        TEXT,
    overlooked   TEXT NOT NULL DEFAULT '[]',
    recorded_at  TEXT NOT NULL,
    hash         TEXT NOT NULL          -- sha256 over outcome + the sealed hash
);
CREATE TRIGGER IF NOT EXISTS sealed_outcomes_no_update BEFORE UPDATE ON sealed_outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;
CREATE TRIGGER IF NOT EXISTS sealed_outcomes_no_delete BEFORE DELETE ON sealed_outcomes
BEGIN SELECT RAISE(ABORT, 'outcomes are append-only'); END;

-- Consent to legal screens (disclaimer, acceptable use).
CREATE TABLE IF NOT EXISTS consents (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id    TEXT NOT NULL,
    document     TEXT NOT NULL,
    version      TEXT NOT NULL,
    sha256       TEXT NOT NULL,
    accepted_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_consents_client ON consents(client_id);
CREATE INDEX IF NOT EXISTS idx_predictions_character ON predictions(character_id);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str):
        self.path = path
        with self.connect() as conn:
            conn.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def dumps(obj: Any) -> str:
    return json.dumps(obj, ensure_ascii=False)


def loads(raw: str | None) -> Any:
    return json.loads(raw) if raw else None
