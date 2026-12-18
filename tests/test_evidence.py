from __future__ import annotations

from typing import Any

import pytest

from orgx.domain import (
    Actor,
    Claim,
    ClaimKind,
    DecisionObject,
    ScoreBasis,
    Verification,
    VerificationStatus,
)
from orgx.evidence import EvidenceRegistry, assess_sufficiency, sha256_bytes, sha256_json

from conftest import make_evidence


def test_register_records_hash_and_rejects_mismatch(system: Actor) -> None:
    reg = EvidenceRegistry()
    rec = reg.register(make_evidence("ev-1", system), content=b"abc")
    assert rec.content_sha256 == sha256_bytes(b"abc")
    with pytest.raises(ValueError, match="does not match"):
        reg.register(make_evidence("ev-2", system, content_sha256=sha256_bytes(b"x")), b"y")


def test_duplicate_and_unknown_parent(system: Actor) -> None:
    reg = EvidenceRegistry([make_evidence("ev-1", system)])
    with pytest.raises(ValueError, match="already registered"):
        reg.register(make_evidence("ev-1", system))
    with pytest.raises(ValueError, match="unregistered"):
        reg.register(make_evidence("ev-2", system, derived_from=("nope",)))


def test_verify_content_statuses(system: Actor) -> None:
    reg = EvidenceRegistry()
    reg.register(make_evidence("ev-1", system), content=b"abc")
    reg.register(make_evidence("ev-2", system))
    assert reg.verify_content("ev-1", b"abc", system).verification_status is (
        VerificationStatus.VERIFIED
    )
    assert reg.verify_content("ev-1", b"tampered", system).verification_status is (
        VerificationStatus.CONFLICTING
    )
    assert len(reg.get("ev-1").verifications) == 2
    assert reg.verify_content("ev-2", b"abc", system).verification_status is (
        VerificationStatus.UNVERIFIED
    )


def test_lineage(system: Actor) -> None:
    reg = EvidenceRegistry()
    reg.register(make_evidence("raw-a", system))
    reg.register(make_evidence("raw-b", system))
    reg.register(make_evidence("mid", system, derived_from=("raw-a", "raw-b")))
    reg.register(make_evidence("top", system, derived_from=("mid", "raw-a")))
    assert reg.lineage("top") == ["top", "mid", "raw-a", "raw-b"]
    assert "mid" in reg and len(reg) == 4 and next(r.evidence_id for r in reg) == "raw-a"


def test_sha256_json_is_order_independent() -> None:
    assert sha256_json({"a": 1, "b": 2}) == sha256_json({"b": 2, "a": 1})


def _with(decision: DecisionObject, **changes: Any) -> DecisionObject:
    return DecisionObject.model_validate({**decision.model_dump(), **changes})


def test_sufficiency_flags(base_decision: DecisionObject, system: Actor) -> None:
    claims = (
        Claim(claim_id="c1", statement="Observed", kind=ClaimKind.FACT),
        Claim(
            claim_id="c2",
            statement="Observed too",
            kind=ClaimKind.FACT,
            supporting_evidence_ids=("ev-1",),
            contradicting_evidence_ids=("ev-1",),
        ),
        Claim(claim_id="c3", statement="Inferred", kind=ClaimKind.INTERPRETATION),
    )
    bad = make_evidence(
        "ev-2",
        system,
        synthetic=True,
        verifications=(
            Verification(
                status=VerificationStatus.CONFLICTING,
                method="m",
                checked_at=base_decision.created_at,
                checked_by=system,
            ),
        ),
    )
    decision = _with(base_decision, claims=claims, evidence=(*base_decision.evidence, bad))
    report = assess_sufficiency(decision)
    codes = {(f.code, f.subject_id, f.severity.value) for f in report.findings}
    assert ("unsupported-claim", "c1", "blocking") in codes
    assert ("unsupported-claim", "c3", "warning") in codes
    assert ("contradicted-claim", "c2", "warning") in codes
    assert ("single-source-claim", "c2", "info") in codes
    assert ("synthetic-evidence", "ev-2", "warning") in codes
    assert ("evidence-failed-verification", "ev-2", "blocking") in codes
    assert ("assumed-score", "opt-a", "warning") in codes
    assert report.blocking
    assert report.claim_support_rate == 0.5
    assert report.computed_score_share == 0.5


def test_sufficiency_no_evidence_and_missing_scores(base_decision: DecisionObject) -> None:
    opts = tuple(o.model_copy(update={"scores": o.scores[:1]}) for o in base_decision.options)
    opts = (opts[0].model_copy(update={"scores": ()}), opts[1])
    report = assess_sufficiency(_with(base_decision, evidence=(), options=_strip(opts)))
    codes = {f.code for f in report.findings}
    assert {"no-evidence", "missing-score"} <= codes


def _strip(options: Any) -> Any:
    # remove evidence references so the decision stays referentially valid without evidence
    return tuple(
        o.model_copy(
            update={"scores": tuple(s.model_copy(update={"evidence_ids": ()}) for s in o.scores)}
        )
        for o in options
    )


def test_score_basis_consistency(base_decision: DecisionObject) -> None:
    opt = base_decision.options[0]
    scores = (
        opt.scores[0].model_copy(update={"evidence_ids": ()}),
        opt.scores[1].model_copy(update={"basis": ScoreBasis.COMPUTED}),
    )
    decision = _with(
        base_decision, options=(opt.model_copy(update={"scores": scores}), base_decision.options[1])
    )
    codes = {f.code for f in assess_sufficiency(decision).findings}
    assert {"evidence-score-without-evidence", "computed-score-without-analysis"} <= codes
