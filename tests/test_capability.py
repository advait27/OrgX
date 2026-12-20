from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from pydantic import ValidationError

from orgx.domain import (
    Actor,
    ApprovalOutcome,
    ApprovalRecord,
    CapabilityState,
    DecisionObject,
    Effect,
    ExecutionRecord,
    ExecutionStatus,
)
from orgx.evidence import Severity
from orgx.governance import (
    AuthorisationError,
    authorise_execution,
    check_capabilities,
    check_execution_capability,
)
from orgx.workflows import render_markdown

from conftest import T0

LATER = T0 + timedelta(days=1)


def _state(principal: Actor, **kw: Any) -> CapabilityState:
    data: dict[str, Any] = {
        "capability": "ticketing.create",
        "principal": principal,
        "scope": ("project/OPS/*",),
        "valid_from": T0,
        "valid_until": T0 + timedelta(days=7),
    }
    data.update(kw)
    return CapabilityState.model_validate(data)


def _exec(actor: Actor, **kw: Any) -> ExecutionRecord:
    data: dict[str, Any] = {
        "execution_id": "ex-1",
        "action": "Create ticket",
        "effect": Effect.WRITE,
        "actor": actor,
        "capability": "ticketing.create",
        "status": ExecutionStatus.PLANNED,
        "resource": "project/OPS/42",
        "started_at": LATER,
    }
    data.update(kw)
    return ExecutionRecord.model_validate(data)


def _codes(ex: ExecutionRecord, at: datetime | None = None) -> list[tuple[str, Severity]]:
    return [(f.code, f.severity) for f in check_execution_capability(ex, at)]


def test_valid_capability_has_no_findings(agent: Actor) -> None:
    assert _codes(_exec(agent, capability_state=_state(agent))) == []


def test_state_must_name_the_same_capability(agent: Actor) -> None:
    with pytest.raises(ValidationError, match="does not match"):
        _exec(agent, capability_state=_state(agent, capability="ticketing.delete"))


def test_window_must_be_ordered_and_timezone_aware(agent: Actor) -> None:
    with pytest.raises(ValidationError, match="later than"):
        _state(agent, valid_until=T0)
    with pytest.raises(ValidationError, match="timezone"):
        _state(agent, valid_from=datetime(2026, 1, 1))


def test_missing_state_warns_only_for_side_effects(agent: Actor) -> None:
    assert _codes(_exec(agent)) == [("capability-state-missing", Severity.WARNING)]
    assert _codes(_exec(agent, effect=Effect.READ)) == []


def test_principal_mismatch_blocks(agent: Actor, system: Actor) -> None:
    ex = _exec(agent, capability_state=_state(system))
    assert _codes(ex) == [("capability-principal-mismatch", Severity.BLOCKING)]


def test_scope(agent: Actor) -> None:
    out = _exec(agent, resource="project/HR/1", capability_state=_state(agent))
    assert _codes(out) == [("capability-out-of-scope", Severity.BLOCKING)]
    unnamed = _exec(agent, resource="", capability_state=_state(agent))
    assert _codes(unnamed) == [("capability-resource-unspecified", Severity.WARNING)]
    read = _exec(agent, resource="", effect=Effect.READ, capability_state=_state(agent))
    assert _codes(read) == []
    unscoped = _exec(agent, resource="anything", capability_state=_state(agent, scope=()))
    assert _codes(unscoped) == []


def test_validity_window(agent: Actor) -> None:
    state = _state(agent, revoked_at=T0 + timedelta(days=2))
    early = _exec(agent, started_at=T0 - timedelta(hours=1), capability_state=state)
    assert _codes(early) == [("capability-not-yet-valid", Severity.BLOCKING)]
    revoked = _exec(agent, started_at=T0 + timedelta(days=3), capability_state=state)
    assert _codes(revoked) == [("capability-revoked", Severity.BLOCKING)]
    expired = _exec(agent, started_at=T0 + timedelta(days=8), capability_state=state)
    assert _codes(expired) == [
        ("capability-expired", Severity.BLOCKING),
        ("capability-revoked", Severity.BLOCKING),
    ]
    # ``at`` overrides the recorded start time (pre-flight check).
    ok = _exec(agent, capability_state=state)
    assert _codes(ok, at=T0 + timedelta(days=10))[0][0] == "capability-expired"


def test_unknown_time_and_unbounded(agent: Actor) -> None:
    naive = _exec(agent, started_at=datetime(2026, 1, 2), capability_state=_state(agent))
    assert _codes(naive) == [("capability-time-unknown", Severity.WARNING)]
    none = _exec(agent, started_at=None, capability_state=_state(agent))
    assert _codes(none) == [("capability-time-unknown", Severity.WARNING)]
    open_ended = _state(agent, valid_from=None, valid_until=None)
    ext = _exec(agent, effect=Effect.EXTERNAL, started_at=None, capability_state=open_ended)
    assert _codes(ext) == [("capability-unbounded", Severity.INFO)]


def _approved(base: DecisionObject, human: Actor, ex: ExecutionRecord) -> DecisionObject:
    approval = ApprovalRecord(
        approval_id="ap-1",
        subject_id=ex.execution_id,
        outcome=ApprovalOutcome.GRANTED,
        approver=human,
        decided_at=T0,
    )
    executed = ex.model_copy(
        update={"status": ExecutionStatus.SUCCEEDED, "authorised_by_approval_id": "ap-1"}
    )
    return DecisionObject.model_validate(
        {**base.model_dump(), "approvals": (approval,), "executions": (executed,)}
    )


def test_authorise_execution_enforces_capability(
    base_decision: DecisionObject, human: Actor, agent: Actor, system: Actor
) -> None:
    good = _exec(agent, capability_state=_state(agent))
    d = _approved(base_decision, human, good)
    authorise_execution(d, d.executions[0])
    with pytest.raises(AuthorisationError, match="expired"):
        authorise_execution(d, d.executions[0], at=T0 + timedelta(days=30))

    wrong = _exec(agent, capability_state=_state(system))
    d2 = _approved(base_decision, human, wrong)
    with pytest.raises(AuthorisationError, match="issued to 's-1'"):
        authorise_execution(d2, d2.executions[0])
    # Even read-only actions are refused when they misuse a capability.
    read = _exec(agent, effect=Effect.READ, capability_state=_state(system))
    with pytest.raises(AuthorisationError, match="Capability check failed"):
        authorise_execution(base_decision, read)


def test_decision_level_check_and_report(
    base_decision: DecisionObject, human: Actor, agent: Actor, system: Actor
) -> None:
    d = _approved(base_decision, human, _exec(agent, capability_state=_state(system)))
    findings = check_capabilities(d)
    assert [f.code for f in findings] == ["capability-principal-mismatch"]
    md = render_markdown(d)
    assert "## 12. Executions" in md
    assert "capability held by 's-1'" in md
    assert "[blocking] `ex-1`" in md
    assert "## 12. Executions" not in render_markdown(base_decision)


def test_capability_state_survives_json_round_trip(agent: Actor) -> None:
    ex = _exec(
        agent,
        capability_state=_state(agent, valid_from=datetime.now(timezone.utc), valid_until=None),
    )
    assert ExecutionRecord.model_validate_json(ex.model_dump_json()) == ex
