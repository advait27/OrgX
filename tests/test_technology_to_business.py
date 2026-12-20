from __future__ import annotations

import jsonschema
import pytest

from orgx.decision import TransitionError, transition
from orgx.domain import (
    Actor,
    ActorKind,
    ApprovalOutcome,
    ApprovalRecord,
    BusinessProcess,
    Capability,
    Claim,
    ClaimKind,
    DecisionObject,
    DecisionStatus,
    ExecutionMode,
    Organisation,
    ProblemStatement,
    RequirementCategory,
    TranslationDirection,
)
from orgx.evidence import assess_sufficiency
from orgx.examples.checkout_latency import PROCESS_VERSION, build_brief, build_example
from orgx.governance import record_approval, unmet_requirements
from orgx.schema import decision_object_schema
from orgx.workflows import (
    DecisionBrief,
    FindingKind,
    TechnicalFinding,
    finding_claim_id,
    frame_finding,
    interpret,
    render_markdown,
)

from conftest import T0, make_evidence


@pytest.fixture(scope="module")
def decision() -> DecisionObject:
    return build_example()


def _finding(reporter: Actor, **kw: object) -> TechnicalFinding:
    data: dict[str, object] = {
        "finding_id": "find-1",
        "title": "Latency regression",
        "statement": "p95 latency doubled.",
        "kind": FindingKind.PERFORMANCE,
        "reported_by": reporter,
        "reported_at": T0,
    }
    data.update(kw)
    return TechnicalFinding.model_validate(data)


def _brief(**org: object) -> DecisionBrief:
    return DecisionBrief(
        organisation=Organisation.model_validate(
            {"organisation_id": "org-1", "name": "Org", **org}
        ),
        problem=ProblemStatement(statement="Slow", decision_question="What now?"),
    )


# -------------------------------------------------------------- example walk-through
def test_finding_becomes_evidence_and_fact_claim(decision: DecisionObject) -> None:
    assert decision.translation is TranslationDirection.TECHNOLOGY_TO_BUSINESS
    claims = {c.claim_id: c for c in decision.claims}
    fact = claims["clm-find-checkout-p95"]
    assert fact.kind is ClaimKind.FACT
    assert fact.process_version == PROCESS_VERSION
    assert set(fact.supporting_evidence_ids) == {"ev-latency", "ev-funnel", "ev-summary"}
    assert decision.evidence_by_id()["ev-summary"].derived_from == ("ev-latency", "ev-funnel")


def test_impact_claims_are_interpretations(decision: DecisionObject) -> None:
    impact = [c for c in decision.claims if c.kind is ClaimKind.INTERPRETATION]
    assert {c.claim_id for c in impact} == {"clm-conversion-drop", "clm-revenue-at-risk"}
    assert all(c.supporting_evidence_ids for c in impact)


def test_options_ranked_and_recommendation_cites_claims(decision: DecisionObject) -> None:
    mcda = next(a for a in decision.analyses if a.method_id == "mcda.weighted_sum")
    assert mcda.mode is ExecutionMode.COMPUTED
    assert mcda.outputs["ranking"][-1] == "opt-status-quo"
    (rec,) = decision.recommendations
    assert rec.option_id == mcda.outputs["ranking"][0]
    assert rec.authored_by.kind is ActorKind.AGENT
    assert set(rec.claim_ids) == {c.claim_id for c in decision.claims}


def test_no_process_version_conflicts_in_example(decision: DecisionObject) -> None:
    report = assess_sufficiency(decision)
    assert not report.blocking
    assert not [f for f in report.findings if f.code.startswith("process-version")]


def test_same_governance_applies(decision: DecisionObject) -> None:
    assert decision.risk_tier is not None
    assert decision.approval_requirements
    assert any(
        r.category is RequirementCategory.GOVERNANCE for r in decision.technical_requirements
    )
    owner = Actor(actor_id="u-owner", kind=ActorKind.HUMAN, role="decision_owner")
    recommended = decision
    for status in (DecisionStatus.FRAMED, DecisionStatus.ANALYSED, DecisionStatus.RECOMMENDED):
        recommended = transition(recommended, status, owner)
    with pytest.raises(TransitionError, match="Unmet approval"):
        transition(recommended, DecisionStatus.APPROVED, owner)
    approved = recommended
    for req in unmet_requirements(approved):
        approver = Actor(
            actor_id=f"u-{req.required_role}", kind=ActorKind.HUMAN, role=req.required_role
        )
        approved = record_approval(
            approved,
            ApprovalRecord(
                approval_id=f"ap-{req.requirement_id}",
                subject_id=req.subject_id,
                requirement_id=req.requirement_id,
                outcome=ApprovalOutcome.GRANTED,
                approver=approver,
                decided_at=T0,
            ),
        )
    assert transition(approved, DecisionStatus.APPROVED, owner).status is DecisionStatus.APPROVED


def test_example_is_schema_valid_and_renders(decision: DecisionObject) -> None:
    jsonschema.validate(decision.model_dump(mode="json"), decision_object_schema())
    md = render_markdown(decision)
    assert "Translation: technology to business" in md
    assert "### Claims" in md and "`clm-revenue-at-risk` [interpretation]" in md


def test_build_brief_without_baseline_records_gap() -> None:
    assert build_brief().objectives[0].baseline is None


# ------------------------------------------------------------------- gap detection
def test_finding_without_evidence_or_version_records_gaps(system: Actor) -> None:
    d = frame_finding(_finding(system), _brief())
    gaps = " ".join(g.description for g in d.information_gaps)
    assert "cites no evidence" in gaps
    assert "records no process version" in gaps
    assert d.claims[0].claim_id == finding_claim_id(_finding(system))
    assert d.revision == 1


def test_unknown_and_stale_process_or_capability(system: Actor) -> None:
    finding = _finding(
        system,
        evidence=(make_evidence("ev-1", system, process_version="v1"),),
        process_version="v1",
        affected_process_ids=("proc-a", "proc-missing", "proc-unversioned"),
        affected_capability_ids=("cap-a", "cap-missing"),
    )
    brief = _brief(
        processes=(
            BusinessProcess(process_id="proc-a", name="A", version="v2"),
            BusinessProcess(process_id="proc-unversioned", name="U"),
        ),
        capabilities=(Capability(capability_id="cap-a", name="Cap"),),
    )
    gaps = [g.description for g in frame_finding(finding, brief).information_gaps]
    joined = " ".join(gaps)
    assert "unknown process 'proc-missing'" in joined
    assert "process 'proc-a' is at version 'v2'" in joined
    assert "proc-unversioned" not in joined
    assert "unknown capability 'cap-missing'" in joined
    assert "cap-a'" not in joined
    assert "cites no evidence" not in joined


def test_interpret_requires_an_interpretation(system: Actor) -> None:
    base = frame_finding(
        _finding(system, evidence=(make_evidence("ev-1", system),), process_version="v1"),
        _brief(),
    )
    no_impact = interpret(base, ())
    assert any("No business-impact" in g.description for g in no_impact.information_gaps)
    with_impact = interpret(
        base,
        (
            Claim(
                claim_id="clm-impact",
                statement="Revenue at risk.",
                kind=ClaimKind.INTERPRETATION,
                supporting_evidence_ids=("ev-2",),
                process_version="v2",
            ),
        ),
        evidence=(make_evidence("ev-2", system, process_version="v1"),),
    )
    assert with_impact.revision == base.revision + 1
    assert not any("No business-impact" in g.description for g in with_impact.information_gaps)
    codes = {f.code for f in assess_sufficiency(with_impact).findings}
    assert "process-version-mismatch" in codes
