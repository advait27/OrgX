r"""Decision lifecycle state machine.

Allowed transitions::

    draft -> framed -> analysed -> recommended -> approved -> executing -> executed
                                              \-> rejected      \-> evaluated
    any non-terminal -> withdrawn;  executed -> evaluated;  approved -> evaluated

Guards (checked in addition to the Decision Object's own invariants):

* ``framed`` requires at least one objective.
* ``analysed`` requires a method selection and at least one analysis.
* ``recommended`` requires at least one recommendation.
* ``approved`` requires every approval requirement on a recommendation to be met by a
  human holding the role. Approvals for individual side-effecting actions are checked
  separately, before each action, by :func:`orgx.governance.authorise_execution`.
* ``rejected`` requires a denied approval.
"""

from __future__ import annotations

from orgx.domain.actors import Actor
from orgx.domain.base import utc_now
from orgx.domain.decision import (
    ApprovalOutcome,
    DecisionObject,
    DecisionStatus,
    LifecycleEvent,
)
from orgx.governance.policy import unmet_requirements

S = DecisionStatus

TRANSITIONS: dict[DecisionStatus, frozenset[DecisionStatus]] = {
    S.DRAFT: frozenset({S.FRAMED, S.WITHDRAWN}),
    S.FRAMED: frozenset({S.ANALYSED, S.WITHDRAWN}),
    S.ANALYSED: frozenset({S.RECOMMENDED, S.FRAMED, S.WITHDRAWN}),
    S.RECOMMENDED: frozenset({S.APPROVED, S.REJECTED, S.ANALYSED, S.WITHDRAWN}),
    S.APPROVED: frozenset({S.EXECUTING, S.EVALUATED, S.WITHDRAWN}),
    S.REJECTED: frozenset({S.ANALYSED, S.WITHDRAWN}),
    S.EXECUTING: frozenset({S.EXECUTED, S.WITHDRAWN}),
    S.EXECUTED: frozenset({S.EVALUATED}),
    S.EVALUATED: frozenset(),
    S.WITHDRAWN: frozenset(),
}


class TransitionError(ValueError):
    """Raised for a disallowed or unguarded transition."""


def _guard(decision: DecisionObject, target: DecisionStatus) -> None:
    if target is S.FRAMED and not decision.objectives:
        raise TransitionError("Cannot frame a decision without objectives.")
    if target is S.ANALYSED and (decision.method is None or not decision.analyses):
        raise TransitionError("Analysis requires a method selection and at least one analysis.")
    if target is S.RECOMMENDED and not decision.recommendations:
        raise TransitionError("No recommendation has been made.")
    if target is S.APPROVED:
        rec_ids = {r.recommendation_id for r in decision.recommendations}
        if not any(r.subject_id in rec_ids for r in decision.approval_requirements):
            raise TransitionError("Derive approval requirements before approving.")
        unmet = [r for r in unmet_requirements(decision) if r.subject_id in rec_ids]
        if unmet:
            roles = ", ".join(sorted({r.required_role for r in unmet}))
            raise TransitionError(f"Unmet approval requirements (roles: {roles}).")
    if target is S.REJECTED and not any(
        a.outcome is ApprovalOutcome.DENIED for a in decision.approvals
    ):
        raise TransitionError("Rejection requires a recorded denial.")


def transition(
    decision: DecisionObject, target: DecisionStatus, actor: Actor, reason: str = ""
) -> DecisionObject:
    """Return a new revision of ``decision`` in status ``target``.

    Raises:
        TransitionError: if the transition is not allowed or a guard fails.
    """
    if target not in TRANSITIONS[decision.status]:
        raise TransitionError(f"Transition {decision.status.value} -> {target.value} not allowed.")
    _guard(decision, target)
    event = LifecycleEvent(
        from_status=decision.status, to_status=target, actor=actor, at=utc_now(), reason=reason
    )
    return DecisionObject.model_validate(
        {
            **decision.model_dump(),
            "status": target,
            "revision": decision.revision + 1,
            "history": (*decision.history, event),
        }
    )
