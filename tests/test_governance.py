from __future__ import annotations

from typing import Any

import pytest

from orgx.decision import TransitionError, transition
from orgx.domain import (
    Actor,
    ApprovalOutcome,
    ApprovalRecord,
    DecisionObject,
    DecisionStatus,
    Effect,
    ExecutionRecord,
    ExecutionStatus,
    Recommendation,
    Reversibility,
    RiskTier,
)
from orgx.governance import (
    ApprovalPolicy,
    AuditLog,
    AuthorisationError,
    RiskFactors,
    authorise_execution,
    classify_risk_tier,
    derive_approval_requirements,
    record_approval,
    unmet_requirements,
)

from conftest import T0


def _with(decision: DecisionObject, **changes: Any) -> DecisionObject:
    return DecisionObject.model_validate({**decision.model_dump(), **changes})


@pytest.mark.parametrize(
    ("factors", "tier"),
    [
        (RiskFactors(), RiskTier.LOW),
        (RiskFactors(financial_exposure=20_000), RiskTier.MEDIUM),
        (RiskFactors(financial_exposure=300_000), RiskTier.HIGH),
        (RiskFactors(reversibility=Reversibility.COSTLY_TO_REVERSE), RiskTier.MEDIUM),
        (RiskFactors(reversibility=Reversibility.IRREVERSIBLE), RiskTier.HIGH),
        (RiskFactors(external_side_effects=True), RiskTier.MEDIUM),
        (RiskFactors(regulated_domain=True), RiskTier.HIGH),
        (RiskFactors(affects_individuals_rights=True), RiskTier.HIGH),
        (RiskFactors(affects_safety=True, financial_exposure=1), RiskTier.CRITICAL),
    ],
)
def test_classify_risk_tier(factors: RiskFactors, tier: RiskTier) -> None:
    assessment = classify_risk_tier(factors)
    assert assessment.tier is tier
    assert assessment.reasons


def _recommended(base: DecisionObject, agent: Actor, tier: RiskTier) -> DecisionObject:
    rec = Recommendation(
        recommendation_id="rec-1",
        option_id="opt-a",
        rationale="r",
        authored_by=agent,
        authored_at=T0,
    )
    planned = ExecutionRecord(
        execution_id="ex-1",
        action="Notify suppliers",
        effect=Effect.EXTERNAL,
        actor=agent,
        capability="email.send",
        status=ExecutionStatus.PLANNED,
    )
    d = _with(base, recommendations=(rec,), executions=(planned,), risk_tier=tier)
    return _with(d, approval_requirements=derive_approval_requirements(d))


def test_policy_requirements_by_tier(base_decision: DecisionObject, agent: Actor) -> None:
    low = _recommended(base_decision, agent, RiskTier.LOW)
    assert {(r.subject_id, r.required_role) for r in low.approval_requirements} == {
        ("rec-1", "decision_owner"),
        ("ex-1", "system_owner"),
    }
    critical = _recommended(base_decision, agent, RiskTier.CRITICAL)
    roles = {r.required_role for r in critical.approval_requirements if r.subject_id == "rec-1"}
    assert roles == {"decision_owner", "risk_officer", "executive_sponsor"}
    with pytest.raises(ValueError, match="risk tier"):
        derive_approval_requirements(base_decision)
    empty = ApprovalPolicy(roles_by_tier={t: () for t in RiskTier})
    with pytest.raises(ValueError, match="at least one"):
        derive_approval_requirements(low, empty)


def test_record_approval_checks_role(
    base_decision: DecisionObject, agent: Actor, human: Actor, risk_officer: Actor
) -> None:
    d = _recommended(base_decision, agent, RiskTier.HIGH)
    wrong = ApprovalRecord(
        approval_id="ap-1",
        subject_id="rec-1",
        requirement_id="req-rec-1-risk_officer",
        outcome=ApprovalOutcome.GRANTED,
        approver=human,
        decided_at=T0,
    )
    with pytest.raises(AuthorisationError):
        record_approval(d, wrong)
    with pytest.raises(ValueError, match="Unknown approval requirement"):
        record_approval(d, wrong.model_copy(update={"requirement_id": "req-x"}))
    with pytest.raises(ValueError, match="subject"):
        record_approval(
            d, wrong.model_copy(update={"subject_id": "ex-1", "approver": risk_officer})
        )
    ok = record_approval(d, wrong.model_copy(update={"approver": risk_officer}))
    assert ok.revision == d.revision + 1
    assert [r.required_role for r in unmet_requirements(ok) if r.subject_id == "rec-1"] == [
        "decision_owner"
    ]


