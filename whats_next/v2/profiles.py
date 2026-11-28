"""Four simplified behavioral profiles (inspired by, not equal to, DISC).

IMPORTANT: DISC-style typologies are not scientifically validated predictors
(Wikipedia describes DISC assessments as pseudoscientific). In What's Next the
profiles are a user-selected, *soft* heuristic: they nudge scores a little and
never override observed habits, traits, constraints or history. "unknown" is a
first-class value and contributes nothing.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

ProfileKey = Literal["driver", "influencer", "stabilizer", "analyzer", "unknown"]
PROFILE_KEYS: list[str] = ["driver", "influencer", "stabilizer", "analyzer", "unknown"]

PROFILES: dict[str, dict] = {
    "driver": {
        "type": "A",
        "label": "The Driver",
        "traits": ["competitive", "independent", "assertive"],
        "motivated_by": ["control", "achievement", "results"],
    },
    "influencer": {
        "type": "B",
        "label": "The Influencer",
        "traits": ["expressive", "social", "persuasive"],
        "motivated_by": ["attention", "recognition", "connection"],
    },
    "stabilizer": {
        "type": "C",
        "label": "The Stabilizer",
        "traits": ["loyal", "patient", "cooperative"],
        "motivated_by": ["security", "consistency", "harmony"],
    },
    "analyzer": {
        "type": "D",
        "label": "The Analyzer",
        "traits": ["observant", "cautious", "logical"],
        "motivated_by": ["accuracy", "evidence", "understanding"],
    },
    "unknown": {
        "type": "?",
        "label": "Unknown",
        "traits": [],
        "motivated_by": [],
        "note": "Not enough information. Contributes nothing; never guessed.",
    },
}

# Soft affinities toward the Phase 1 action library (experimental, hand-set).
ACTION_AFFINITY: dict[str, dict[str, float]] = {
    "driver": {"confront": 0.5, "calculated_risk": 0.4, "impulsive_move": 0.2, "withdraw": -0.4, "keep_routine": -0.2},
    "influencer": {"seek_support": 0.5, "go_somewhere": 0.2, "impulsive_move": 0.2, "emotional_outburst": 0.15, "withdraw": -0.3},
    "stabilizer": {"keep_routine": 0.5, "seek_support": 0.3, "withdraw": 0.15, "confront": -0.4, "impulsive_move": -0.3},
    "analyzer": {"plan_carefully": 0.6, "creative_workaround": 0.1, "impulsive_move": -0.5, "emotional_outburst": -0.3},
    "unknown": {},
}

# Soft affinities toward option "kinds" used by Predict Yourself (experimental).
OPTION_KIND_AFFINITY: dict[str, dict[str, float]] = {
    "driver": {"bold": 0.5, "disciplined": 0.3, "cautious": -0.3, "routine": -0.2},
    "influencer": {"social": 0.5, "new": 0.3, "indulgent": 0.2, "solitary": -0.3},
    "stabilizer": {"routine": 0.5, "cautious": 0.3, "new": -0.3, "bold": -0.3},
    "analyzer": {"cautious": 0.4, "disciplined": 0.4, "indulgent": -0.3, "bold": -0.2},
    "unknown": {},
}

SECONDARY_FACTOR = 0.5
PHASE1_PROFILE_WEIGHT = 0.5  # scales ACTION_AFFINITY inside the Phase 1 scorer (max ~0.3 per action)


class BehaviorProfile(BaseModel):
    primary: ProfileKey = "unknown"
    secondary: ProfileKey = "unknown"
    basis: Literal["user_selected", "self_reported", "inferred"] = Field(
        default="user_selected",
        description="How the profile was chosen. Profiles are inferences about people, never facts.",
    )

    @model_validator(mode="after")
    def _distinct(self) -> "BehaviorProfile":
        if self.primary == "unknown" and self.secondary != "unknown":
            raise ValueError("Set a primary profile before a secondary one")
        if self.primary != "unknown" and self.primary == self.secondary:
            raise ValueError("Primary and secondary profiles must differ")
        return self

    @property
    def known(self) -> bool:
        return self.primary != "unknown"


def profile_weights(profile: BehaviorProfile | None) -> list[tuple[str, float]]:
    """[(profile_key, multiplier)] for the known parts of a profile."""
    if profile is None or not profile.known:
        return []
    out = [(profile.primary, 1.0)]
    if profile.secondary != "unknown":
        out.append((profile.secondary, SECONDARY_FACTOR))
    return out


def affinity(profile: BehaviorProfile | None, table: dict[str, dict[str, float]], key: str) -> float:
    return sum(table.get(p, {}).get(key, 0.0) * m for p, m in profile_weights(profile))
