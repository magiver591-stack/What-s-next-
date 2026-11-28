import pytest
from pydantic import ValidationError

from whats_next.engines.behavior import score_all
from whats_next.engines.scenario import build_context
from whats_next.schemas import ScenarioIn
from whats_next.v2 import history
from whats_next.v2.categories import CATEGORIES
from whats_next.v2.profiles import BehaviorProfile, affinity, ACTION_AFFINITY


def test_profile_validation():
    assert BehaviorProfile().primary == "unknown"
    BehaviorProfile(primary="driver", secondary="analyzer")
    with pytest.raises(ValidationError):
        BehaviorProfile(primary="driver", secondary="driver")
    with pytest.raises(ValidationError):
        BehaviorProfile(primary="unknown", secondary="driver")
    with pytest.raises(ValidationError):
        BehaviorProfile(primary="wizard")


def test_unknown_profile_contributes_nothing():
    assert affinity(BehaviorProfile(), ACTION_AFFINITY, "confront") == 0
    # secondary counts half
    assert affinity(BehaviorProfile(primary="stabilizer", secondary="driver"), ACTION_AFFINITY, "confront") == pytest.approx(-0.4 + 0.25)


def _scores(ch):
    s = ScenarioIn(description="A tense meeting about the budget", character_ids=[ch.id])
    kept, _ = score_all(ch, build_context(s, [ch]))
    return {k.template.key: k for k in kept}


def test_profile_influences_scoring_softly(blank):
    base = _scores(blank)
    driver = _scores(blank.model_copy(update={"behavior_profile": BehaviorProfile(primary="driver")}))
    analyzer = _scores(blank.model_copy(update={"behavior_profile": BehaviorProfile(primary="analyzer")}))
    assert driver["confront"].score > base["confront"].score
    assert analyzer["plan_carefully"].score > base["plan_carefully"].score
    assert analyzer["impulsive_move"].score < base["impulsive_move"].score
    # soft: never more than 0.3 per action from the profile
    for k in base:
        assert abs(driver[k].score - base[k].score) <= 0.3 + 1e-9
    assert any(f.factor == "profile" for f in driver["confront"].factors)


def test_dataset_is_sourced_small_and_contradictory():
    data = history.load_dataset()
    assert "SEED" in data["status"]
    ids = {c["id"] for c in data["cases"]}
    assert 10 <= len(ids) <= 60
    for c in data["cases"]:
        assert c["sources"] and all(s["url"].startswith("https://") for s in c["sources"])
        assert c["category"] in CATEGORIES and c["outcome"] in CATEGORIES[c["category"]]["outcomes"]
        assert all(st in CATEGORIES[c["category"]]["stages"] for st in c["stages"]), c["id"]
        assert set(c.get("contrasts_with", [])) <= ids
    # Contradictory examples: similar sequences (>= 3 shared stages in order) with different outcomes, in each seeded category.
    for cat in ("business", "conflict"):
        cs = history.cases(cat)
        assert any(a["outcome"] != b["outcome"] and history.lcs(a["stages"], b["stages"]) >= 3 for a in cs for b in cs), cat


def test_sequence_order_matters():
    seq = ["market_leadership", "disruptive_technology_emerges", "core_business_protected", "revenue_decline"]
    case = seq + ["financial_crisis"]
    forward = history.sequence_similarity(seq, case)
    reverse = history.sequence_similarity(list(reversed(seq)), case)
    assert forward > reverse
    assert history.sequence_similarity([], case) == 0


def test_match_is_sequence_not_keyword():
    # Same keywords in the question, different sequences -> different nearest cases
    q = "film camera company"
    a = history.match("business", ["market_leadership", "disruptive_technology_emerges", "core_business_protected"], q)
    b = history.match("business", ["market_leadership", "disruptive_technology_emerges", "adapts_to_disruption"], q)
    assert a[0]["outcome"] == "declines_or_fails"
    assert b[0]["outcome"] == "thrives"
    assert a[0]["divergence"]["shared_in_order"] >= 2


def test_sequence_model_absorption_sums_to_one():
    keys = tuple(CATEGORIES["conflict"]["outcomes"])
    m = history.sequence_model("conflict", keys)
    d = m.absorption(["provocation", "ultimatum"])
    assert abs(sum(d.values()) - 1) < 1e-6
    nd = m.next_distribution(["provocation"])
    assert abs(sum(nd.values()) - 1) < 1e-6
