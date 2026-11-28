"""V2 forecast orchestration.

run_forecast() runs every engine, combines them, and builds:
- three outcomes: most probable / alternative / unexpected-but-plausible, each explained
- Engine vs Engine view
- Unknown Variable Detector (what is known vs assumed, confidence reduction, questions)
- "What would change this?" (up to 3 minimal changes, each recalculated)

Every probability carries probability_kind: "measured" or "experimental".
"""

from __future__ import annotations

from typing import Callable, Optional

from ..schemas import Character
from . import V2_ENGINE_VERSION
from .categories import CATEGORIES, OTHER, outcome_keys, variable
from .engines import behavioral_engine, combine, historical_engine, sequential_engine, statistical_engine
from .profiles import PROFILE_KEYS, BehaviorProfile
from .schemas import ForecastIn

DISCLAIMER = (
    "Predictions are possibilities, not guaranteed outcomes. Probabilities marked 'experimental' come from "
    "hand-set rules and a small seed sample; they are not validated frequencies. Predictions about people are "
    "inferences, not facts about their intentions."
)

CalibrationLookup = Callable[[float], Optional[dict]]


def label(category: str, key: str) -> str:
    if key == OTHER:
        return "Something not modeled"
    return CATEGORIES[category]["outcomes"][key]["label"]


def known_lr(category: str, known: dict[str, str]) -> tuple[dict[str, float], list[dict], list[str]]:
    lr: dict[str, float] = {}
    applied, ignored = [], []
    for vk, ans in known.items():
        v = variable(category, vk)
        if not v or ans not in v["answers"]:
            ignored.append(vk)
            continue
        for ok, f in v["answers"][ans].items():
            lr[ok] = lr.get(ok, 1.0) * f
        applied.append({"key": vk, "answer": ans, "effect": v["answers"][ans]})
    return lr, applied, ignored


def unknown_detector(req: ForecastIn, characters: list[Character], cfg: dict) -> dict:
    cat = CATEGORIES[req.category]
    items = []
    impact_sum = 0.0
    for v in cat["variables"]:
        known = req.known_variables.get(v["key"])
        is_known = known in v["answers"]
        if not is_known:
            impact_sum += v["impact"]
        items.append({
            "key": v["key"], "type": "situation", "question": v["question"], "why": v["why"],
            "impact": v["impact"], "answers": list(v["answers"]),
            "status": "known" if is_known else "unknown", "answer": known if is_known else None,
            "basis": "user-stated" if is_known else "not assumed",
        })
    for ch in characters:
        prof = req.profile_overrides.get(ch.id, ch.behavior_profile)
        if not prof.known:
            impact_sum += 0.4
            items.append({
                "key": f"profile:{ch.id}", "type": "behavioral_profile", "impact": 0.4,
                "question": f"Which behavioral profile best fits {ch.name}?",
                "why": "Without it the behavioral engine relies only on traits and habits; profiles are a soft, unvalidated heuristic.",
                "answers": [p for p in PROFILE_KEYS if p != "unknown"], "status": "unknown", "answer": None, "basis": "not assumed",
            })
        if ch.completeness < 0.3:
            impact_sum += 0.3
            items.append({
                "key": f"character:{ch.id}", "type": "character_profile", "impact": 0.3,
                "question": f"What are {ch.name}'s habits, goals, fears and current resources?",
                "why": f"Only {ch.completeness:.0%} of {ch.name}'s profile is known.",
                "answers": [], "status": "unknown", "answer": None, "basis": "not assumed",
            })
    if len(req.stages) < 2:
        impact_sum += 0.6
        items.append({
            "key": "event_sequence", "type": "sequence", "impact": 0.6,
            "question": "What has happened so far, in order? Add at least two stages.",
            "why": "The History Loop and timeline engines compare sequences of events; without them they abstain.",
            "answers": cat["stages"], "status": "unknown", "answer": None, "basis": "not assumed",
        })
    widen = min(cfg["unknown_widening_cap"], impact_sum * cfg["unknown_widening_per_impact"])
    unknown = [i for i in items if i["status"] == "unknown"]
    unknown.sort(key=lambda i: -i["impact"])
    return {
        "items": items,
        "missing": unknown,
        "confidence_reduction": round(widen, 4),
        "known_facts": [i for i in items if i["status"] == "known"],
        "assumptions": [
            "Stage tags are the user's own description of events, not verified facts.",
            "Behavioral profiles are user-selected inferences about people, never facts.",
            "Unknown variables are left unknown: they widen uncertainty instead of being filled in.",
        ],
    }


