"""Pydantic models for the API and engines.

Rule: unknown stays unknown. Every trait and resource is Optional and defaults
to None. The engines treat None as "not known" and report it as missing
information; they never fill it with a guess.
"""

from __future__ import annotations

from enum import Enum
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

from .v2.profiles import BehaviorProfile

Unit = Optional[float]


def unit_field(desc: str) -> Unit:  # 0..1 slider, None = unknown
    return Field(default=None, ge=0.0, le=1.0, description=desc)


class Traits(BaseModel):
    """Personality sliders, 0 = very low, 1 = very high, None = unknown."""

    model_config = ConfigDict(extra="forbid")

    risk_tolerance: Unit = unit_field("Willingness to accept risk")
    impulsiveness: Unit = unit_field("Acts before thinking")
    creativity: Unit = unit_field("Finds unusual solutions")
    sociability: Unit = unit_field("Seeks out other people")
    conscientiousness: Unit = unit_field("Plans, follows through")
    emotional_stability: Unit = unit_field("Stays calm under pressure")
    agreeableness: Unit = unit_field("Cooperative, avoids conflict")
    curiosity: Unit = unit_field("Drawn to new information")
    assertiveness: Unit = unit_field("Speaks up, takes charge")
    optimism: Unit = unit_field("Expects good outcomes")


class Resources(BaseModel):
    """What the character has available right now, 0..1, None = unknown."""

    model_config = ConfigDict(extra="forbid")

    money: Unit = unit_field("Financial means")
    energy: Unit = unit_field("Physical / mental energy")
    time: Unit = unit_field("Free time available")
    social_support: Unit = unit_field("People they can lean on")
    health: Unit = unit_field("Physical condition")


TRAIT_NAMES = list(Traits.model_fields)
RESOURCE_NAMES = list(Resources.model_fields)


class Relationship(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    type: str = Field(default="unknown", max_length=50)
    closeness: Unit = unit_field("0 distant .. 1 very close")


class CharacterIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal["self", "fictional", "historical", "consenting_person"] = "fictional"
    age: Optional[int] = Field(default=None, ge=0, le=150)
    occupation: Optional[str] = Field(default=None, max_length=200)
    background: Optional[str] = Field(default=None, max_length=4000)
    traits: Traits = Field(default_factory=Traits)
    resources: Resources = Field(default_factory=Resources)
    skills: list[str] = Field(default_factory=list)
    habits: list[str] = Field(default_factory=list)
    goals: list[str] = Field(default_factory=list)
    fears: list[str] = Field(default_factory=list)
    values: list[str] = Field(default_factory=list)
    triggers: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    known_patterns: list[str] = Field(default_factory=list)
    previous_decisions: list[str] = Field(default_factory=list)
    relationships: list[Relationship] = Field(default_factory=list)
    notes: Optional[str] = Field(default=None, max_length=4000)
    behavior_profile: BehaviorProfile = Field(
        default_factory=BehaviorProfile,
        description="V2: primary + secondary behavioral profile (soft influence; 'unknown' contributes nothing)",
    )


class OutcomeMemory(BaseModel):
    """A confirmed outcome the user chose to attach to a profile."""

    prediction_id: int
    action_key: str
    horizon: str
    recorded_at: str


class Character(CharacterIn):
    id: int
    created_at: str
    updated_at: str
    outcome_history: list[OutcomeMemory] = Field(default_factory=list)
    completeness: float = 0.0


class Horizon(str, Enum):
    next_minute = "next_minute"
    next_10_minutes = "next_10_minutes"
    next_hour = "next_hour"
    next_24_hours = "next_24_hours"
    next_week = "next_week"
    next_month = "next_month"
    long_term = "long_term"


class Constraint(str, Enum):
    """Hard facts about the situation that make some actions impossible."""

    alone = "alone"
    no_money_access = "no_money_access"
    no_communication = "no_communication"
    no_transport = "no_transport"
    physically_restricted = "physically_restricted"
    must_stay_put = "must_stay_put"


class Environment(BaseModel):
    setting: Optional[str] = Field(default=None, max_length=200)
    public: Optional[bool] = None
    constraints: list[Constraint] = Field(default_factory=list)
    stressors: list[str] = Field(default_factory=list)


class CustomAction(BaseModel):
    """A user-supplied candidate action, scored by the same rules."""

    label: str = Field(min_length=2, max_length=200)
    tags: list[str] = Field(default_factory=list)


class ScenarioIn(BaseModel):
    description: str = Field(min_length=3, max_length=4000)
    character_ids: list[int] = Field(min_length=1, max_length=10)
    other_people: list[str] = Field(default_factory=list, description="People present without a profile")
    environment: Environment = Field(default_factory=Environment)
    horizon: Horizon = Horizon.next_hour
    custom_actions: list[CustomAction] = Field(default_factory=list, max_length=10)
    connect_history: bool = Field(
        default=False,
        description="Off by default: each session starts fresh. On: confirmed past outcomes may influence scoring.",
    )
    save: bool = Field(default=False, description="Save to the Accuracy Lab")


class Factor(BaseModel):
    factor: str
    contribution: float
    detail: str


class RankedAction(BaseModel):
    key: str
    label: str
    probability: float
    score: float
    factors: list[Factor]
    explanation: str


class ChaosReport(BaseModel):
    index: float
    stage: Literal["Patterns", "Pressure", "Drift", "Divergence"]
    flip_rate: float
    horizon_component: float
    sensitive_to: list[str]
    note: str


class CharacterPrediction(BaseModel):
    character_id: int
    character_name: str
    prediction_id: Optional[int] = None
    horizon: Horizon
    ranked: list[RankedAction]
    unforeseen_probability: float
    removed: list[dict]
    missing_information: list[str]
    unpredictable_variables: list[str]
    chaos: ChaosReport
    confidence: Literal["low", "moderate", "higher"]
    disclaimer: str


class PredictionResponse(BaseModel):
    engine_version: str
    scenario_id: Optional[int] = None
    predictions: list[CharacterPrediction]
    llm_used: bool = False
    llm_commentary: Optional[str] = None


class OutcomeIn(BaseModel):
    actual_key: str = Field(min_length=1, max_length=100, description="Key of the action that happened, or 'unforeseen'")
    actual_description: Optional[str] = Field(default=None, max_length=2000)
    explanation: Optional[str] = Field(default=None, max_length=2000, description="Why the prediction was wrong / right")
    overlooked: list[str] = Field(default_factory=list, description="Variables the engine missed")
    apply_to_profile: bool = Field(default=False, description="Let this confirmed outcome inform future connected sessions")
