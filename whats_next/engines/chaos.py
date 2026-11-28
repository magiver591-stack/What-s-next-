"""Chaos Index (Phase 1 stub).

Patterns -> Pressure -> Drift -> Divergence.

Measures how sensitive the top prediction is to small changes: each KNOWN
trait and resource is nudged up and down by PERTURBATION and we count how
often the top-ranked action flips. Unknown values are not perturbed (they are
not invented). The index blends that flip rate with the time horizon.

Phase 2 replaces this with full alternate-timeline generation.
"""

from __future__ import annotations

from typing import Callable

from ..schemas import Character, ChaosReport
from .scenario import ScenarioContext, horizon_position

PERTURBATION = 0.15
# Smoothing: a sparse profile gives few tests, so we shrink the measured flip
# rate toward 0.5 ("unknown sensitivity") with this many pseudo-tests.
PRIOR_TESTS = 4
PRIOR_FLIP_RATE = 0.5


def stage_for(index: float) -> str:
    if index < 0.25:
        return "Patterns"
    if index < 0.5:
        return "Pressure"
    if index < 0.75:
        return "Drift"
    return "Divergence"


def compute(character: Character, ctx: ScenarioContext, score_all: Callable) -> ChaosReport:
    base_traits = character.traits.model_dump()
    base_res = character.resources.model_dump()
    kept, _ = score_all(character, ctx, base_traits, base_res)
    base_top = kept[0].template.key if kept else None

    trials = 0
    flips = 0
    sensitive: dict[str, int] = {}
    for kind, base in (("trait", base_traits), ("resource", base_res)):
        for name, value in base.items():
            if value is None:
                continue
            for delta in (-PERTURBATION, PERTURBATION):
                nudged = dict(base)
                nudged[name] = min(1.0, max(0.0, value + delta))
                if kind == "trait":
                    k2, _ = score_all(character, ctx, nudged, base_res)
                else:
                    k2, _ = score_all(character, ctx, base_traits, nudged)
                trials += 1
                top = k2[0].template.key if k2 else None
                if top != base_top:
                    flips += 1
                    sensitive[f"{kind}:{name}"] = sensitive.get(f"{kind}:{name}", 0) + 1

    # Sparse profiles cannot prove stability: smooth toward 0.5.
    flip_rate = (flips + PRIOR_FLIP_RATE * PRIOR_TESTS) / (trials + PRIOR_TESTS)
    horizon_component = horizon_position(ctx.scenario.horizon)
    index = round(0.6 * flip_rate + 0.4 * horizon_component, 3)
    stage = stage_for(index)
    note = (
        "No known traits or resources to test; sensitivity unmeasured (assumed 0.5)."
        if not trials
        else f"Top prediction flipped in {flips} of {trials} small-change tests"
        + (" (few known values, so this is shrunk toward 0.5)." if trials < 10 else ".")
    )
    return ChaosReport(
        index=index,
        stage=stage,  # type: ignore[arg-type]
        flip_rate=round(flip_rate, 3),
        horizon_component=round(horizon_component, 3),
        sensitive_to=sorted(sensitive, key=lambda k: -sensitive[k]),
        note=note,
    )
