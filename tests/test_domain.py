from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from orgx.domain import (
    Actor,
    AnalysisResult,
    ApprovalOutcome,
    ApprovalRecord,
    Claim,
    ClaimKind,
    DecisionObject,
    DecisionStatus,
    Effect,
    ExecutionMode,
    ExecutionRecord,
    ExecutionStatus,
    Recommendation,
)

from conftest import T0, make_evidence


def _with(decision: DecisionObject, **changes: Any) -> DecisionObject:
    return DecisionObject.model_validate({**decision.model_dump(), **changes})


def test_models_are_immutable(base_decision: DecisionObject) -> None:
    with pytest.raises(ValidationError):
        base_decision.status = DecisionStatus.APPROVED  # type: ignore[misc]


def test_rejects_unknown_fields(base_decision: DecisionObject) -> None:
    with pytest.raises(ValidationError):
        DecisionObject.model_validate({**base_decision.model_dump(), "surprise": 1})


def test_rejects_dangling_reference(base_decision: DecisionObject) -> None:
    claim = Claim(
        claim_id="cl-1",
        statement="Cost is 10",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("ev-missing",),
    )
    with pytest.raises(ValidationError, match="unknown id 'ev-missing'"):
        _with(base_decision, claims=(claim,))


def test_rejects_duplicate_ids(base_decision: DecisionObject, system: Actor) -> None:
    with pytest.raises(ValidationError, match="duplicate evidence id"):
        _with(
            base_decision, evidence=(make_evidence("ev-1", system), make_evidence("ev-1", system))
        )


def test_approval_requires_human(agent: Actor) -> None:
    with pytest.raises(ValidationError, match="human"):
        ApprovalRecord(
            approval_id="ap-1",
            subject_id="rec-1",
            outcome=ApprovalOutcome.GRANTED,
            approver=agent,
            decided_at=T0,
        )


def test_proposed_analysis_cannot_have_outputs() -> None:
    with pytest.raises(ValidationError, match="proposed"):
        AnalysisResult(
            analysis_id="an-1",
            method_id="m",
            mode=ExecutionMode.PROPOSED,
            summary="s",
            outputs={"x": 1},
        )


def test_computed_analysis_requires_provenance() -> None:
    with pytest.raises(ValidationError, match="computed"):
        AnalysisResult(analysis_id="an-1", method_id="m", mode=ExecutionMode.COMPUTED, summary="s")


def test_status_approved_requires_granted_human_approval(
    base_decision: DecisionObject, agent: Actor, human: Actor
) -> None:
    rec = Recommendation(
        recommendation_id="rec-1",
        option_id="opt-a",
        rationale="cheaper",
        authored_by=agent,
        authored_at=T0,
    )
    with pytest.raises(ValidationError, match="requires a granted human approval"):
        _with(base_decision, recommendations=(rec,), status=DecisionStatus.APPROVED)
    approval = ApprovalRecord(
        approval_id="ap-1",
        subject_id="rec-1",
        outcome=ApprovalOutcome.GRANTED,
        approver=human,
        decided_at=T0,
    )
    approved = _with(
        base_decision, recommendations=(rec,), approvals=(approval,), status="approved"
    )
    assert approved.status is DecisionStatus.APPROVED


def test_side_effecting_execution_needs_granted_approval(
    base_decision: DecisionObject, agent: Actor, human: Actor
) -> None:
    run = ExecutionRecord(
        execution_id="ex-1",
        action="Create ticket",
        effect=Effect.WRITE,
        actor=agent,
        capability="ticketing.create",
        status=ExecutionStatus.SUCCEEDED,
    )
    with pytest.raises(ValidationError, match="no granted approval"):
        _with(base_decision, executions=(run,))
    planned = run.model_copy(update={"status": ExecutionStatus.PLANNED})
    assert _with(base_decision, executions=(planned,)).executions[0].status == "planned"
    denied = ApprovalRecord(
        approval_id="ap-1",
        subject_id="ex-1",
        outcome=ApprovalOutcome.DENIED,
        approver=human,
        decided_at=T0,
    )
    authorised = run.model_copy(update={"authorised_by_approval_id": "ap-1"})
    with pytest.raises(ValidationError, match="no granted approval"):
        _with(base_decision, executions=(authorised,), approvals=(denied,))
    granted = denied.model_copy(update={"outcome": ApprovalOutcome.GRANTED})
    ok = _with(base_decision, executions=(authorised,), approvals=(granted,))
    assert ok.executions[0].authorised_by_approval_id == "ap-1"


def test_read_execution_needs_no_approval(base_decision: DecisionObject, agent: Actor) -> None:
    run = ExecutionRecord(
        execution_id="ex-1",
        action="Query",
        effect=Effect.READ,
        actor=agent,
        capability="warehouse.read",
        status=ExecutionStatus.SUCCEEDED,
    )
    assert _with(base_decision, executions=(run,)).executions


def test_json_round_trip(base_decision: DecisionObject) -> None:
    restored = DecisionObject.model_validate_json(base_decision.model_dump_json())
    assert restored == base_decision
