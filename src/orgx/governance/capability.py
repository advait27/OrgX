"""Capability-state checks for executions (oversight "capability state").

An :class:`~orgx.domain.ExecutionRecord` may carry a
:class:`~orgx.domain.CapabilityState`: who held the capability, what it covered and when it
was valid. These checks compare an execution against that state:

* ``capability-state-missing`` (warning): a side-effecting execution records no state.
* ``capability-principal-mismatch`` (blocking): the actor is not the capability's principal.
* ``capability-out-of-scope`` (blocking): the resource matches no scope pattern.
* ``capability-resource-unspecified`` (warning): the capability is scoped, the action is
  side-effecting, and the execution names no resource, so scope cannot be checked.
* ``capability-not-yet-valid`` / ``capability-expired`` / ``capability-revoked``
  (blocking): the execution time falls outside the validity window.
* ``capability-time-unknown`` (warning): the window cannot be checked because the
  execution time is missing or not timezone-aware.
* ``capability-unbounded`` (info): an external or irreversible action relied on a
  capability with no expiry.

Delegation is not modelled: the principal must be the actor that executed. The checks are
structural; they cannot tell whether a capability *should* have been issued.
"""

from __future__ import annotations

from datetime import datetime
from fnmatch import fnmatchcase

from orgx.domain.base import OrgXModel
from orgx.domain.decision import DecisionObject, Effect, ExecutionRecord
from orgx.evidence.sufficiency import Severity


class CapabilityFinding(OrgXModel):
    """One capability-state issue found on an execution."""

    code: str
    severity: Severity
    subject_id: str
    message: str


def _aware(moment: datetime | None) -> bool:
    return moment is not None and moment.utcoffset() is not None


def check_execution_capability(
    execution: ExecutionRecord, at: datetime | None = None
) -> tuple[CapabilityFinding, ...]:
    """Return capability findings for one execution.

    Args:
        execution: the execution to check.
        at: the time to check validity at. Defaults to ``execution.started_at``; pass the
            current time to check an action that is about to start.
    """
    findings: list[CapabilityFinding] = []

    def add(code: str, severity: Severity, message: str) -> None:
        findings.append(
            CapabilityFinding(
                code=code, severity=severity, subject_id=execution.execution_id, message=message
            )
        )

    state = execution.capability_state
    side_effecting = execution.effect is not Effect.READ
    if state is None:
        if side_effecting:
            add(
                "capability-state-missing",
                Severity.WARNING,
                f"Side-effecting execution records no state for capability "
                f"'{execution.capability}'.",
            )
        return tuple(findings)

    if state.principal.actor_id != execution.actor.actor_id:
        add(
            "capability-principal-mismatch",
            Severity.BLOCKING,
            f"Executed by '{execution.actor.actor_id}' but the capability was issued to "
            f"'{state.principal.actor_id}'.",
        )
    if state.scope:
        if execution.resource:
            if not any(fnmatchcase(execution.resource, p) for p in state.scope):
                add(
                    "capability-out-of-scope",
                    Severity.BLOCKING,
                    f"Resource '{execution.resource}' is outside scope {', '.join(state.scope)}.",
                )
        elif side_effecting:
            add(
                "capability-resource-unspecified",
                Severity.WARNING,
                "Capability is scoped but the execution names no resource.",
            )

    moment = at if at is not None else execution.started_at
    windowed = any(t is not None for t in (state.valid_from, state.valid_until, state.revoked_at))
    if windowed and not _aware(moment):
        add(
            "capability-time-unknown",
            Severity.WARNING,
            "Execution time is missing or not timezone-aware; validity cannot be checked.",
        )
    elif moment is not None and windowed:
        if state.valid_from is not None and moment < state.valid_from:
            add(
                "capability-not-yet-valid",
                Severity.BLOCKING,
                f"Capability is valid from {state.valid_from.isoformat()}.",
            )
        if state.valid_until is not None and moment >= state.valid_until:
            add(
                "capability-expired",
                Severity.BLOCKING,
                f"Capability expired at {state.valid_until.isoformat()}.",
            )
        if state.revoked_at is not None and moment >= state.revoked_at:
            add(
                "capability-revoked",
                Severity.BLOCKING,
                f"Capability was revoked at {state.revoked_at.isoformat()}.",
            )
    if state.valid_until is None and execution.effect in (Effect.EXTERNAL, Effect.IRREVERSIBLE):
        add(
            "capability-unbounded",
            Severity.INFO,
            f"'{execution.effect.value}' action relied on a capability with no expiry.",
        )
    return tuple(findings)


def check_capabilities(decision: DecisionObject) -> tuple[CapabilityFinding, ...]:
    """Return capability findings for every execution recorded on ``decision``."""
    return tuple(f for ex in decision.executions for f in check_execution_capability(ex))
