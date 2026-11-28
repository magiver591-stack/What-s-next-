"""Accuracy Lab: save predictions, record what actually happened, score them.

Metrics
- top1_hit: did the highest-ranked action happen?
- Brier score (multi-class): sum over options of (p_i - o_i)^2. 0 is perfect,
  2 is worst. Options = every ranked action + "unforeseen".
- baseline_brier: Brier of a uniform guess over the same options (1 - 1/N).
- skill = 1 - mean(brier) / mean(baseline). Above 0 means better than chance.

The engine learns only from confirmed outcomes the user explicitly applies
(apply_to_profile), never from mere agreement.
"""

from __future__ import annotations

from ..config import ENGINE_VERSION
from ..db import Database, dumps, loads, now_iso
from ..schemas import CharacterPrediction, OutcomeIn, OutcomeMemory, ScenarioIn
from .behavior import UNFORESEEN_KEY


def distribution(output: dict) -> dict[str, float]:
    dist = {r["key"]: r["probability"] for r in output["ranked"]}
    dist[UNFORESEEN_KEY] = output["unforeseen_probability"]
    return dist


def brier(dist: dict[str, float], actual: str) -> float:
    return round(sum((p - (1.0 if k == actual else 0.0)) ** 2 for k, p in dist.items()), 4)


def uniform_brier(n: int) -> float:
    return round(1 - 1 / n, 4) if n else 0.0


class AccuracyLab:
    def __init__(self, db: Database):
        self.db = db

    def save(self, scenario: ScenarioIn, predictions: list[CharacterPrediction], snapshots: dict[int, dict]) -> tuple[int, dict[int, int]]:
        ts = now_iso()
        ids: dict[int, int] = {}
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO scenarios (data, created_at) VALUES (?, ?)",
                (dumps(scenario.model_dump(mode="json")), ts),
            )
            scenario_id = cur.lastrowid
            for p in predictions:
                cur = conn.execute(
                    """INSERT INTO predictions (scenario_id, character_id, character_name, horizon,
                       engine_version, input_snapshot, output, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        scenario_id,
                        p.character_id,
                        p.character_name,
                        p.horizon.value,
                        ENGINE_VERSION,
                        dumps({"scenario": scenario.model_dump(mode="json"), "character": snapshots[p.character_id]}),
                        dumps(p.model_dump(mode="json", exclude={"prediction_id"})),
                        ts,
                    ),
                )
                ids[p.character_id] = cur.lastrowid
        return scenario_id, ids

    def _row(self, row, outcome_row=None) -> dict:
        out = {
            "id": row["id"],
            "scenario_id": row["scenario_id"],
            "character_id": row["character_id"],
            "character_name": row["character_name"],
            "horizon": row["horizon"],
            "engine_version": row["engine_version"],
            "created_at": row["created_at"],
            "input_snapshot": loads(row["input_snapshot"]),
            "output": loads(row["output"]),
            "outcome": None,
        }
        if outcome_row:
            out["outcome"] = {
                "actual_key": outcome_row["actual_key"],
                "actual_description": outcome_row["actual_description"],
                "explanation": outcome_row["explanation"],
                "overlooked": loads(outcome_row["overlooked"]),
                "top1_hit": bool(outcome_row["top1_hit"]),
                "prob_of_actual": outcome_row["prob_of_actual"],
                "brier": outcome_row["brier"],
                "baseline_brier": outcome_row["baseline_brier"],
                "applied_to_profile": bool(outcome_row["applied_to_profile"]),
                "recorded_at": outcome_row["recorded_at"],
            }
        return out

    def get(self, prediction_id: int) -> dict | None:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM predictions WHERE id = ?", (prediction_id,)).fetchone()
            if not row:
                return None
            orow = conn.execute("SELECT * FROM outcomes WHERE prediction_id = ?", (prediction_id,)).fetchone()
        return self._row(row, orow)

    def list(self) -> list[dict]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM predictions ORDER BY id DESC").fetchall()
            outcomes = {r["prediction_id"]: r for r in conn.execute("SELECT * FROM outcomes").fetchall()}
        return [self._row(r, outcomes.get(r["id"])) for r in rows]

    def record_outcome(self, prediction_id: int, outcome: OutcomeIn) -> dict:
        """Raises KeyError (unknown prediction), ValueError (bad key), or FileExistsError (already recorded)."""
        pred = self.get(prediction_id)
        if pred is None:
            raise KeyError(prediction_id)
        if pred["outcome"] is not None:
            raise FileExistsError(prediction_id)
        dist = distribution(pred["output"])
        if outcome.actual_key not in dist:
            raise ValueError(f"actual_key must be one of: {', '.join(dist)}")
        ranked = pred["output"]["ranked"]
        top_key = ranked[0]["key"] if ranked else UNFORESEEN_KEY
        b = brier(dist, outcome.actual_key)
        base = uniform_brier(len(dist))
        with self.db.connect() as conn:
            conn.execute(
                """INSERT INTO outcomes (prediction_id, actual_key, actual_description, explanation, overlooked,
                   top1_hit, prob_of_actual, brier, baseline_brier, applied_to_profile, recorded_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    prediction_id,
                    outcome.actual_key,
                    outcome.actual_description,
                    outcome.explanation,
                    dumps(outcome.overlooked),
                    int(outcome.actual_key == top_key),
                    dist[outcome.actual_key],
                    b,
                    base,
                    int(outcome.apply_to_profile),
                    now_iso(),
                ),
            )
        return self.get(prediction_id)  # type: ignore[return-value]

    def memory_for(self, prediction_id: int, actual_key: str) -> OutcomeMemory | None:
        pred = self.get(prediction_id)
        if not pred or pred["character_id"] is None:
            return None
        return OutcomeMemory(prediction_id=prediction_id, action_key=actual_key, horizon=pred["horizon"], recorded_at=now_iso())

    def stats(self) -> dict:
        with self.db.connect() as conn:
            rows = conn.execute(
                """SELECT p.engine_version AS v, o.top1_hit, o.brier, o.baseline_brier, o.prob_of_actual
                   FROM outcomes o JOIN predictions p ON p.id = o.prediction_id"""
            ).fetchall()
            total = conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]

        def summarize(items) -> dict:
            n = len(items)
            if not n:
                return {"resolved": 0, "top1_accuracy": None, "mean_brier": None, "mean_baseline_brier": None, "skill_vs_uniform": None}
            mb = sum(r["brier"] for r in items) / n
            mbase = sum(r["baseline_brier"] for r in items) / n
            return {
                "resolved": n,
                "top1_accuracy": round(sum(r["top1_hit"] for r in items) / n, 4),
                "mean_brier": round(mb, 4),
                "mean_baseline_brier": round(mbase, 4),
                "skill_vs_uniform": round(1 - mb / mbase, 4) if mbase else None,
            }

        by_version: dict[str, list] = {}
        for r in rows:
            by_version.setdefault(r["v"], []).append(r)
        overall = summarize(rows)
        overall["saved_predictions"] = total
        overall["by_engine_version"] = {v: summarize(items) for v, items in by_version.items()}
        overall["note"] = (
            "Too few resolved predictions to draw conclusions (aim for 30+)."
            if overall["resolved"] < 30
            else "Skill above 0 means the engine beats a uniform guess."
        )
        return overall
