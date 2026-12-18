"""One-at-a-time weight sensitivity analysis for weighted-sum MCDA."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from orgx.domain.base import OrgXModel
from orgx.domain.decision import Criterion
from orgx.methods.mcda import weighted_sum


class CriterionSensitivity(OrgXModel):
    """Range of a criterion's normalised weight over which the top option is unchanged."""

    criterion_id: str
    base_weight: float
    stable_min: float
    stable_max: float
    alternative_leaders: tuple[str, ...]


class SensitivityResult(OrgXModel):
    """Result of :func:`weight_sensitivity`."""

    base_leader: str
    criteria: tuple[CriterionSensitivity, ...]
    steps: int

    @property
    def robust(self) -> bool:
        """``True`` if no single-weight change across [0, 1] changes the leader."""
        return all(not c.alternative_leaders for c in self.criteria)


def weight_sensitivity(
    criteria: Sequence[Criterion],
    matrix: Mapping[str, Mapping[str, float]],
    excluded: Mapping[str, str] | None = None,
    steps: int = 100,
) -> SensitivityResult:
    """Sweep each criterion's normalised weight over [0, 1] in ``steps`` increments.

    When one weight is set to ``w``, the others are rescaled proportionally so all weights
    sum to 1. For each criterion, report the contiguous interval around the base weight in
    which the base leader stays first, and which other options lead elsewhere.
    """
    if steps < 2:
        raise ValueError("steps must be at least 2")
    base = weighted_sum(criteria, matrix, excluded=excluded)
    leader = base.ranking[0]
    results: list[CriterionSensitivity] = []
    for c in criteria:
        w0 = base.normalised_weights[c.criterion_id]
        others = {k: v for k, v in base.normalised_weights.items() if k != c.criterion_id}
        other_total = sum(others.values())
        grid = [i / steps for i in range(steps + 1)]
        leaders: list[str] = []
        for w in grid:
            if other_total == 0:
                trial = {c.criterion_id: 1.0}
            else:
                trial = {k: v / other_total * (1 - w) for k, v in others.items()}
                trial[c.criterion_id] = w
            if sum(trial.values()) <= 0:
                leaders.append(leader)
                continue
            leaders.append(
                weighted_sum(criteria, matrix, weights=trial, excluded=excluded).ranking[0]
            )
        idx = min(range(len(grid)), key=lambda i: abs(grid[i] - w0))
        lo = hi = idx
        while lo > 0 and leaders[lo - 1] == leader:
            lo -= 1
        while hi < len(grid) - 1 and leaders[hi + 1] == leader:
            hi += 1
        alternatives = tuple(sorted({x for x in leaders if x != leader}))
        results.append(
            CriterionSensitivity(
                criterion_id=c.criterion_id,
                base_weight=round(w0, 6),
                stable_min=grid[lo],
                stable_max=grid[hi],
                alternative_leaders=alternatives,
            )
        )
    return SensitivityResult(base_leader=leader, criteria=tuple(results), steps=steps)
