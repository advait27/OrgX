from __future__ import annotations

from datetime import datetime, timezone

import pytest

from orgx.domain import (
    KPI,
    Actor,
    ActorKind,
    Criterion,
    CriterionScore,
    DecisionObject,
    Direction,
    EvidenceKind,
    EvidenceRecord,
    Objective,
    Option,
    Organisation,
    ProblemStatement,
    ScoreBasis,
    SourceRef,
)

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def human() -> Actor:
    return Actor(actor_id="u-owner", kind=ActorKind.HUMAN, role="decision_owner")


@pytest.fixture
def risk_officer() -> Actor:
    return Actor(actor_id="u-risk", kind=ActorKind.HUMAN, role="risk_officer")


@pytest.fixture
def agent() -> Actor:
    return Actor(actor_id="a-1", kind=ActorKind.AGENT, role="decision_owner")


@pytest.fixture
def system() -> Actor:
    return Actor(actor_id="s-1", kind=ActorKind.SYSTEM, role="runtime")


def make_evidence(evidence_id: str, system: Actor, **kw: object) -> EvidenceRecord:
    data: dict[str, object] = {
        "evidence_id": evidence_id,
        "title": f"Evidence {evidence_id}",
        "kind": EvidenceKind.DATASET,
        "source": SourceRef(system="test", locator=f"test://{evidence_id}"),
        "registered_by": system,
        "registered_at": T0,
    }
    data.update(kw)
    return EvidenceRecord.model_validate(data)


@pytest.fixture
def base_decision(system: Actor) -> DecisionObject:
    return DecisionObject(
        decision_id="dec-1",
        created_at=T0,
        organisation=Organisation(organisation_id="org-1", name="Org"),
        problem=ProblemStatement(statement="Problem", decision_question="What to do?"),
        objectives=(
            Objective(
                objective_id="obj-1",
                statement="Reduce cost",
                kpi=KPI(kpi_id="k", name="Cost", unit="EUR", direction=Direction.MINIMISE),
                baseline=100,
                target=80,
            ),
        ),
        evidence=(make_evidence("ev-1", system),),
        criteria=(
            Criterion(criterion_id="c-cost", name="Cost", direction=Direction.MINIMISE, weight=1),
            Criterion(
                criterion_id="c-benefit", name="Benefit", direction=Direction.MAXIMISE, weight=1
            ),
        ),
        options=(
            Option(
                option_id="opt-a",
                title="A",
                scores=(
                    CriterionScore(
                        criterion_id="c-cost",
                        value=10,
                        basis=ScoreBasis.EVIDENCE,
                        evidence_ids=("ev-1",),
                    ),
                    CriterionScore(criterion_id="c-benefit", value=5, basis=ScoreBasis.ASSUMED),
                ),
            ),
            Option(
                option_id="opt-b",
                title="B",
                scores=(
                    CriterionScore(
                        criterion_id="c-cost",
                        value=20,
                        basis=ScoreBasis.EVIDENCE,
                        evidence_ids=("ev-1",),
                    ),
                    CriterionScore(
                        criterion_id="c-benefit", value=9, basis=ScoreBasis.EXPERT_JUDGEMENT
                    ),
                ),
            ),
        ),
    )
