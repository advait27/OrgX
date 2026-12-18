"""Recording approvals and authorising executions on a decision object."""

from __future__ import annotations

from orgx.domain.decision import (
    ApprovalOutcome,
    ApprovalRecord,
    DecisionObject,
    Effect,
    ExecutionRecord,
)


class AuthorisationError(PermissionError):
    """Raised when an action is not authorised by a granted human approval."""


def record_approval(decision: DecisionObject, approval: ApprovalRecord) -> DecisionObject:
    """Return a new revision of ``decision`` with ``approval`` appended.

    The approver must be human (enforced by :class:`ApprovalRecord`) and, if the approval
    answers a requirement, must hold that requirement's role.
    """
    if approval.requirement_id is not None:
        req = next(
            (
                r
                for r in decision.approval_requirements
                if r.requirement_id == approval.requirement_id
            ),
            None,
        )
        if req is None:
            raise ValueError(f"Unknown approval requirement '{approval.requirement_id}'")
        if req.subject_id != approval.subject_id:
            raise ValueError("Approval subject does not match the requirement's subject.")
        if approval.approver.role != req.required_role:
            raise AuthorisationError(
                f"Approver role '{approval.approver.role}' does not satisfy "
                f"required role '{req.required_role}'"
            )
    return DecisionObject.model_validate(
        {
            **decision.model_dump(),
            "approvals": (*decision.approvals, approval),
            "revision": decision.revision + 1,
        }
    )


def authorise_execution(decision: DecisionObject, execution: ExecutionRecord) -> None:
    """Raise :class:`AuthorisationError` unless ``execution`` may proceed.

    Read-only actions are permitted. Any other effect needs a granted approval whose
    subject is the execution itself.
    """
    if execution.effect is Effect.READ:
        return
    ap_id = execution.authorised_by_approval_id
    approval = next((a for a in decision.approvals if a.approval_id == ap_id), None)
    if approval is None:
        raise AuthorisationError(f"No approval recorded for execution {execution.execution_id}")
    if approval.outcome is not ApprovalOutcome.GRANTED:
        raise AuthorisationError(f"Approval {approval.approval_id} was not granted")
    if approval.subject_id != execution.execution_id:
        raise AuthorisationError("Approval does not cover this execution.")
