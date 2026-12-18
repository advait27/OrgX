"""Weighted-sum multi-criteria decision analysis (MCDA).

Scores are min-max normalised per criterion to [0, 1] (respecting direction), multiplied
by normalised weights and summed. When all options share a value on a criterion, that
criterion contributes 0 to every option (it cannot discriminate).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import Field

from orgx.domain.base import OrgXModel
from orgx.domain.context import Direction
from orgx.domain.decision import Criterion, Option


class MCDAResult(OrgXModel):
    """Result of a weighted-sum analysis."""

    ranking: tuple[str, ...] = Field(description="Option ids, best first.")
    totals: dict[str, float]
    contributions: dict[str, dict[str, float]]
    normalised_weights: dict[str, float]
    excluded_options: dict[str, str] = Field(default_factory=dict)


def score_matrix(options: Sequence[Option]) -> dict[str, dict[str, float]]:
    """Return ``{option_id: {criterion_id: value}}`` from options' recorded scores."""
    return {o.option_id: {s.criterion_id: s.value for s in o.scores} for o in options}


def weighted_sum(
    criteria: Sequence[Criterion],
    matrix: Mapping[str, Mapping[str, float]],
    weights: Mapping[str, float] | None = None,
    excluded: Mapping[str, str] | None = None,
) -> MCDAResult:
    """Rank options by weighted sum of normalised scores.

    Args:
        criteria: criteria with direction and default weights.
        matrix: ``{option_id: {criterion_id: value}}``; every option must score every
            criterion.
        weights: optional override of criterion weights (used by sensitivity analysis).
        excluded: ``{option_id: reason}`` for options removed before ranking, for example
            because they violate a hard constraint.

    Raises:
        ValueError: if fewer than one eligible option remains, a score is missing, or the
            weights do not sum to a positive value.
    """
    excluded = dict(excluded or {})
    eligible = [o for o in matrix if o not in excluded]
    if not eligible:
        raise ValueError("No eligible options to rank.")
    if not criteria:
        raise ValueError("At least one criterion is required.")
    raw_weights = {c.criterion_id: (weights or {}).get(c.criterion_id, c.weight) for c in criteria}
    if any(w < 0 for w in raw_weights.values()):
        raise ValueError("Weights must be non-negative.")
    total_weight = sum(raw_weights.values())
    if total_weight <= 0:
        raise ValueError("Weights must sum to a positive value.")
    norm_w = {k: v / total_weight for k, v in raw_weights.items()}

    for option_id in eligible:
        missing = [c.criterion_id for c in criteria if c.criterion_id not in matrix[option_id]]
        if missing:
            raise ValueError(f"Option '{option_id}' is missing scores for {missing}")

    contributions: dict[str, dict[str, float]] = {o: {} for o in eligible}
    for c in criteria:
        values = [matrix[o][c.criterion_id] for o in eligible]
        lo, hi = min(values), max(values)
        for o in eligible:
            v = matrix[o][c.criterion_id]
            if hi == lo:
                normalised = 0.0
            elif c.direction is Direction.MAXIMISE:
                normalised = (v - lo) / (hi - lo)
            else:
                normalised = (hi - v) / (hi - lo)
            contributions[o][c.criterion_id] = round(normalised * norm_w[c.criterion_id], 12)
    totals = {o: round(sum(contributions[o].values()), 12) for o in eligible}
    ranking = tuple(sorted(eligible, key=lambda o: (-totals[o], o)))
    return MCDAResult(
        ranking=ranking,
        totals=totals,
        contributions=contributions,
        normalised_weights=norm_w,
        excluded_options=excluded,
    )
