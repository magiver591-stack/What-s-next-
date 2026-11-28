import pytest

from whats_next.engines.accuracy import AccuracyLab, brier, uniform_brier
from whats_next.engines.behavior import predict_for_character
from whats_next.engines.scenario import build_context
from whats_next.schemas import OutcomeIn, ScenarioIn


def test_brier_math():
    assert brier({"a": 1.0, "b": 0.0}, "a") == 0.0
    assert brier({"a": 0.0, "b": 1.0}, "a") == 2.0
    assert brier({"a": 0.5, "b": 0.5}, "a") == 0.5
    assert uniform_brier(2) == 0.5
    assert uniform_brier(4) == 0.75


def _save(db, character):
    s = ScenarioIn(description="He is offered a risky investment by a stranger", character_ids=[character.id], save=True)
    p = predict_for_character(character, build_context(s, [character]))
    lab = AccuracyLab(db)
    _, ids = lab.save(s, [p], {character.id: character.model_dump(mode="json")})
    return lab, ids[character.id], p


def test_save_and_score_hit(db, theo):
    lab, pid, p = _save(db, theo)
    saved = lab.get(pid)
    assert saved["engine_version"] and saved["horizon"] == "next_hour"
    assert saved["input_snapshot"]["character"]["name"] == "Theo Marsh"
    res = lab.record_outcome(pid, OutcomeIn(actual_key=p.ranked[0].key, overlooked=["sister's advice"]))
    o = res["outcome"]
    assert o["top1_hit"] is True
    assert o["brier"] < o["baseline_brier"]  # confident and right beats chance
    assert o["overlooked"] == ["sister's advice"]


def test_miss_and_stats(db, theo):
    lab, pid, p = _save(db, theo)
    lab.record_outcome(pid, OutcomeIn(actual_key="unforeseen"))
    stats = lab.stats()
    assert stats["resolved"] == 1 and stats["top1_accuracy"] == 0.0
    assert stats["by_engine_version"]
    assert "Too few" in stats["note"]


def test_outcome_validation(db, theo):
    lab, pid, _ = _save(db, theo)
    with pytest.raises(ValueError):
        lab.record_outcome(pid, OutcomeIn(actual_key="teleport"))
    with pytest.raises(KeyError):
        lab.record_outcome(999, OutcomeIn(actual_key="unforeseen"))
    lab.record_outcome(pid, OutcomeIn(actual_key="unforeseen"))
    with pytest.raises(FileExistsError):
        lab.record_outcome(pid, OutcomeIn(actual_key="unforeseen"))


def test_empty_stats(db):
    s = AccuracyLab(db).stats()
    assert s["resolved"] == 0 and s["skill_vs_uniform"] is None
