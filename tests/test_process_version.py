from __future__ import annotations

from orgx.domain import Actor, Claim, ClaimKind, DecisionObject
from orgx.evidence import Severity, assess_sufficiency, check_process_versions

from conftest import make_evidence


def _decision(base: DecisionObject, system: Actor, *claims: Claim) -> DecisionObject:
    evidence = (
        make_evidence("ev-v7", system, process_version="v7"),
        make_evidence(
            "ev-v7b", system, process_version="v7", source={"system": "b", "locator": "b"}
        ),
        make_evidence("ev-v6", system, process_version="v6"),
        make_evidence("ev-none", system),
    )
    return DecisionObject.model_validate(
        {**base.model_dump(), "evidence": (*base.evidence, *evidence), "claims": claims}
    )


def _codes(d: DecisionObject) -> list[tuple[str, Severity, str]]:
    return [(f.code, f.severity, f.subject_id) for f in check_process_versions(d)]


def test_matching_versions_pass(base_decision: DecisionObject, system: Actor) -> None:
    claim = Claim(
        claim_id="c1",
        statement="s",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("ev-v7", "ev-v7b"),
        process_version="v7",
    )
    assert _codes(_decision(base_decision, system, claim)) == []


def test_mismatched_supporting_evidence_blocks(
    base_decision: DecisionObject, system: Actor
) -> None:
    claim = Claim(
        claim_id="c1",
        statement="s",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("ev-v7", "ev-v6"),
        process_version="v7",
    )
    d = _decision(base_decision, system, claim)
    assert _codes(d) == [("process-version-mismatch", Severity.BLOCKING, "c1")]
    assert assess_sufficiency(d).blocking
    assert "'v6'" in check_process_versions(d)[0].message


def test_mismatched_contradicting_evidence_warns(
    base_decision: DecisionObject, system: Actor
) -> None:
    claim = Claim(
        claim_id="c1",
        statement="s",
        kind=ClaimKind.INTERPRETATION,
        supporting_evidence_ids=("ev-v7",),
        contradicting_evidence_ids=("ev-v6",),
        process_version="v7",
    )
    assert _codes(_decision(base_decision, system, claim)) == [
        ("process-version-mismatch", Severity.WARNING, "c1")
    ]


def test_unknown_evidence_version_warns(base_decision: DecisionObject, system: Actor) -> None:
    claim = Claim(
        claim_id="c1",
        statement="s",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("ev-none",),
        contradicting_evidence_ids=("ev-none",),
        process_version="v7",
    )
    assert _codes(_decision(base_decision, system, claim)) == [
        ("process-version-unknown", Severity.WARNING, "c1"),
        ("process-version-unknown", Severity.WARNING, "c1"),
    ]


def test_unversioned_claim_with_mixed_evidence_warns(
    base_decision: DecisionObject, system: Actor
) -> None:
    mixed = Claim(
        claim_id="c1",
        statement="s",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("ev-v7", "ev-v6", "ev-none"),
    )
    single = Claim(
        claim_id="c2",
        statement="s",
        kind=ClaimKind.FACT,
        supporting_evidence_ids=("ev-v7", "ev-none"),
    )
    d = _decision(base_decision, system, mixed, single)
    assert _codes(d) == [("mixed-process-versions", Severity.WARNING, "c1")]
    assert "v6, v7" in check_process_versions(d)[0].message
