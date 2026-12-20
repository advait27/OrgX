from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
from typing import Any

from orgx.domain import (
    Actor,
    Claim,
    ClaimKind,
    DecisionObject,
    EvidenceKind,
    SourceRef,
    Verification,
    VerificationStatus,
)
from orgx.evidence import (
    Severity,
    SufficiencyFinding,
    SufficiencyPolicy,
    assess_sufficiency,
    check_evidence_quality,
    derivation_roots,
)

from conftest import T0, make_evidence


def _with(decision: DecisionObject, **changes: Any) -> DecisionObject:
    return DecisionObject.model_validate({**decision.model_dump(), **changes})


def _codes(findings: Iterable[SufficiencyFinding]) -> set[tuple[str, str, str]]:
    return {(f.code, f.subject_id, f.severity.value) for f in findings}


def _verified(system: Actor, status: VerificationStatus) -> tuple[Verification, ...]:
    return (Verification(status=status, method="hash", checked_at=T0, checked_by=system),)


def test_independence_taint_and_cycles(base_decision: DecisionObject, system: Actor) -> None:
    raw = make_evidence("raw", system, verifications=_verified(system, VerificationStatus.REFUTED))
    a = make_evidence("agg-a", system, derived_from=("raw",))
    b = make_evidence(
        "agg-b",
        system,
        derived_from=("agg-a",),
        source=SourceRef(system="bi", locator="bi://b"),
    )
    loop1 = make_evidence("loop-1", system, derived_from=("loop-2",))
    loop2 = make_evidence("loop-2", system, derived_from=("loop-1",))
    claim = Claim(
        claim_id="c-dup",
        statement="Volume rose",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("agg-a", "agg-b"),
    )
    d = _with(
        base_decision,
        evidence=(*base_decision.evidence, raw, a, b, loop1, loop2),
        claims=(claim,),
    )
    codes = _codes(check_evidence_quality(d))
    assert ("tainted-derivation", "agg-a", "blocking") in codes
    assert ("tainted-derivation", "agg-b", "blocking") in codes
    assert ("non-independent-support", "c-dup", "warning") in codes
    assert ("derivation-cycle", "loop-1", "warning") in codes
    evidence = d.evidence_by_id()
    assert derivation_roots(evidence, "agg-b") == frozenset({"raw"})
    assert derivation_roots(evidence, "loop-1") == frozenset({"loop-1"})
    assert assess_sufficiency(d).blocking


def test_judgement_only_fact_and_overconfidence(
    base_decision: DecisionObject, system: Actor
) -> None:
    interview = make_evidence("iv-1", system, kind=EvidenceKind.INTERVIEW)
    expert = make_evidence("ex-1", system, kind=EvidenceKind.EXPERT_JUDGEMENT)
    data = make_evidence(
        "ds-1", system, verifications=_verified(system, VerificationStatus.VERIFIED)
    )
    data2 = make_evidence("ds-2", system)
    claims = (
        Claim(
            claim_id="c-said",
            statement="Crews are idle",
            kind=ClaimKind.FACT,
            supporting_evidence_ids=("iv-1", "ex-1"),
        ),
        Claim(
            claim_id="c-sure",
            statement="Cause is fuelling",
            kind=ClaimKind.INTERPRETATION,
            supporting_evidence_ids=("iv-1",),
            confidence=0.95,
        ),
        Claim(
            claim_id="c-ok",
            statement="Fuelling takes 12 min",
            kind=ClaimKind.FACT,
            supporting_evidence_ids=("ds-1", "ds-2"),
            confidence=0.95,
        ),
    )
    d = _with(
        base_decision,
        evidence=(*base_decision.evidence, interview, expert, data, data2),
        claims=claims,
    )
    findings = check_evidence_quality(d)
    codes = _codes(findings)
    assert ("judgement-only-fact", "c-said", "warning") in codes
    assert ("judgement-only-fact", "c-sure", "warning") not in codes  # interpretation
    assert ("overconfident-claim", "c-sure", "warning") in codes
    assert not any(f.subject_id == "c-ok" for f in findings)
    msg = next(f.message for f in findings if f.code == "overconfident-claim")
    assert "1 independent source(s), 2 required" in msg and "no verified" in msg

    lenient = SufficiencyPolicy(high_confidence=0.99, judgement_kinds=())
    assert check_evidence_quality(d, lenient) == []


def test_observation_versions_compared_within_a_source(
    base_decision: DecisionObject, system: Actor
) -> None:
    old = make_evidence("apm-old", system, observation_version="agent-1")
    new = make_evidence("apm-new", system, observation_version="agent-2")
    other = make_evidence(
        "funnel",
        system,
        observation_version="events-5",
        source=SourceRef(system="analytics", locator="a://f"),
    )
    claims = (
        Claim(
            claim_id="c-mixed",
            statement="p95 rose",
            kind=ClaimKind.FACT,
            supporting_evidence_ids=("apm-old", "apm-new"),
        ),
        Claim(
            claim_id="c-two-systems",
            statement="p95 and conversion moved",
            kind=ClaimKind.FACT,
            supporting_evidence_ids=("apm-new", "funnel"),
        ),
    )
    d = _with(base_decision, evidence=(*base_decision.evidence, old, new, other), claims=claims)
    codes = _codes(check_evidence_quality(d))
    assert ("mixed-observation-versions", "c-mixed", "warning") in codes
    assert not any(c[1] == "c-two-systems" for c in codes)


def test_staleness_only_with_as_of(base_decision: DecisionObject, system: Actor) -> None:
    observed = make_evidence("obs", system, observed_to=T0 - timedelta(days=30))
    d = _with(base_decision, evidence=(*base_decision.evidence, observed))
    assert check_evidence_quality(d) == []
    later = SufficiencyPolicy(as_of=T0 + timedelta(days=400))
    stale = {f.subject_id for f in check_evidence_quality(d, later) if f.code == "stale-evidence"}
    assert stale == {"ev-1", "obs"}
    tight = SufficiencyPolicy(as_of=T0 + timedelta(days=10), max_evidence_age_days=20)
    stale = {f.subject_id for f in check_evidence_quality(d, tight) if f.code == "stale-evidence"}
    assert stale == {"obs"}  # observation window ended 40 days before as_of


def test_custom_checks_are_plugged_in(base_decision: DecisionObject) -> None:
    def no_personal_data(decision: DecisionObject) -> list[SufficiencyFinding]:
        return [
            SufficiencyFinding(
                code="needs-dpia",
                severity=Severity.BLOCKING,
                subject_id=decision.decision_id,
                message="Org rule: a DPIA must be attached.",
            )
        ]

    report = assess_sufficiency(base_decision, checks=[no_personal_data])
    assert ("needs-dpia", "dec-1", "blocking") in _codes(report.findings)
    assert report.blocking