def test_authorise_execution(base_decision: DecisionObject, agent: Actor, human: Actor) -> None:
    d = _recommended(base_decision, agent, RiskTier.LOW)
    planned = d.executions[0]
    with pytest.raises(AuthorisationError, match="No approval"):
        authorise_execution(d, planned)
    read = planned.model_copy(update={"effect": Effect.READ})
    authorise_execution(d, read)
    deny = ApprovalRecord(
        approval_id="ap-x",
        subject_id="ex-1",
        outcome=ApprovalOutcome.DENIED,
        approver=human,
        decided_at=T0,
    )
    d2 = record_approval(d, deny)
    with pytest.raises(AuthorisationError, match="not granted"):
        authorise_execution(d2, planned.model_copy(update={"authorised_by_approval_id": "ap-x"}))
    grant_other = deny.model_copy(
        update={"approval_id": "ap-y", "subject_id": "rec-1", "outcome": ApprovalOutcome.GRANTED}
    )
    d3 = record_approval(d2, grant_other)
    with pytest.raises(AuthorisationError, match="does not cover"):
        authorise_execution(d3, planned.model_copy(update={"authorised_by_approval_id": "ap-y"}))
    grant = deny.model_copy(update={"approval_id": "ap-z", "outcome": ApprovalOutcome.GRANTED})
    d4 = record_approval(d3, grant)
    authorise_execution(d4, planned.model_copy(update={"authorised_by_approval_id": "ap-z"}))


def test_audit_log_detects_tampering(human: Actor) -> None:
    log = AuditLog()
    assert log.verify() and log.head == "0" * 64
    log.append(human, "approval.granted", "rec-1", {"note": "ok"})
    log.append(human, "decision.transition", "dec-1")
    assert log.verify()
    entries = list(log.entries)
    tampered = entries[0].model_copy(update={"payload": {"note": "changed"}})
    assert not AuditLog.verify_entries([tampered, entries[1]])
    assert not AuditLog.verify_entries([entries[1]])
    assert not AuditLog.verify_entries([entries[1], entries[0]])


def test_lifecycle_guards(
    base_decision: DecisionObject, agent: Actor, human: Actor, risk_officer: Actor
) -> None:
    no_obj = _with(
        base_decision,
        objectives=(),
        criteria=tuple(c.model_copy(update={"objective_id": None}) for c in base_decision.criteria),
    )
    with pytest.raises(TransitionError, match="objectives"):
        transition(no_obj, DecisionStatus.FRAMED, human)
    with pytest.raises(TransitionError, match="not allowed"):
        transition(base_decision, DecisionStatus.APPROVED, human)
    framed = transition(base_decision, DecisionStatus.FRAMED, human, "scoped")
    assert framed.history[-1].from_status is DecisionStatus.DRAFT
    with pytest.raises(TransitionError, match="method"):
        transition(framed, DecisionStatus.ANALYSED, human)
    d = _recommended(base_decision, agent, RiskTier.HIGH)
    d = _with(d, status=DecisionStatus.ANALYSED)
    rec = transition(d, DecisionStatus.RECOMMENDED, agent)
    with pytest.raises(TransitionError, match="Unmet approval"):
        transition(rec, DecisionStatus.APPROVED, human)
    with pytest.raises(TransitionError, match="denial"):
        transition(rec, DecisionStatus.REJECTED, human)
    for approver in (human, risk_officer):
        rec = record_approval(
            rec,
            ApprovalRecord(
                approval_id=f"ap-{approver.role}",
                subject_id="rec-1",
                requirement_id=f"req-rec-1-{approver.role}",
                outcome=ApprovalOutcome.GRANTED,
                approver=approver,
                decided_at=T0,
            ),
        )
    approved = transition(rec, DecisionStatus.APPROVED, human)
    assert approved.status is DecisionStatus.APPROVED
    assert transition(approved, DecisionStatus.EVALUATED, human).status is DecisionStatus.EVALUATED
    no_reqs = _with(rec, approval_requirements=(), approvals=())
    with pytest.raises(TransitionError, match="Derive approval"):
        transition(no_reqs, DecisionStatus.APPROVED, human)
    with pytest.raises(TransitionError, match="recommendation"):
        transition(
            _with(no_reqs, recommendations=(), approvals=(), status="analysed", executions=()),
            DecisionStatus.RECOMMENDED,
            human,
        )
