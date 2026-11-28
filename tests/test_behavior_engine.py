from whats_next.engines.behavior import predict_for_character, score_all, softmax
from whats_next.engines.scenario import build_context
from whats_next.schemas import CustomAction, Environment, Horizon, ScenarioIn

INSULT = "Her manager publicly insults her work and says she can't handle the new contract"


def scenario(**kw):
    base = dict(description=INSULT, character_ids=[1], horizon=Horizon.next_minute)
    base.update(kw)
    return ScenarioIn(**base)


def run(character, **kw):
    s = scenario(**kw)
    return predict_for_character(character, build_context(s, [character]))


def test_probabilities_sum_to_one_with_unforeseen(nova):
    p = run(nova)
    total = sum(r.probability for r in p.ranked) + p.unforeseen_probability
    assert abs(total - 1.0) < 0.01
    assert p.ranked == sorted(p.ranked, key=lambda r: -r.probability)


def test_same_situation_different_people(nova, theo):
    a, b = run(nova), run(theo)
    assert a.ranked[0].key != b.ranked[0].key
    assert a.ranked[0].key in {"confront", "impulsive_move", "emotional_outburst"}
    assert b.ranked[0].key in {"plan_carefully", "keep_routine", "seek_support"}


def test_every_prediction_is_explained(nova):
    for r in run(nova).ranked:
        assert r.explanation.startswith("#")
        assert abs(sum(f.contribution for f in r.factors) - r.score) < 0.01


def test_trigger_raises_reactive_action(nova):
    p = run(nova)
    confront = next(r for r in p.ranked if r.key == "confront")
    assert any(f.factor == "motivation:trigger" for f in confront.factors)


def test_impossible_actions_removed(make_character):
    c = make_character(resources={"money": 0.05})
    s = scenario(environment=Environment(constraints=["no_transport", "alone", "no_communication"]))
    kept, removed = score_all(c, build_context(s, [c]))
    removed_keys = {r["key"] for r in removed}
    assert {"spend_to_solve", "go_somewhere", "seek_support", "confront"} <= removed_keys
    assert not removed_keys & {k.template.key for k in kept}


def test_unknown_resource_does_not_remove(blank):
    kept, removed = score_all(blank, build_context(scenario(), [blank]))
    assert "spend_to_solve" in {k.template.key for k in kept}


def test_longer_horizon_widens_uncertainty(nova):
    short = run(nova, horizon=Horizon.next_minute)
    long = run(nova, horizon=Horizon.long_term)
    assert long.unforeseen_probability > short.unforeseen_probability
    assert long.ranked[0].probability < short.ranked[0].probability
    assert long.chaos.index >= short.chaos.index


def test_sparse_profile_reports_missing_and_low_confidence(blank):
    p = run(blank)
    assert p.confidence == "low"
    assert any("unknown" in m for m in p.missing_information)
    assert any("no habits" in m for m in p.missing_information)
    # no trait evidence: no trait factors can appear
    assert not any(f.factor.startswith("trait:") for r in p.ranked for f in r.factors)


def test_custom_actions_are_scored(nova):
    p = run(nova, custom_actions=[CustomAction(label="Confront the manager and demand respect", tags=["confront"])])
    custom = next(r for r in p.ranked if r.key == "custom_1")
    assert any(f.factor == "situation_cue" for f in custom.factors)


def test_history_only_used_when_connected(nova):
    from whats_next.schemas import OutcomeMemory

    nova.outcome_history = [OutcomeMemory(prediction_id=1, action_key="seek_support", horizon="next_minute", recorded_at="t")] * 3
    off = run(nova)
    on = run(nova, connect_history=True)
    get = lambda p: next(r for r in p.ranked if r.key == "seek_support")
    assert not any(f.factor == "confirmed_history" for f in get(off).factors)
    assert any(f.factor == "confirmed_history" for f in get(on).factors)
    assert get(on).score > get(off).score


def test_softmax_temperature():
    sharp = softmax([2.0, 1.0, 0.0], 0.5)
    flat = softmax([2.0, 1.0, 0.0], 2.0)
    assert abs(sum(sharp) - 1) < 1e-9 and sharp[0] > flat[0]
    assert softmax([], 1.0) == []
