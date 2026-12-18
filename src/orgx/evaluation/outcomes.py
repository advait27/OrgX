"""Compare observed outcomes with success criteria.

This is descriptive: it reports whether the latest observation meets the target and how
far it moved from the baseline. It does not attribute the change to the decision; causal
attribution needs a study design (see the causal-inference method, catalogued only).
"""

from __future__ import annotations

from orgx.domain.base import OrgXModel
from orgx.domain.context import Direction
from orgx.domain.decision import DecisionObject


class OutcomeAssessment(OrgXModel):
    """Attainment of one success criterion."""

    success_criterion_id: str
    metric: str
    baseline: float | None
    target: float
    latest_value: float | None
    observations: int
    target_met: bool | None
    change_from_baseline: float | None
    note: str


def assess_outcomes(decision: DecisionObject) -> tuple[OutcomeAssessment, ...]:
    """Return one assessment per success criterion, using the latest observation."""
    results = []
    for sc in decision.success_criteria:
        obs = sorted(
            (o for o in decision.outcomes if o.success_criterion_id == sc.criterion_id),
            key=lambda o: o.observed_at,
        )
        latest = obs[-1].value if obs else None
        if latest is None:
            met: bool | None = None
            note = "No outcome observed yet."
        else:
            met = latest <= sc.target if sc.direction is Direction.MINIMISE else latest >= sc.target
            note = "Descriptive comparison only; no causal attribution."
        change = latest - sc.baseline if latest is not None and sc.baseline is not None else None
        results.append(
            OutcomeAssessment(
                success_criterion_id=sc.criterion_id,
                metric=sc.metric,
                baseline=sc.baseline,
                target=sc.target,
                latest_value=latest,
                observations=len(obs),
                target_met=met,
                change_from_baseline=change,
                note=note,
            )
        )
    return tuple(results)
