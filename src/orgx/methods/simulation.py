"""Seeded Monte Carlo simulation with triangular input distributions."""

from __future__ import annotations

import random
import statistics
from collections.abc import Callable, Mapping

from pydantic import model_validator

from orgx.domain.base import OrgXModel


class Triangular(OrgXModel):
    """A triangular distribution given by minimum, mode and maximum."""

    low: float
    mode: float
    high: float

    @model_validator(mode="after")
    def _ordered(self) -> Triangular:
        if not self.low <= self.mode <= self.high or self.low == self.high:
            raise ValueError("Require low <= mode <= high and low < high.")
        return self


class SimulationResult(OrgXModel):
    """Summary statistics of simulated outcomes."""

    runs: int
    seed: int
    mean: float
    stdev: float
    p05: float
    p50: float
    p95: float
    prob_below_zero: float


def monte_carlo(
    model: Callable[[Mapping[str, float]], float],
    inputs: Mapping[str, Triangular],
    runs: int = 10_000,
    seed: int = 0,
) -> SimulationResult:
    """Simulate ``model`` over independent triangular ``inputs``; deterministic for a seed."""
    if runs < 100:
        raise ValueError("Use at least 100 runs.")
    rng = random.Random(seed)
    names = sorted(inputs)
    outcomes = []
    for _ in range(runs):
        draw = {n: rng.triangular(inputs[n].low, inputs[n].high, inputs[n].mode) for n in names}
        outcomes.append(float(model(draw)))
    outcomes.sort()

    def pct(q: float) -> float:
        return outcomes[min(len(outcomes) - 1, int(q * len(outcomes)))]

    return SimulationResult(
        runs=runs,
        seed=seed,
        mean=statistics.fmean(outcomes),
        stdev=statistics.pstdev(outcomes),
        p05=pct(0.05),
        p50=pct(0.50),
        p95=pct(0.95),
        prob_below_zero=sum(1 for x in outcomes if x < 0) / runs,
    )
