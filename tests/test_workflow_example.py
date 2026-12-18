"""The Milestone 1 end-to-end example, step by step."""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema
import pytest

from orgx.decision import TransitionError, transition
from orgx.domain import (
    Actor,
    ActorKind,
    AnalysisResult,
    ApprovalOutcome,
    ApprovalRecord,
    DecisionObject,
    DecisionStatus,
    ExecutionMode,
    RequirementCategory,
    RiskTier,
)
from orgx.examples.airline_turnaround import build_brief, build_example
from orgx.governance import record_approval, unmet_requirements
from orgx.schema import decision_object_schema, schema_json
from orgx.workflows import frame, render_markdown

from conftest import T0

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def decision() -> DecisionObject:
    return build_example()


def test_steps_1_2_structure_objectives_constraints(decision: DecisionObject) -> None:
    assert decision.problem.decision_owner
    assert decision.objectives[0].kpi is not None
    assert {c.constraint_id for c in decision.constraints} == {"con-safety", "con-budget"}
    assert any(o.is_status_quo for o in decision.options)


def test_steps_3_4_evidence_registered_and_gaps(decision: DecisionObject) -> None:
    ev = decision.evidence_by_id()
    assert set(ev) == {"ev-arrivals", "ev-service", "ev-rates", "ev-crew-cost"}
    assert all(e.synthetic and e.content_sha256 for e in ev.values())
    assert ev["ev-rates"].derived_from == ("ev-arrivals", "ev-service")
    gaps = " ".join(g.description for g in decision.information_gaps)
    assert "Vendor quote" in gaps and "Safety assessment" in gaps
    assert "no measured baseline" in gaps


def test_step_5_method_selected(decision: DecisionObject) -> None:
    assert decision.method is not None
    assert decision.method.method_id == "mcda.weighted_sum"
    assert decision.method.implemented_in_orgx


def test_step_6_options_computed_vs_proposed(decision: DecisionObject) -> None:
    modes = {(a.method_id, a.mode) for a in decision.analyses}
    assert ("queueing.mmc", ExecutionMode.COMPUTED) in modes
    assert ("mcda.weighted_sum", ExecutionMode.COMPUTED) in modes
    assert ("forecasting.time_series", ExecutionMode.PROPOSED) in modes
    mcda = next(a for a in decision.analyses if a.method_id == "mcda.weighted_sum")
    assert "opt-cut-buffer" in mcda.outputs["excluded_options"]
    assert "opt-cut-buffer" not in mcda.outputs["ranking"]
    proposed = [a for a in decision.analyses if a.mode is ExecutionMode.PROPOSED]
    assert all(not a.outputs for a in proposed)


def test_step_6_example_is_reproducible() -> None:
    a, b = build_example(), build_example()

    def get(d: DecisionObject) -> AnalysisResult:
        return next(x for x in d.analyses if x.method_id == "mcda.weighted_sum")

    assert get(a).inputs_sha256 == get(b).inputs_sha256
    assert get(a).outputs == get(b).outputs


def test_step_7_record_is_schema_valid(decision: DecisionObject) -> None:
    payload = json.loads(decision.model_dump_json())
    jsonschema.validate(payload, decision_object_schema())
    assert DecisionObject.model_validate(payload) == decision


def test_step_8_technical_requirements(decision: DecisionObject) -> None:
    cats = {t.category for t in decision.technical_requirements}
    assert {
        RequirementCategory.DATA,
        RequirementCategory.COMPUTATION,
        RequirementCategory.MONITORING,
        RequirementCategory.GOVERNANCE,
    } <= cats
    assert all(t.status == "proposed" for t in decision.technical_requirements)


def test_step_9_success_criteria(decision: DecisionObject) -> None:
    assert decision.success_criteria[0].target == 5.0
    assert decision.success_criteria[0].measurement_method


def test_step_10_approvals_required_and_not_automatic(decision: DecisionObject) -> None:
    assert decision.risk_tier is RiskTier.HIGH
    assert decision.recommendations[0].authored_by.kind is ActorKind.AGENT
    assert decision.status is DecisionStatus.DRAFT
    assert {r.required_role for r in unmet_requirements(decision)} == {
        "decision_owner",
        "risk_officer",
    }
    rec = transition(
        transition(
            transition(decision, DecisionStatus.FRAMED, decision.recommendations[0].authored_by),
            DecisionStatus.ANALYSED,
            decision.recommendations[0].authored_by,
        ),
        DecisionStatus.RECOMMENDED,
        decision.recommendations[0].authored_by,
    )
    with pytest.raises(TransitionError):
        transition(rec, DecisionStatus.APPROVED, decision.recommendations[0].authored_by)
    for role in ("decision_owner", "risk_officer"):
        approver = Actor(actor_id=f"u-{role}", kind=ActorKind.HUMAN, role=role)
        req = next(r for r in rec.approval_requirements if r.required_role == role)
        rec = record_approval(
            rec,
            ApprovalRecord(
                approval_id=f"ap-{role}",
                subject_id=req.subject_id,
                requirement_id=req.requirement_id,
                outcome=ApprovalOutcome.GRANTED,
                approver=approver,
                decided_at=T0,
            ),
        )
    assert transition(rec, DecisionStatus.APPROVED, approver).status is DecisionStatus.APPROVED


def test_report_labels_computed_and_proposed(decision: DecisionObject) -> None:
    md = render_markdown(decision)
    assert "[COMPUTED]" in md and "[PROPOSED]" in md
    assert "Synthetic data" in md
    assert "advice, not a decision" in md
    assert "- [ ] **risk_officer**" in md


def test_frame_flags_structural_gaps() -> None:
    brief = build_brief().model_copy(
        update={
            "objectives": (),
            "success_criteria": (),
            "criteria": (),
            "stakeholders": (),
            "constraints": (),
            "options": (),
        }
    )
    gaps = " ".join(g.description for g in frame(brief).information_gaps)
    for text in (
        "No business objective",
        "No accountable",
        "No hard constraints",
        "No measurable success",
        "No decision criteria",
        "Fewer than two",
    ):
        assert text in gaps


def test_committed_schema_is_current() -> None:
    committed = (ROOT / "schemas" / "decision-object-0.2.0.schema.json").read_text()
    assert committed == schema_json(), "Run: python -m orgx schema > schemas/..."
