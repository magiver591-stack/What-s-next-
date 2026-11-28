"""Candidate action library.

Generic behavioral archetypes. Each one says which traits push toward it,
which resources it needs (hard minimums make it impossible), which situation
constraints block it, and how it fits each time horizon.

Weights are hand-set priors for Phase 1, documented in docs/DECISIONS.md.
They are NOT statistically validated; the Accuracy Lab exists to test them.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ActionTemplate:
    key: str
    label: str
    tags: frozenset[str]                       # stemmed keywords for cue matching
    traits: dict[str, float] = field(default_factory=dict)      # trait -> weight
    resources: dict[str, float] = field(default_factory=dict)   # soft pull toward having resource
    requires: dict[str, float] = field(default_factory=dict)    # resource -> minimum (else impossible)
    # Impossible if ALL constraints in any one of these sets are present.
    blocked_by: tuple[frozenset[str], ...] = ()
    horizon_bias: dict[str, float] = field(default_factory=dict)
    kind: frozenset[str] = frozenset()         # reactive / avoidant / goal / social / routine


def _t(*words: str) -> frozenset[str]:
    from .text import stem

    return frozenset(stem(w) for w in words)


SHORT = {"next_minute": 0.4, "next_10_minutes": 0.3, "next_hour": 0.1, "next_week": -0.2, "next_month": -0.3, "long_term": -0.4}
LONG = {"next_minute": -0.5, "next_10_minutes": -0.3, "next_hour": -0.1, "next_week": 0.2, "next_month": 0.3, "long_term": 0.4}

LIBRARY: list[ActionTemplate] = [
    ActionTemplate(
        key="confront",
        label="Confront the person or issue directly",
        tags=_t("confront", "argue", "conflict", "insult", "unfair", "challenge", "complain", "demand", "accuse"),
        traits={"assertiveness": 1.0, "agreeableness": -0.6, "impulsiveness": 0.3},
        resources={"energy": 0.3},
        blocked_by=(frozenset({"alone", "no_communication"}),),
        horizon_bias={"next_minute": 0.2, "next_10_minutes": 0.2},
        kind=frozenset({"reactive"}),
    ),
    ActionTemplate(
        key="withdraw",
        label="Withdraw, avoid, or put it off",
        tags=_t("avoid", "leave", "hide", "ignore", "procrastinate", "overwhelm", "scared", "anxious", "embarrass"),
        traits={"agreeableness": 0.3, "assertiveness": -0.7, "emotional_stability": -0.5, "sociability": -0.3},
        horizon_bias={"next_10_minutes": 0.1, "next_hour": 0.1},
        kind=frozenset({"avoidant"}),
    ),
    ActionTemplate(
        key="seek_support",
        label="Reach out to someone for help or advice",
        tags=_t("help", "advice", "friend", "family", "call", "talk", "ask", "support", "lonely"),
        traits={"sociability": 0.9, "agreeableness": 0.3, "emotional_stability": -0.2},
        resources={"social_support": 0.8},
        blocked_by=(frozenset({"alone", "no_communication"}),),
        horizon_bias={"next_minute": -0.2},
        kind=frozenset({"social"}),
    ),
    ActionTemplate(
        key="impulsive_move",
        label="Make a fast, impulsive move",
        tags=_t("sudden", "opportunity", "tempt", "deal", "now", "rush", "excite", "dare", "chance"),
        traits={"impulsiveness": 1.0, "risk_tolerance": 0.6, "conscientiousness": -0.6},
        horizon_bias=SHORT,
        kind=frozenset({"reactive"}),
    ),
    ActionTemplate(
        key="plan_carefully",
        label="Stop, gather information, and plan before acting",
        tags=_t("plan", "decision", "research", "think", "compare", "offer", "choose", "budget", "option"),
        traits={"conscientiousness": 1.0, "impulsiveness": -0.7, "curiosity": 0.3},
        resources={"time": 0.5},
        horizon_bias=LONG,
        kind=frozenset({"goal"}),
    ),
    ActionTemplate(
        key="keep_routine",
        label="Stick to the usual routine and change nothing",
        tags=_t("routine", "usual", "normal", "habit", "comfort", "familiar", "same"),
        traits={"risk_tolerance": -0.7, "curiosity": -0.4, "conscientiousness": 0.2},
        kind=frozenset({"routine"}),
    ),
    ActionTemplate(
        key="spend_to_solve",
        label="Spend money to solve or escape the situation",
        tags=_t("buy", "pay", "purchase", "money", "cost", "price", "shop", "hire", "rent"),
        traits={"impulsiveness": 0.3, "risk_tolerance": 0.2},
        resources={"money": 0.9},
        requires={"money": 0.15},
        blocked_by=(frozenset({"no_money_access"}),),
        kind=frozenset({"goal"}),
    ),
    ActionTemplate(
        key="calculated_risk",
        label="Take a calculated risk toward what they want",
        tags=_t("risk", "bet", "invest", "venture", "gamble", "leap", "apply", "offer", "move"),
        traits={"risk_tolerance": 0.8, "conscientiousness": 0.4, "optimism": 0.5, "impulsiveness": -0.2},
        resources={"energy": 0.3},
        horizon_bias=LONG,
        kind=frozenset({"goal"}),
    ),
    ActionTemplate(
        key="creative_workaround",
        label="Improvise a creative workaround",
        tags=_t("stuck", "problem", "broken", "block", "fix", "build", "solve", "puzzle", "invent"),
        traits={"creativity": 1.0, "curiosity": 0.5, "optimism": 0.2},
        resources={"energy": 0.3},
        kind=frozenset({"goal"}),
    ),
    ActionTemplate(
        key="emotional_outburst",
        label="React emotionally (anger, tears, panic) before thinking",
        tags=_t("insult", "betray", "loss", "shock", "stress", "angry", "fight", "humiliate", "pressure", "provoke"),
        traits={"emotional_stability": -1.0, "impulsiveness": 0.5},
        horizon_bias={"next_minute": 0.4, "next_10_minutes": 0.3, "next_week": -0.4, "next_month": -0.6, "long_term": -0.8},
        kind=frozenset({"reactive"}),
    ),
    ActionTemplate(
        key="rest_recover",
        label="Rest, recover, or disengage to recharge",
        tags=_t("tired", "exhaust", "sick", "sleep", "burnout", "injur", "drain", "late", "rest"),
        traits={"conscientiousness": 0.1},
        resources={"energy": -0.9, "health": -0.5},
        horizon_bias={"next_hour": 0.1, "next_24_hours": 0.2},
        kind=frozenset({"avoidant"}),
    ),
    ActionTemplate(
        key="go_somewhere",
        label="Physically leave and go somewhere else",
        tags=_t("leave", "travel", "drive", "walk", "escape", "visit", "trip", "go", "run"),
        traits={"impulsiveness": 0.3, "risk_tolerance": 0.3, "curiosity": 0.3},
        resources={"energy": 0.3},
        blocked_by=(frozenset({"no_transport"}), frozenset({"must_stay_put"}), frozenset({"physically_restricted"})),
        kind=frozenset({"avoidant"}),
    ),
]


def by_key() -> dict[str, ActionTemplate]:
    return {a.key: a for a in LIBRARY}


def custom_template(index: int, label: str, tags: list[str]) -> ActionTemplate:
    from .text import tokens

    words = tokens(label)
    for tag in tags:
        words |= tokens(tag)
    return ActionTemplate(key=f"custom_{index + 1}", label=label, tags=frozenset(words), kind=frozenset({"custom"}))
