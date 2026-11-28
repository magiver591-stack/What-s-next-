"""Pydantic input models for the V2 API."""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from ..schemas import Horizon
from .categories import CATEGORIES
from .profiles import BehaviorProfile


class ForecastIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000, description="What are we trying to predict?")
    category: str = Field(default="general")
    stages: list[str] = Field(default_factory=list, max_length=20, description="Ordered stage tags: what has happened so far")
    character_ids: list[int] = Field(default_factory=list, max_length=10)
    known_variables: dict[str, str] = Field(default_factory=dict, description="Answers the user KNOWS (not assumptions)")
    profile_overrides: dict[int, BehaviorProfile] = Field(default_factory=dict)
    horizon: Horizon = Horizon.next_month
    weights_version: Optional[str] = None

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError(f"category must be one of: {', '.join(CATEGORIES)}")
        return v

    @field_validator("stages")
    @classmethod
    def _stages(cls, v: list[str]) -> list[str]:
        out = []
        for s in v:
            s = s.strip().lower().replace(" ", "_")
            if not s or len(s) > 60:
                raise ValueError("stage tags must be 1..60 characters")
            out.append(s)
        return out


class SealForecastIn(ForecastIn):
    title: Optional[str] = Field(default=None, max_length=200)
    expires_at: Optional[str] = Field(default=None, description="ISO date/time when the outcome should be checked")


class OptionIn(BaseModel):
    label: str = Field(min_length=1, max_length=200)
    kind: Optional[Literal["routine", "new", "social", "solitary", "cautious", "bold", "indulgent", "disciplined"]] = None


class EmotionalState(BaseModel):
    stress: Optional[float] = Field(default=None, ge=0, le=1)
    energy: Optional[float] = Field(default=None, ge=0, le=1)
    mood: Optional[float] = Field(default=None, ge=0, le=1)


class SelfPredictIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    options: list[OptionIn] = Field(min_length=2, max_length=6)
    character_id: Optional[int] = None
    emotional_state: EmotionalState = Field(default_factory=EmotionalState)
    motivation: Optional[str] = Field(default=None, max_length=1000)
    blind: bool = True
    expires_at: Optional[str] = None


class SealedOutcomeIn(BaseModel):
    actual_key: str = Field(min_length=1, max_length=100)
    notes: Optional[str] = Field(default=None, max_length=2000)
    overlooked: list[str] = Field(default_factory=list, max_length=20)


class WeightsIn(BaseModel):
    config: dict
    note: Optional[str] = Field(default=None, max_length=500)


class TreeIn(BaseModel):
    category: str
    stages: list[str] = Field(default_factory=list, max_length=20)
    depth: int = Field(default=2, ge=1, le=4)
    branching: int = Field(default=3, ge=1, le=5)
    decision: Optional[str] = Field(default=None, description="Variable key to show as a decision at the root")

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        if v not in CATEGORIES:
            raise ValueError(f"category must be one of: {', '.join(CATEGORIES)}")
        return v


class ConsentIn(BaseModel):
    client_id: str = Field(min_length=6, max_length=100)
    document: str
    version: str
