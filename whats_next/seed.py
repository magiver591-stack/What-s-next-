"""Fictional sample characters. No real people. Run: python -m whats_next.seed"""

from __future__ import annotations

from .config import get_settings
from .db import Database
from .engines.character import CharacterRepository
from .schemas import CharacterIn, Relationship, Resources, Traits
from .v2.profiles import BehaviorProfile

SAMPLES: list[CharacterIn] = [
    CharacterIn(
        name="Nova Reyes",
        kind="fictional",
        age=29,
        occupation="Freelance drone pilot",
        background="Fictional test character. Grew up in a small coastal town, left early to chase work.",
        traits=Traits(risk_tolerance=0.85, impulsiveness=0.8, creativity=0.7, sociability=0.6,
                      conscientiousness=0.25, emotional_stability=0.4, agreeableness=0.45,
                      curiosity=0.8, assertiveness=0.75, optimism=0.7),
        resources=Resources(money=0.3, energy=0.8, time=0.6, social_support=0.5, health=0.9),
        skills=["flying drones", "improvising repairs"],
        habits=["jumps at sudden opportunities", "drives to the coast when stressed"],
        goals=["start her own aerial filming business"],
        fears=["being stuck in a boring routine"],
        values=["freedom", "adventure"],
        triggers=["being told she can't do something", "unfair treatment"],
        known_patterns=["confronts people who doubt her"],
        previous_decisions=["quit a stable job on impulse for a risky gig"],
        relationships=[Relationship(name="Theo Marsh", type="friend", closeness=0.7)],
        behavior_profile=BehaviorProfile(primary="driver", secondary="influencer"),
    ),
    CharacterIn(
        name="Theo Marsh",
        kind="fictional",
        age=41,
        occupation="Hospital pharmacist",
        background="Fictional test character. Careful, methodical, supports a large family.",
        traits=Traits(risk_tolerance=0.2, impulsiveness=0.15, creativity=0.4, sociability=0.45,
                      conscientiousness=0.9, emotional_stability=0.75, agreeableness=0.8,
                      curiosity=0.5, assertiveness=0.35, optimism=0.5),
        resources=Resources(money=0.6, energy=0.4, time=0.2, social_support=0.8, health=0.7),
        skills=["research", "budgeting"],
        habits=["researches every decision before acting", "keeps the same weekly routine"],
        goals=["pay off the family home", "plan for his kids' education"],
        fears=["financial loss", "letting his family down"],
        values=["stability", "responsibility"],
        triggers=["chaos at work"],
        known_patterns=["asks his sister for advice before big decisions"],
        previous_decisions=["turned down a risky investment after comparing options"],
        relationships=[Relationship(name="Nova Reyes", type="friend", closeness=0.7)],
        behavior_profile=BehaviorProfile(primary="analyzer", secondary="stabilizer"),
    ),
    CharacterIn(
        name="Ash",
        kind="fictional",
        background="Fictional test character with a deliberately sparse profile, to show how unknowns widen uncertainty.",
        traits=Traits(curiosity=0.6),
    ),
]


def seed(db: Database) -> int:
    repo = CharacterRepository(db)
    if repo.count():
        return 0
    for profile in SAMPLES:
        repo.create(profile)
    return len(SAMPLES)


if __name__ == "__main__":
    n = seed(Database(get_settings().db_path))
    print(f"Seeded {n} fictional characters." if n else "Database already has characters; nothing seeded.")
