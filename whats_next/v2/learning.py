"""Continuous learning: analyze resolved predictions, tune weights without leakage.

analyze(): what the sealed prediction got right/wrong, per engine; which unknown
variables were left unanswered (overlooked); which behavioral assumptions
pointed away from what happened; which historical comparisons were relevant.

tune(): re-weights the engines ONLY from resolved sealed forecasts.
- Chronological split: the oldest TRAIN_SHARE are training data, the newest
  are a held-out test set never seen during the search (no leakage: the model
  is never tuned on outcomes that happened after the ones it is tested on).
- Grid search on train minimizing mean Brier of the recombined distribution
  (engines' sealed distributions are stored, so recombination is exact).
- The candidate is ACCEPTED only if it beats the active version on the
  held-out set. Every attempt (accepted or rejected) is stored as a new
  version with its metrics and split ids. Nothing is overwritten.
"""

from __future__ import annotations

import copy
import itertools

from .categories import OTHER
from .engines import brier, combine
from .sealed import SealedStore
from .weights import ENGINES, WeightRepository

TRAIN_SHARE = 0.7
MIN_RESOLVED = 10
GRID = [0.0, 0.5, 1.0, 1.5, 2.0]


def analyze(store: SealedStore, sealed_id: int) -> dict:
    rec = store.raw(sealed_id)
    if rec is None:
        raise KeyError(sealed_id)
    if not rec["outcome"]:
        raise ValueError("Record the actual outcome first.")
    actual = rec["outcome"]["actual_key"]
    p = rec["payload"]
    per_engine = {}
    right, wrong = [], []
    for e, res in p.get("engines", {}).items():
        dist = res["distribution"]
        modeled = {k: v for k, v in dist.items() if k != OTHER}
        top = max(modeled, key=modeled.get)
        n = len(dist)
        per_engine[e] = {"top": top, "hit": top == actual, "p_actual": dist.get(actual, 0.0), "brier": brier(dist, actual),
                         "abstained": bool(res.get("abstained")), "beat_uniform": dist.get(actual, 0.0) > 1 / n}
        if res.get("abstained"):
            continue
        (right if top == actual else wrong).append(e)
    out = {
        "id": sealed_id, "kind": rec["kind"], "actual": actual, "per_engine": per_engine,
        "predicted_correctly": right, "predicted_incorrectly": wrong,
        "user_overlooked": rec["outcome"]["overlooked"],
    }
    if rec["kind"] == "forecast":
        unk = p.get("unknown_variables", {}).get("missing", [])
        out["unanswered_variables_at_seal_time"] = [{"key": u["key"], "question": u["question"], "impact": u["impact"]} for u in unk]
        beh = p.get("engines", {}).get("behavioral", {})
        assumptions = []
        if not beh.get("abstained"):
            n = len(beh["distribution"])
            for c in beh.get("details", {}).get("characters", []):
                if beh["distribution"].get(actual, 0) < 1 / n:
                    assumptions.append({"character": c["name"], "profile": c["profile"],
                                        "finding": "The behavioral model (profile + traits) pointed away from what happened; review this profile."})
        out["behavioral_assumptions_inaccurate"] = assumptions
        hist = p.get("engines", {}).get("historical", {}).get("details", {}).get("matches", [])
        out["relevant_historical_comparisons"] = [{"title": m["title"], "similarity": m["similarity"], "sources": m["sources"]} for m in hist if m["outcome"] == actual]
        out["misleading_historical_comparisons"] = [{"title": m["title"], "similarity": m["similarity"], "outcome": m["outcome"]} for m in hist if m["outcome"] != actual]
    return out


def _dataset(store: SealedStore) -> list[dict]:
    rows = [r for r in store.all_raw() if r["kind"] == "forecast" and r["outcome"]]
    rows.sort(key=lambda r: (r["sealed_at"], r["id"]))
    return rows


def _mean_brier(rows: list[dict], cfg: dict) -> float:
    total = 0.0
    for r in rows:
        p = r["payload"]
        ci = p.get("combine_inputs", {})
        engines = {e: res for e, res in p["engines"].items() if e in ENGINES}
        dist = combine(engines, cfg, r["category"], ci.get("lr"), ci.get("widen", 0.0), ci.get("reserve"))
        total += brier(dist, r["outcome"]["actual_key"])
    return total / len(rows)


def tune(store: SealedStore, weights: WeightRepository) -> dict:
    rows = _dataset(store)
    if len(rows) < MIN_RESOLVED:
        return {"status": "insufficient_data", "resolved_forecasts": len(rows), "required": MIN_RESOLVED,
                "message": f"Need at least {MIN_RESOLVED} resolved sealed forecasts before tuning. Nothing changed."}
    cut = max(1, int(len(rows) * TRAIN_SHARE))
    train, holdout = rows[:cut], rows[cut:]
    if not holdout:
        train, holdout = rows[:-1], rows[-1:]
    active = weights.active()
    base_cfg = active["config"]
    best_cfg, best_train = None, float("inf")
    for combo in itertools.product(GRID, repeat=len(ENGINES)):
        if sum(combo) == 0:
            continue
        cfg = copy.deepcopy(base_cfg)
        cfg["engine_weights"] = dict(zip(ENGINES, combo))
        b = _mean_brier(train, cfg)
        if b < best_train - 1e-12:
            best_cfg, best_train = cfg, b
    assert best_cfg is not None
    holdout_active = _mean_brier(holdout, base_cfg)
    holdout_new = _mean_brier(holdout, best_cfg)
    train_active = _mean_brier(train, base_cfg)
    accepted = holdout_new < holdout_active - 1e-9
    metrics = {
        "split": "chronological", "train_share": TRAIN_SHARE,
        "train_ids": [r["id"] for r in train], "holdout_ids": [r["id"] for r in holdout],
        "train_brier_active": round(train_active, 6), "train_brier_candidate": round(best_train, 6),
        "holdout_brier_active": round(holdout_active, 6), "holdout_brier_candidate": round(holdout_new, 6),
        "compared_against": active["version"],
    }
    row = weights.add({"engine_weights": best_cfg["engine_weights"]} | {k: v for k, v in best_cfg.items() if k != "engine_weights"},
                      source="tuned", status="accepted" if accepted else "rejected", parent=active["version"], metrics=metrics)
    return {
        "status": "accepted" if accepted else "rejected",
        "version": row["version"],
        "active_version": weights.active()["version"],
        "metrics": metrics,
        "message": ("Candidate beat the active weights on held-out outcomes and is now active." if accepted else
                    "Candidate did not beat the active weights on held-out outcomes; it was recorded as rejected and nothing changed."),
    }