def run_engines(req: ForecastIn, characters: list[Character], cfg: dict, app_counts: dict[str, int] | None = None) -> dict[str, dict]:
    return {
        "historical": historical_engine(req.category, req.stages, req.question, cfg),
        "sequential": sequential_engine(req.category, req.stages, cfg),
        "behavioral": behavioral_engine(req.category, req.question, characters, req.horizon, cfg, req.profile_overrides),
        "statistical": statistical_engine(req.category, cfg, app_counts),
    }


def _modeled(dist: dict[str, float]) -> dict[str, float]:
    return {k: v for k, v in dist.items() if k != OTHER}


def _explain(category: str, key: str, engines: dict[str, dict], applied: list[dict], combined: dict[str, float]) -> str:
    parts = []
    for e, r in engines.items():
        if r["abstained"]:
            continue
        p = r["distribution"][key]
        bit = f"{e} {p:.0%}"
        if e == "historical":
            cases = [m["title"] for m in r["details"].get("matches", []) if m["outcome"] == key][:2]
            if cases:
                bit += f" (similar sequence: {', '.join(cases)})"
        parts.append(bit)
    eff = [f"{a['key']}={a['answer']} x{a['effect'][key]:.2f}" for a in applied if key in a["effect"]]
    s = "Engines: " + ("; ".join(parts) if parts else "all engines abstained, so this is near uniform")
    if eff:
        s += ". Known facts: " + ", ".join(eff)
    return s + f". Combined: {combined[key]:.0%} (experimental)."


def _three(category: str, combined: dict[str, float], engines: dict[str, dict], applied: list[dict], floor: float) -> dict:
    ranked = sorted(_modeled(combined).items(), key=lambda kv: -kv[1])
    def item(role: str, k: str, p: float, why: str) -> dict:
        return {"role": role, "key": k, "label": label(category, k), "probability": round(p, 4),
                "probability_kind": "experimental", "explanation": why + " " + _explain(category, k, engines, applied, combined)}
    out = {
        "most_probable": item("most_probable", ranked[0][0], ranked[0][1], "Highest combined likelihood."),
        "alternative": item("alternative", ranked[1][0], ranked[1][1], "Second most likely; the main competing path."),
    }
    rest = ranked[2:]
    if rest:
        k, p = rest[0]
        support = max(((e, r["distribution"][k]) for e, r in engines.items() if not r["abstained"]), key=lambda x: x[1], default=None)
        why = "Less likely, but not negligible."
        if support:
            why += f" Strongest support from the {support[0]} engine ({support[1]:.0%})."
        contra = [m["title"] for m in engines["historical"]["details"].get("contradicting_cases", []) if m["outcome"] == k]
        if contra:
            why += f" Documented counter-example(s): {', '.join(contra)}."
        it = item("unexpected_but_plausible", k, p, why)
        it["plausible"] = p >= floor
        out["unexpected_but_plausible"] = it
    else:
        out["unexpected_but_plausible"] = item("unexpected_but_plausible", OTHER, combined[OTHER], "Something outside the modeled outcomes.")
        out["unexpected_but_plausible"]["plausible"] = combined[OTHER] >= floor
    return out


def _confidence(combined: dict[str, float], engines: dict[str, dict], widen: float) -> dict:
    mod = _modeled(combined)
    top = max(mod, key=mod.get)
    active = [r for r in engines.values() if not r["abstained"]]
    agree = sum(r["top"] == top for r in active)
    p = mod[top]
    if len(active) <= 1 or p < 0.45 or widen >= 0.25:
        lvl = "low"
    elif p >= 0.6 and agree >= max(2, len(active) - 1) and widen < 0.15:
        lvl = "higher"
    else:
        lvl = "moderate"
    return {"level": lvl, "engines_active": len(active), "engines_agreeing_on_top": agree, "top_probability": round(p, 4),
            "confidence_reduction_from_unknowns": round(widen, 4)}


