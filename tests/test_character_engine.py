import pytest
from pydantic import ValidationError

from whats_next.engines.character import CharacterRepository, completeness, unknown_fields
from whats_next.schemas import CharacterIn, Traits
from whats_next.seed import SAMPLES, seed


def test_unknown_traits_stay_null(db):
    repo = CharacterRepository(db)
    c = repo.create(CharacterIn(name="Sparse", traits=Traits(curiosity=0.6)))
    assert c.traits.curiosity == 0.6
    assert c.traits.risk_tolerance is None  # never invented
    assert c.resources.money is None
    assert "trait:risk_tolerance" in unknown_fields(c)
    assert 0 < c.completeness < 0.2


def test_crud_roundtrip(db):
    repo = CharacterRepository(db)
    c = repo.create(SAMPLES[0])
    assert repo.get(c.id).name == "Nova Reyes"
    updated = SAMPLES[0].model_copy(update={"name": "Nova R."})
    assert repo.update(c.id, updated).name == "Nova R."
    assert len(repo.list()) == 1
    assert repo.delete(c.id) is True
    assert repo.get(c.id) is None
    assert repo.delete(c.id) is False
    assert repo.update(999, updated) is None


def test_trait_range_validated():
    with pytest.raises(ValidationError):
        Traits(impulsiveness=1.5)
    with pytest.raises(ValidationError):
        Traits(impulsiveness=-0.1)
    with pytest.raises(ValidationError):
        Traits(made_up_trait=0.5)


def test_completeness_full_vs_empty():
    assert completeness(CharacterIn(name="x")) == 0.0
    assert completeness(SAMPLES[0]) == 1.0


def test_seed_is_fictional_and_idempotent(db):
    assert seed(db) == len(SAMPLES)
    assert seed(db) == 0
    assert all(s.kind == "fictional" for s in SAMPLES)
