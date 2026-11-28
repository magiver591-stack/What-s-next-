"""Character Engine: create, read, update, delete character profiles.

Unknown traits stay None. Completeness reports how much of the profile is
actually known, so the user can see where predictions rest on thin data.
"""

from __future__ import annotations

from ..db import Database, dumps, loads, now_iso
from ..schemas import RESOURCE_NAMES, TRAIT_NAMES, Character, CharacterIn, OutcomeMemory

_LIST_FIELDS = ("habits", "goals", "fears", "values", "triggers", "known_patterns", "skills")


def completeness(profile: CharacterIn) -> float:
    """Share of modeled fields that are known (0..1). Never inferred."""
    known = sum(getattr(profile.traits, t) is not None for t in TRAIT_NAMES)
    known += sum(getattr(profile.resources, r) is not None for r in RESOURCE_NAMES)
    known += sum(bool(getattr(profile, f)) for f in _LIST_FIELDS)
    total = len(TRAIT_NAMES) + len(RESOURCE_NAMES) + len(_LIST_FIELDS)
    return round(known / total, 3)


def unknown_fields(profile: CharacterIn) -> list[str]:
    out = [f"trait:{t}" for t in TRAIT_NAMES if getattr(profile.traits, t) is None]
    out += [f"resource:{r}" for r in RESOURCE_NAMES if getattr(profile.resources, r) is None]
    out += [f for f in _LIST_FIELDS if not getattr(profile, f)]
    return out


def _row_to_character(row) -> Character:
    data = loads(row["data"])
    history = [OutcomeMemory(**h) for h in loads(row["outcome_history"]) or []]
    profile = CharacterIn(**data)
    return Character(
        **profile.model_dump(),
        id=row["id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        outcome_history=history,
        completeness=completeness(profile),
    )


class CharacterRepository:
    def __init__(self, db: Database):
        self.db = db

    def create(self, profile: CharacterIn) -> Character:
        ts = now_iso()
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO characters (name, data, outcome_history, created_at, updated_at) VALUES (?, ?, '[]', ?, ?)",
                (profile.name, dumps(profile.model_dump(mode="json")), ts, ts),
            )
            new_id = cur.lastrowid
        return self.get(new_id)  # type: ignore[return-value]

    def get(self, character_id: int) -> Character | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM characters WHERE id = ?", (character_id,)).fetchone()
        return _row_to_character(row) if row else None

    def list(self) -> list[Character]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM characters ORDER BY id").fetchall()
        return [_row_to_character(r) for r in rows]

    def update(self, character_id: int, profile: CharacterIn) -> Character | None:
        with self.db.connect() as conn:
            cur = conn.execute(
                "UPDATE characters SET name = ?, data = ?, updated_at = ? WHERE id = ?",
                (profile.name, dumps(profile.model_dump(mode="json")), now_iso(), character_id),
            )
            if cur.rowcount == 0:
                return None
        return self.get(character_id)

    def delete(self, character_id: int) -> bool:
        with self.db.connect() as conn:
            cur = conn.execute("DELETE FROM characters WHERE id = ?", (character_id,))
            return cur.rowcount > 0

    def append_outcome(self, character_id: int, memory: OutcomeMemory) -> None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT outcome_history FROM characters WHERE id = ?", (character_id,)).fetchone()
            if not row:
                return
            history = loads(row["outcome_history"]) or []
            history.append(memory.model_dump())
            conn.execute(
                "UPDATE characters SET outcome_history = ?, updated_at = ? WHERE id = ?",
                (dumps(history), now_iso(), character_id),
            )

    def count(self) -> int:
        with self.db.connect() as conn:
            return conn.execute("SELECT COUNT(*) FROM characters").fetchone()[0]