def assemble(req: ForecastIn, characters: list[Character], cfg_row: dict, engines: dict[str, dict],
             calibration: CalibrationLookup | None = None, with_changes: bool = True,
             recompute: Callable[[ForecastIn], dict] | None = None) -> dict:
    cfg = cfg_row["config"]
    lr, applied, ignored = known_lr(req.category, req.known_variables)
    unknowns = unknown_detector(req, characters, cfg)
    widen = unknowns["confidence_reduction"]
    combined = combine(engines, cfg, req.category, lr, widen)
    combined_result = {
        "engine": "combined", "distribution": combined, "top": max(_modeled(combined), key=_modeled(combined).get),
        "abstained": False, "reason": "", "probability_kind": "experimental",
        "basis": f"Weighted geometric pooling of active engines (weights {cfg_row['version']}), known-fact likelihood ratios, "
                 f"widened {widen:.0%} toward uniform for unknowns. Experimental.",
        "details": {"weights": cfg["engine_weights"], "known_variable_lr": lr, "widen": widen, "reserve": cfg["other_reserve_base"]},
    }
    all_engines = dict(engines)
    all_engines["combined"] = combined_result
    three = _three(req.category, combined, engines, applied, cfg["plausibility_floor"])
    out = {
        "engine_version": V2_ENGINE_VERSION,
        "weights_version": cfg_row["version"],
        "question": req.question,
        "category": req.category,
        "stages": req.stages,
        "horizon": req.horizon.value,
        "outcomes": [{"key": k, "label": label(req.category, k)} for k in outcome_keys(req.category)],
        "prediction": three,
        "distribution": combined,
        "probability_kind": "experimental",
        "engines": all_engines,
        "known_variables_applied": applied,
        "ignored_variables": ignored,
        "unknown_variables": unknowns,
        "confidence": _confidence(combined, engines, widen),
        "calibration_note": None,
        "combine_inputs": {"lr": lr, "widen": widen, "reserve": cfg["other_reserve_base"]},
        "characters": [{"id": c.id, "name": c.name, "profile": req.profile_overrides.get(c.id, c.behavior_profile).model_dump()} for c in characters],
        "disclaimer": DISCLAIMER,
    }
    if calibration:
        note = calibration(three["most_probable"]["probability"])
        if note:
            out["calibration_note"] = note
    if with_changes and recompute:
        out["what_would_change"] = what_would_change(req, out, recompute)
    return out


def what_would_change(req: ForecastIn, base: dict, recompute: Callable[[ForecastIn], dict]) -> list[dict]:
    base_dist = _modeled(base["distribution"])
    base_top = max(base_dist, key=base_dist.get)
    cands: list[dict] = []

    def consider(kind: str, desc: str, new_req: ForecastIn, change: dict) -> None:
        res = recompute(new_req)
        d = _modeled(res["distribution"])
        top = max(d, key=d.get)
        shift = 0.5 * sum(abs(d[k] - base_dist.get(k, 0)) for k in d)
        cands.append({
            "change_type": kind, "description": desc, "change": change,
            "impact": round(shift + (0.5 if top != base_top else 0.0), 4),
            "flips_most_probable": top != base_top,
            "recalculated": {"most_probable": top, "label": label(req.category, top), "probability": round(d[top], 4),
                             "distribution": res["distribution"], "probability_kind": "experimental"},
        })

    for v in CATEGORIES[req.category]["variables"]:
        cur = req.known_variables.get(v["key"])
        for ans in v["answers"]:
            if ans == cur:
                continue
            kv = dict(req.known_variables)
            kv[v["key"]] = ans
            nr = req.model_copy(update={"known_variables": kv})
            if cur is None and v["change_kind"] == "user_action":
                consider("user_action", f"If you act so that: {v['question']} -> {ans.replace('_', ' ')}", nr, {"variable": v["key"], "answer": ans})
            elif cur is None:
                consider("new_evidence", f"If you learn: {v['question']} -> {ans.replace('_', ' ')}", nr, {"variable": v["key"], "answer": ans})
            else:
                kind = "user_action" if v["change_kind"] == "user_action" else "real_world"
                consider(kind, f"If this changes: {v['question']} -> {ans.replace('_', ' ')}", nr, {"variable": v["key"], "answer": ans})
    seq = base["engines"]["sequential"]
    for s in seq["details"].get("likely_next_stages", [])[:3]:
        nr = req.model_copy(update={"stages": req.stages + [s["stage"]]})
        consider("real_world", f"If the next development is: {s['stage'].replace('_', ' ')}", nr, {"add_stage": s["stage"]})
    for c in base["characters"]:
        if c["profile"]["primary"] == "unknown":
            for p in ("driver", "stabilizer"):
                ov = dict(req.profile_overrides)
                ov[c["id"]] = BehaviorProfile(primary=p)
                consider("new_evidence", f"If {c['name']} turns out to be a {p}", req.model_copy(update={"profile_overrides": ov}),
                         {"character_id": c["id"], "profile": p})

    cands.sort(key=lambda c: -c["impact"])
    chosen: list[dict] = []
    for kind in ("real_world", "new_evidence", "user_action"):  # cover each kind first when it matters
        best = next((c for c in cands if c["change_type"] == kind and c["impact"] > 0.02), None)
        if best:
            chosen.append(best)
    for c in cands:
        if len(chosen) >= 3:
            break
        if c not in chosen and c["impact"] > 0.02:
            chosen.append(c)
    chosen.sort(key=lambda c: -c["impact"])
    return chosen[:3]
