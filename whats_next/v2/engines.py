"""Engine vs Engine: independent prediction methods over a shared outcome space.

Each engine returns an EngineResult over the category's outcomes + "other".
Engines may ABSTAIN when they have no usable evidence; an abstaining engine
returns a uniform distribution, is excluded from the combination, and is
reported (not scored as a hit or miss) in the Accuracy Lab.

- historical  : History Loop, k-nearest documented cases by stage-SEQUENCE similarity
- sequential  : Markov chain over stage transitions, outcomes absorbing
- behavioral  : Phase 1 behavioral engine (original experimental method) per
                character, mapped onto outcomes, plus soft profile nudges
- statistical : base rates (seed cases + this app's resolved outcomes)
- combined    : weighted geometric pooling of the non-abstaining engines, then
                known-variable likelihood ratios, unknown-variable widening and
                the "other" reserve. Not assumed to be best: it is scored like
                every other engine.
"""

from __future__ import annotations

import math
from typing import Callable

from ..engines.behavior import predict_for_character
from ..engines.scenario import build_context
from ..schemas import Character, ScenarioIn
from . import history
from .categories import CATEGORIES, OTHER, outcome_keys
from .profiles import BehaviorProfile, profile_weights

MEASURED_MIN_N = 30


def _with_other(dist: dict[str, float], reserve: float) -> dict[str, float]:
    total = sum(dist.values()) or 1.0
    out = {k: round(v / total * (1 - reserve), 6) for k, v in dist.items()}
    out[OTHER] = round(reserve, 6)
    return out


def uniform(category: str, reserve: float) -> dict[str, float]:
    keys = outcome_keys(category, include_other=False)
    return _with_other({k: 1.0 for k in keys}, reserve)


def result(engine: str, category: str, dist: dict | None, reserve: float, *, abstained: bool = False,
           reason: str = "", kind: str = "experimental", basis: str = "", details: dict | None = None) -> dict:
    d = uniform(category, reserve) if (abstained or dist is None) else _with_other(dist, reserve)
    modeled = {k: v for k, v in d.items() if k != OTHER}
    return {
        "engine": engine,
        "distribution": d,
        "top": max(modeled, key=modeled.get),
        "abstained": abstained,
        "reason": reason,
        "probability_kind": kind,
        "basis": basis,
        "details": details or {},
    }


# ---------------------------------------------------------------------------
def historical_engine(category: str, stages: list[str], text: str, cfg: dict) -> dict:
    reserve = cfg["other_reserve_base"]
    if not stages:
        return result("historical", category, None, reserve, abstained=True,
                      reason="No event sequence given; the History Loop compares sequences, not keywords.")
    matches = history.match(category, stages, text)
    if not matches:
        return result("historical", category, None, reserve, abstained=True,
                      reason=f"No documented seed cases in category '{category}'.")
    used = [m for m in matches if m["similarity"] >= history.MIN_SIMILARITY][: history.TOP_K]
    if not used:
        return result("historical", category, None, reserve, abstained=True,
                      reason=f"No seed case is similar enough (best {matches[0]['similarity']:.2f} < {history.MIN_SIMILARITY}).",
                      details={"nearest": matches[:3]})
    keys = outcome_keys(category, include_other=False)
    alpha = cfg["historical_laplace"]
    score = {k: alpha for k in keys}
    for m in used:
        if m["outcome"] in score:
            score[m["outcome"]] += m["similarity"]
    top = max(score, key=score.get)
    contradicting = [m for m in used if m["outcome"] != top]
    return result(
        "historical", category, score, reserve,
        basis=f"{len(used)} similar documented case(s) from a SMALL seed sample; similarity-weighted vote. Experimental.",
        details={"matches": used, "contradicting_cases": contradicting,
                 "note": "Contradicting cases followed a similar sequence but ended differently." if contradicting else
                         "No contradicting case among the closest matches - treat agreement with caution; the sample is tiny."},
    )


def sequential_engine(category: str, stages: list[str], cfg: dict) -> dict:
    reserve = cfg["other_reserve_base"]
    keys = tuple(outcome_keys(category, include_other=False))
    model = history.sequence_model(category, keys)
    if model.n_cases == 0:
        return result("sequential", category, None, reserve, abstained=True, reason=f"No sequences recorded for '{category}'.")
    if not stages:
        return result("sequential", category, None, reserve, abstained=True, reason="No event sequence given.")
    if not model.known(stages[-1]):
        return result("sequential", category, None, reserve, abstained=True,
                      reason=f"The latest stage '{stages[-1]}' never appears in the recorded sequences.")
    dist = model.absorption(stages)
    nxt = model.next_distribution(stages)
    next_stages = sorted(((k, v) for k, v in nxt.items() if k not in keys), key=lambda kv: -kv[1])[:5]
    return result(
        "sequential", category, dist, reserve,
        basis=f"Markov transitions learned from {model.n_cases} seed sequences (order-2 with backoff, smoothed). Experimental.",
        details={"likely_next_stages": [{"stage": k, "probability": round(v, 4)} for k, v in next_stages]},
    )


