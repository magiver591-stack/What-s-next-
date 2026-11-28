"""Behavioral / Probability Engine.

Pipeline (blueprint section 4):
  1. identify individuals            -> characters on the scenario
  2. analyze profiles                -> traits, resources, habits, goals, fears, triggers
  3. examine environment             -> ScenarioContext (constraints, stressors, cues)
  4. motivations & patterns          -> cue matching against goals/fears/triggers/habits
  5. generate candidates             -> action library + user custom actions
  6. remove impossible               -> hard constraints and known resource minimums
  7. score                           -> transparent additive factors
  8. rank                            -> softmax with horizon temperature + "unforeseen" reserve
  9. explain                         -> top factors in plain words
 10. missing info / unpredictables   -> unknown fields that mattered, horizon risks

Every number is a relative likelihood under hand-set rules, not a validated
probability. The Accuracy Lab measures whether these rules beat chance.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from ..config import ENGINE_VERSION
from ..schemas import (
    RESOURCE_NAMES,
    TRAIT_NAMES,
    Character,
    CharacterPrediction,
    Factor,
    RankedAction,
)
from . import chaos as chaos_engine
from .actions import LIBRARY, ActionTemplate, custom_template
from .scenario import HORIZON_RESERVE, HORIZON_TEMPERATURE, ScenarioContext, unpredictable_for
from .text import matching_items, tokens

DISCLAIMER = (
    "Likelihoods come from a transparent rule-based model (engine "
    f"{ENGINE_VERSION}). They are estimates, not guarantees, and are not yet "
    "statistically validated."
)

UNFORESEEN_KEY = "unforeseen"


@dataclass
class Scored:
    template: ActionTemplate
    score: float
    factors: list[Factor]


def candidates_for(ctx: ScenarioContext) -> list[ActionTemplate]:
    customs = [custom_template(i, a.label, a.tags) for i, a in enumerate(ctx.scenario.custom_actions)]
    return list(LIBRARY) + customs


def impossibility(t: ActionTemplate, resources: dict[str, float | None], ctx: ScenarioContext) -> str | None:
    for combo in t.blocked_by:
        if combo <= ctx.constraints:
            return "Blocked by situation: " + " + ".join(sorted(combo))
    for res, minimum in t.requires.items():
        value = resources.get(res)
        if value is not None and value < minimum:
            return f"Requires {res} >= {minimum:.2f}; known {res} is {value:.2f}"
    return None


def score_action(
    t: ActionTemplate,
    character: Character,
    traits: dict[str, float | None],
    resources: dict[str, float | None],
    ctx: ScenarioContext,
    history: Counter,
) -> Scored:
    factors: list[Factor] = []

    def add(name: str, value: float, detail: str) -> None:
        if abs(value) >= 0.005:
            factors.append(Factor(factor=name, contribution=round(value, 3), detail=detail))

    # Trait fit: (trait - 0.5) * 2 * weight. Unknown traits contribute nothing.
    for trait, w in t.traits.items():
        v = traits.get(trait)
        if v is not None:
            add(f"trait:{trait}", (v - 0.5) * 2 * w * 0.8, f"{trait.replace('_', ' ')} {v:.2f} (weight {w:+.1f})")

    # Resource fit (soft).
    for res, w in t.resources.items():
        v = resources.get(res)
        if v is not None:
            add(f"resource:{res}", (v - 0.5) * 2 * w * 0.6, f"{res.replace('_', ' ')} {v:.2f} (weight {w:+.1f})")

    # Situation cues: words in the scenario that point at this action.
    cue_hits = t.tags & ctx.cue_tokens
    if cue_hits:
        add("situation_cue", min(0.3 * len(cue_hits), 0.9), "scenario mentions: " + ", ".join(sorted(cue_hits)))

    # Motivation: triggers, fears, goals present in the scenario.
    triggered = matching_items(character.triggers, ctx.cue_tokens)
    if triggered and "reactive" in t.kind:
        add("motivation:trigger", 0.6, "known trigger present: " + "; ".join(triggered))
    feared = matching_items(character.fears, ctx.cue_tokens)
    if feared and "avoidant" in t.kind:
        add("motivation:fear", 0.5, "situation touches a fear: " + "; ".join(feared))
    goals = matching_items(character.goals, ctx.cue_tokens)
    if goals and "goal" in t.kind:
        add("motivation:goal", 0.5, "situation relates to goal: " + "; ".join(goals))
    action_words = t.tags | tokens(t.label)
    valued = matching_items(character.values, action_words)
    if valued:
        add("motivation:values", 0.3, "consistent with values: " + "; ".join(valued))

    # Habits, known patterns, past decisions from the profile.
    habits = matching_items(character.habits, action_words)
    if habits:
        add("habit", 0.5, "habit: " + "; ".join(habits))
    if "routine" in t.kind and character.habits:
        add("habit", 0.2, "has established routines")
    patterns = matching_items(character.known_patterns, action_words)
    if patterns:
        add("known_pattern", 0.45, "pattern: " + "; ".join(patterns))
    previous = matching_items(character.previous_decisions, action_words)
    if previous:
        add("previous_decision", 0.3, "similar past decision: " + "; ".join(previous))

    # Confirmed past outcomes, only when the user connected history.
    if history.get(t.key):
        n = min(history[t.key], 3)
        add("confirmed_history", 0.3 * n, f"chose this in {history[t.key]} confirmed past outcome(s)")

    # Environment pressure amplifies reactive behavior in less stable people.
    stability = traits.get("emotional_stability")
    if ctx.stressor_count and "reactive" in t.kind and stability is not None:
        add("environment:stress", 0.15 * ctx.stressor_count * (1 - stability), f"{ctx.stressor_count} stressor(s), stability {stability:.2f}")
    if "social" in t.kind and ctx.others_present:
        add("environment:others_present", 0.2, "other people are present")

    # V2: soft behavioral-profile nudge (unknown profile contributes nothing).
    from ..v2.profiles import ACTION_AFFINITY, PHASE1_PROFILE_WEIGHT, affinity

    prof = affinity(character.behavior_profile, ACTION_AFFINITY, t.key) * PHASE1_PROFILE_WEIGHT
    if prof:
        bp = character.behavior_profile
        add("profile", prof, f"behavioral profile {bp.primary}" + (f"/{bp.secondary}" if bp.secondary != "unknown" else "") + " (soft, experimental)")

    # Weak skill match.
    skills = matching_items(character.skills, action_words)
    if skills:
        add("skill", 0.25, "has relevant skill: " + "; ".join(skills))

    # Horizon fit.
    hb = t.horizon_bias.get(ctx.scenario.horizon.value, 0.0)
    add("horizon_fit", hb, f"fit for {ctx.scenario.horizon.value.replace('_', ' ')}")

    score = sum(f.contribution for f in factors)
    return Scored(template=t, score=round(score, 4), factors=factors)


def score_all(
    character: Character,
    ctx: ScenarioContext,
    traits: dict[str, float | None] | None = None,
    resources: dict[str, float | None] | None = None,
) -> tuple[list[Scored], list[dict]]:
    traits = traits if traits is not None else character.traits.model_dump()
    resources = resources if resources is not None else character.resources.model_dump()
    history: Counter = Counter()
    if ctx.scenario.connect_history:
        history = Counter(h.action_key for h in character.outcome_history)
    kept: list[Scored] = []
    removed: list[dict] = []
    for t in candidates_for(ctx):
        reason = impossibility(t, resources, ctx)
        if reason:
            removed.append({"key": t.key, "label": t.label, "reason": reason})
            continue
        kept.append(score_action(t, character, traits, resources, ctx, history))
    kept.sort(key=lambda s: s.score, reverse=True)
    return kept, removed


def softmax(scores: list[float], temperature: float) -> list[float]:
    if not scores:
        return []
    m = max(scores)
    exps = [math.exp((s - m) / temperature) for s in scores]
    total = sum(exps)
    return [e / total for e in exps]


def data_gap(character: Character, kept: list[Scored]) -> float:
    """Share of the traits/resources the top candidates depend on that are unknown."""
    relevant: set[str] = set()
    for s in kept[:5]:
        relevant |= {f"t:{k}" for k in s.template.traits} | {f"r:{k}" for k in s.template.resources}
    if not relevant:
        return 1.0
    unknown = 0
    for item in relevant:
        kind, name = item.split(":", 1)
        source = character.traits if kind == "t" else character.resources
        unknown += getattr(source, name) is None
    return unknown / len(relevant)


def explain(s: Scored, rank: int) -> str:
    pos = sorted((f for f in s.factors if f.contribution > 0), key=lambda f: -f.contribution)[:3]
    neg = sorted((f for f in s.factors if f.contribution < 0), key=lambda f: f.contribution)[:2]
    parts = []
    if pos:
        parts.append("Pushed up by " + "; ".join(f.detail for f in pos))
    if neg:
        parts.append("held back by " + "; ".join(f.detail for f in neg))
    if not parts:
        return f"#{rank}: no profile or situation evidence for or against; near the default likelihood."
    return f"#{rank}: " + ", ".join(parts) + "."


def missing_information(character: Character, kept: list[Scored], ctx: ScenarioContext) -> list[str]:
    missing: list[str] = []
    used_traits: set[str] = set()
    used_res: set[str] = set()
    for s in kept[:4]:
        used_traits |= set(s.template.traits)
        used_res |= set(s.template.resources) | set(s.template.requires)
    for t in TRAIT_NAMES:
        if t in used_traits and getattr(character.traits, t) is None:
            missing.append(f"{character.name}: {t.replace('_', ' ')} is unknown (affects top candidates)")
    for r in RESOURCE_NAMES:
        if r in used_res and getattr(character.resources, r) is None:
            missing.append(f"{character.name}: current {r.replace('_', ' ')} is unknown")
    for field in ("habits", "goals", "fears", "triggers"):
        if not getattr(character, field):
            missing.append(f"{character.name}: no {field} recorded")
    return missing + ctx.missing


def predict_for_character(character: Character, ctx: ScenarioContext) -> CharacterPrediction:
    horizon = ctx.scenario.horizon
    kept, removed = score_all(character, ctx)
    gap = data_gap(character, kept)

    chaos = chaos_engine.compute(character, ctx, score_all)

    temperature = HORIZON_TEMPERATURE[horizon] * (1 + 0.5 * gap)
    reserve = min(HORIZON_RESERVE[horizon] + 0.10 * gap + 0.15 * chaos.index, 0.6)
    probs = softmax([s.score for s in kept], temperature)

    ranked = [
        RankedAction(
            key=s.template.key,
            label=s.template.label,
            probability=round(p * (1 - reserve), 4),
            score=s.score,
            factors=s.factors,
            explanation=explain(s, i + 1),
        )
        for i, (s, p) in enumerate(zip(kept, probs))
    ]
    top = ranked[0].probability if ranked else 0.0
    if gap > 0.5 or chaos.index > 0.6 or top < 0.2:
        confidence = "low"
    elif top >= 0.35 and chaos.index < 0.35 and gap < 0.25:
        confidence = "higher"
    else:
        confidence = "moderate"

    return CharacterPrediction(
        character_id=character.id,
        character_name=character.name,
        horizon=horizon,
        ranked=ranked,
        unforeseen_probability=round(reserve, 4),
        removed=removed,
        missing_information=missing_information(character, kept, ctx),
        unpredictable_variables=unpredictable_for(horizon),
        chaos=chaos,
        confidence=confidence,
        disclaimer=DISCLAIMER,
    )
