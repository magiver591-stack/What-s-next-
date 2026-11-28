"""Predict Yourself: forecast your own decision from your habits and patterns.

Signals (all experimental, explained per option):
- habits / previous decisions / goals / fears that share words with an option
- option "kind" vs the self-profile (soft) and current emotional state
- personal track record: which kinds of option you actually chose in your
  previously resolved self-predictions (Laplace-smoothed frequencies)

Blind mode seals the prediction and hides it until the decision is recorded,
so seeing the prediction cannot steer the choice.
"""

from __future__ import annotations

import math
from collections import Counter

from ..engines.text import matching_items, tokens
from ..schemas import Character
from . import V2_ENGINE_VERSION, history
from .categories import OTHER
from .profiles import OPTION_KIND_AFFINITY, affinity
from .schemas import SelfPredictIn

TEMPERATURE = 0.6
RESERVE = 0.05

EMOTION_EFFECTS = {
    # (state, high?) -> {kind: effect}
    ("stress", True): {"routine": 0.3, "indulgent": 0.3, "solitary": 0.2, "new": -0.2, "disciplined": -0.2},
    ("energy", False): {"routine": 0.2, "indulgent": 0.3, "bold": -0.3, "new": -0.2, "disciplined": -0.3},
    ("energy", True): {"bold": 0.2, "new": 0.2, "disciplined": 0.2},
    ("mood", False): {"solitary": 0.3, "indulgent": 0.2, "social": -0.2},
    ("mood", True): {"social": 0.2, "new": 0.1},
}


def option_keys(n: int) -> list[str]:
    return [f"option_{i + 1}" for i in range(n)]


def predict_self(req: SelfPredictIn, character: Character | None, past_kinds: Counter) -> dict:
    keys = option_keys(len(req.options))
    scores, explanations = {}, {}
    total_past = sum(past_kinds.values())
    kinds_present = {o.kind for o in req.options if o.kind}
    for key, opt in zip(keys, req.options):
        factors = []

        def add(name: str, v: float, detail: str) -> None:
            if abs(v) >= 0.005:
                factors.append({"factor": name, "contribution": round(v, 3), "detail": detail})

        words = tokens(opt.label)
        if character:
            for field, w in (("habits", 0.6), ("previous_decisions", 0.4), ("goals", 0.3), ("known_patterns", 0.4)):
                hits = matching_items(getattr(character, field), words)
                if hits:
                    add(field, w, f"{field.replace('_', ' ')}: " + "; ".join(hits))
            fears = matching_items(character.fears, words)
            if fears:
                add("fears", -0.3, "touches a fear: " + "; ".join(fears))
            if opt.kind:
                a = affinity(character.behavior_profile, OPTION_KIND_AFFINITY, opt.kind)
                if a:
                    add("profile", a * 0.6, f"self-profile {character.behavior_profile.primary} vs a {opt.kind} option (soft)")
        if req.motivation and words & tokens(req.motivation):
            add("motivation", 0.3, "matches your stated motivation")
        es = req.emotional_state
        if opt.kind:
            for state in ("stress", "energy", "mood"):
                v = getattr(es, state)
                if v is None:
                    continue
                high = v >= 0.6
                low = v <= 0.4
                if not (high or low):
                    continue
                eff = EMOTION_EFFECTS.get((state, high), {}).get(opt.kind, 0.0)
                add(f"emotion:{state}", eff, f"{state} {v:.2f} vs a {opt.kind} option")
            if total_past:
                # Laplace frequency among kinds offered now vs uniform
                k = len(kinds_present) or 1
                freq = (past_kinds.get(opt.kind, 0) + 1) / (total_past + k)
                add("track_record", 0.5 * math.log(freq * k), f"you chose {opt.kind} options {past_kinds.get(opt.kind, 0)} of {total_past} past times")
        scores[key] = sum(f["contribution"] for f in factors)
        explanations[key] = factors
    m = max(scores.values())
    exps = {k: math.exp((v - m) / TEMPERATURE) for k, v in scores.items()}
    s = sum(exps.values())
    dist = {k: round(v / s * (1 - RESERVE), 6) for k, v in exps.items()}
    dist[OTHER] = RESERVE
    top = max(keys, key=lambda k: dist[k])
    evidence = sum(len(f) for f in explanations.values())
    return {
        "engine_version": V2_ENGINE_VERSION,
        "public": {"question": req.question,
                   "options": [{"key": k, "label": o.label, "kind": o.kind} for k, o in zip(keys, req.options)] +
                              [{"key": OTHER, "label": "Something else", "kind": None}],
                   "character_id": character.id if character else None},
        "prediction": {
            "most_likely": top,
            "label": req.options[keys.index(top)].label,
            "probability": dist[top],
            "probability_kind": "experimental",
            "distribution": dist,
            "explanations": {k: f for k, f in explanations.items()},
            "evidence_count": evidence,
            "confidence": "low" if evidence < 2 or dist[top] < 0.5 else "moderate",
            "note": ("No evidence for or against any option: they are equally likely and the listed 'most likely' is only the first of a tie."
                     if evidence == 0 else None),
            "research_notes": history.research_notes("self_prediction"),
        },
        "engines": {"self": {"engine": "self", "distribution": dist, "top": top, "abstained": evidence == 0,
                             "probability_kind": "experimental", "basis": "habit/pattern matching, profile, emotion, personal track record"}},
        "emotional_state": req.emotional_state.model_dump(),
        "motivation": req.motivation,
    }
