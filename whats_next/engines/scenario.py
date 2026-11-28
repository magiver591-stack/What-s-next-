"""Scenario Engine: turns raw situation input into a structured context.

Holds the horizon model: longer horizons flatten the distribution
(temperature) and reserve more probability for outcomes the engine did not
model ("unforeseen").
"""

from __future__ import annotations

from dataclasses import dataclass

from ..schemas import Character, Horizon, ScenarioIn
from .text import tokens, tokens_of

# temperature: higher = flatter (less certain) distribution
HORIZON_TEMPERATURE = {
    Horizon.next_minute: 0.6,
    Horizon.next_10_minutes: 0.7,
    Horizon.next_hour: 0.8,
    Horizon.next_24_hours: 1.0,
    Horizon.next_week: 1.2,
    Horizon.next_month: 1.4,
    Horizon.long_term: 1.7,
}

# probability held back for "something the engine did not model"
HORIZON_RESERVE = {
    Horizon.next_minute: 0.05,
    Horizon.next_10_minutes: 0.07,
    Horizon.next_hour: 0.10,
    Horizon.next_24_hours: 0.14,
    Horizon.next_week: 0.20,
    Horizon.next_month: 0.27,
    Horizon.long_term: 0.35,
}

HORIZON_ORDER = list(Horizon)

UNPREDICTABLE = {
    "short": ["sudden emotional reactions", "an interruption or unexpected arrival", "new information arriving mid-moment"],
    "mid": ["changes in mood or energy", "advice from someone not modeled", "small logistical failures (transport, phone, money access)"],
    "long": ["life events (health, job, relationships)", "changes in resources", "new people entering the picture", "the person changing their own mind as they learn"],
}


def horizon_position(h: Horizon) -> float:
    """0 for next minute .. 1 for long term."""
    return HORIZON_ORDER.index(h) / (len(HORIZON_ORDER) - 1)


def unpredictable_for(h: Horizon) -> list[str]:
    pos = horizon_position(h)
    if pos < 0.3:
        return UNPREDICTABLE["short"]
    if pos < 0.7:
        return UNPREDICTABLE["short"][:1] + UNPREDICTABLE["mid"]
    return UNPREDICTABLE["mid"][:1] + UNPREDICTABLE["long"]


@dataclass
class ScenarioContext:
    scenario: ScenarioIn
    cue_tokens: set[str]
    constraints: set[str]
    others_present: bool
    stressor_count: int
    missing: list[str]


def build_context(scenario: ScenarioIn, characters: list[Character]) -> ScenarioContext:
    env = scenario.environment
    cue = tokens(scenario.description) | tokens_of(env.stressors)
    if env.setting:
        cue |= tokens(env.setting)
    constraints = {c.value for c in env.constraints}
    others = bool(scenario.other_people) or len(characters) > 1
    missing: list[str] = []
    if not env.setting:
        missing.append("Setting/location not described")
    if env.public is None:
        missing.append("Unknown whether the setting is public or private")
    if not env.stressors:
        missing.append("No environmental stressors listed (time pressure, noise, money, danger)")
    if len(tokens(scenario.description)) < 4:
        missing.append("Situation description is very short")
    return ScenarioContext(
        scenario=scenario,
        cue_tokens=cue,
        constraints=constraints,
        others_present=others,
        stressor_count=len(env.stressors),
        missing=missing,
    )
