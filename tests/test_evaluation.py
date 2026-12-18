from __future__ import annotations

from datetime import timedelta
from typing import Any

from orgx.domain import Actor, DecisionObject, Direction, OutcomeObservation, SuccessCriterion
from orgx.evaluation import assess_outcomes

from conftest import T0, make_evidence


def _with(decision: DecisionObject, **changes: Any) -> DecisionObject:
    return DecisionObject.model_validate({**decision.model_dump(), **changes})


def test_assess_outcomes(base_decision: DecisionObject, system: Actor) -> None:
    scs = (
        SuccessCriterion(
            criterion_id="sc-1",
            objective_id="obj-1",
            metric="Cost",
            direction=Direction.MINIMISE,
            baseline=100,
            target=80,
            measurement_method="ledger",
        ),
        SuccessCriterion(
            criterion_id="sc-2",
            objective_id="obj-1",
            metric="NPS",
            direction=Direction.MAXIMISE,
            target=50,
            measurement_method="survey",
        ),
    )
    obs = (
        OutcomeObservation(
            observation_id="o-2",
            success_criterion_id="sc-1",
            value=78,
            observed_at=T0 + timedelta(days=2),
            evidence_id="ev-o",
        ),
        OutcomeObservation(
            observation_id="o-1",
            success_criterion_id="sc-1",
            value=90,
            observed_at=T0 + timedelta(days=1),
            evidence_id="ev-o",
        ),
    )
    d = _with(
        base_decision,
        success_criteria=scs,
        outcomes=obs,
        evidence=(*base_decision.evidence, make_evidence("ev-o", system)),
    )
    first, second = assess_outcomes(d)
    assert first.latest_value == 78 and first.target_met is True
    assert first.change_from_baseline == -22 and first.observations == 2
    assert second.target_met is None and second.latest_value is None
