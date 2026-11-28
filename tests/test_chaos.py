from whats_next.engines import chaos
from whats_next.engines.behavior import score_all
from whats_next.engines.scenario import build_context
from whats_next.schemas import Horizon, ScenarioIn


def ctx_for(c, horizon=Horizon.next_hour):
    return build_context(ScenarioIn(description="A sudden opportunity to invest in a friend's venture", character_ids=[c.id], horizon=horizon), [c])


def test_stage_labels():
    assert chaos.stage_for(0.1) == "Patterns"
    assert chaos.stage_for(0.3) == "Pressure"
    assert chaos.stage_for(0.6) == "Drift"
    assert chaos.stage_for(0.9) == "Divergence"


def test_index_bounded_and_grows_with_horizon(nova):
    a = chaos.compute(nova, ctx_for(nova, Horizon.next_minute), score_all)
    b = chaos.compute(nova, ctx_for(nova, Horizon.long_term), score_all)
    assert 0 <= a.index <= 1 and 0 <= b.index <= 1
    assert b.index > a.index


def test_sparse_profile_is_not_called_stable(blank, nova):
    sparse = chaos.compute(blank, ctx_for(blank), score_all)
    assert sparse.flip_rate == 0.5  # nothing to test: assumed unknown, not stable
    assert "unmeasured" in sparse.note


def test_balanced_character_is_sensitive(make_character):
    # Two traits pulling equally toward different actions: small nudges flip the top.
    c = make_character(impulsiveness=0.5, conscientiousness=0.5, risk_tolerance=0.5, creativity=0.5)
    r = chaos.compute(c, ctx_for(c), score_all)
    assert r.flip_rate > 0