def statistical_engine(category: str, cfg: dict, app_counts: dict[str, int] | None = None) -> dict:
    reserve = cfg["other_reserve_base"]
    keys = outcome_keys(category, include_other=False)
    seed = {k: 0 for k in keys}
    for c in history.cases(category):
        if c["outcome"] in seed:
            seed[c["outcome"]] += 1
    app = {k: (app_counts or {}).get(k, 0) for k in keys}
    n_seed, n_app = sum(seed.values()), sum(app.values())
    if n_seed + n_app == 0:
        return result("statistical", category, None, reserve, abstained=True,
                      reason=f"No base-rate data for '{category}' yet. Resolve sealed predictions to build it.")
    dist = {k: seed[k] + app[k] + 1.0 for k in keys}  # Laplace
    measured = n_app >= MEASURED_MIN_N
    basis = (f"Base rates: {n_seed} seed case(s) + {n_app} resolved prediction(s) in this app, Laplace-smoothed. "
             + ("Measured on this app's own resolved outcomes (n>=30)." if measured else
                f"EXPERIMENTAL: n is too small (needs {MEASURED_MIN_N}+ resolved app outcomes) and the seed set is not representative."))
    return result("statistical", category, dist, reserve, kind="measured" if measured else "experimental", basis=basis,
                  details={"seed_counts": seed, "app_counts": app, "n_seed": n_seed, "n_app": n_app})


def behavioral_engine(category: str, question: str, characters: list[Character], horizon, cfg: dict,
                      overrides: dict[int, BehaviorProfile] | None = None) -> dict:
    reserve = cfg["other_reserve_base"]
    if not characters:
        return result("behavioral", category, None, reserve, abstained=True,
                      reason="No characters attached; behavior cannot be modeled.")
    outcomes = CATEGORIES[category]["outcomes"]
    keys = list(outcomes)
    totals = {k: 0.0 for k in keys}
    per_char = []
    for ch in characters:
        if overrides and ch.id in overrides:
            ch = ch.model_copy(update={"behavior_profile": overrides[ch.id]})
        sc = ScenarioIn(description=question if len(question) >= 3 else "situation", character_ids=[ch.id], horizon=horizon)
        pred = predict_for_character(ch, build_context(sc, [ch]))
        action_p = {r.key: r.probability for r in pred.ranked}
        char_scores = {}
        for ok, o in outcomes.items():
            s = sum(action_p.get(a, 0.0) * w for a, w in o["action_affinity"].items())
            s += 0.1 * cfg["profile_weight"] * sum(o["profile_affinity"].get(p, 0.0) * m for p, m in profile_weights(ch.behavior_profile))
            char_scores[ok] = s
            totals[ok] += s / len(characters)
        per_char.append({
            "character_id": ch.id, "name": ch.name,
            "profile": ch.behavior_profile.model_dump(),
            "top_actions": [{"key": r.key, "probability": r.probability} for r in pred.ranked[:3]],
            "outcome_scores": {k: round(v, 4) for k, v in char_scores.items()},
            "completeness": ch.completeness,
        })
    t = cfg["behavioral_temperature"]
    m = max(totals.values())
    dist = {k: math.exp((v - m) / t) for k, v in totals.items()}
    thin = all(c["completeness"] < 0.2 and c["profile"]["primary"] == "unknown" for c in per_char)
    return result(
        "behavioral", category, dist, reserve,
        basis="Phase 1 rule-based behavioral engine per character, mapped to outcomes with hand-set affinities; profiles nudge softly. Experimental."
              + (" Profiles are very sparse, so this is close to a guess." if thin else ""),
        details={"characters": per_char, "sparse_profiles": thin},
    )


# ---------------------------------------------------------------------------
def combine(engine_results: dict[str, dict], cfg: dict, category: str, lr: dict[str, float] | None = None,
            widen: float = 0.0, reserve: float | None = None) -> dict[str, float]:
    """Pure function: same inputs -> same distribution. Used again by the learning loop."""
    keys = outcome_keys(category, include_other=False)
    weights = cfg["engine_weights"]
    active = [(e, r) for e, r in engine_results.items() if not r["abstained"] and weights.get(e, 0) > 0]
    if active:
        wsum = sum(weights[e] for e, _ in active)
        logp = {k: 0.0 for k in keys}
        for e, r in active:
            d = r["distribution"]
            mod = sum(d[k] for k in keys) or 1.0
            for k in keys:
                logp[k] += weights[e] / wsum * math.log(max(d[k] / mod, 1e-9))
        mx = max(logp.values())
        p = {k: math.exp(v - mx) for k, v in logp.items()}
    else:
        p = {k: 1.0 for k in keys}
    for k, f in (lr or {}).items():
        if k in p:
            p[k] *= f
    s = sum(p.values())
    p = {k: v / s for k, v in p.items()}
    if widen > 0:
        u = 1 / len(keys)
        p = {k: (1 - widen) * v + widen * u for k, v in p.items()}
    r = cfg["other_reserve_base"] if reserve is None else reserve
    out = {k: round(v * (1 - r), 6) for k, v in p.items()}
    out[OTHER] = round(r, 6)
    return out


def brier(dist: dict[str, float], actual: str) -> float:
    return round(sum((p - (1.0 if k == actual else 0.0)) ** 2 for k, p in dist.items()), 6)


EngineFn = Callable[..., dict]
