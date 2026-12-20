"""Structural evidence-sufficiency checks for a decision object.

These checks are *structural*: they detect claims with no supporting evidence, evidence
that is synthetic or unverified, scores that rest only on assumptions, evidence that
describes a different process version from the claim it supports, and similar gaps.
They cannot tell whether evidence is true or whether it is enough to justify a decision in
a domain sense; that remains a human and methodological judgement.
"""

from __future__ import annotations

from enum import Enum

from pydantic import Field

from orgx.domain.base import OrgXModel
from orgx.domain.decision import DecisionObject, ScoreBasis
from orgx.domain.evidence import ClaimKind, VerificationStatus


class Severity(str, Enum):
    """How much a finding should block progress."""

    INFO = "info"
    WARNING = "warning"
    BLOCKING = "blocking"


class SufficiencyFinding(OrgXModel):
    """One structural issue found in the decision's evidence base."""

    code: str
    severity: Severity
    subject_id: str
    message: str


class SufficiencyReport(OrgXModel):
    """The outcome of :func:`assess_sufficiency`."""

    findings: tuple[SufficiencyFinding, ...] = ()
    claim_support_rate: float | None = Field(
        default=None, description="Share of fact claims with at least one supporting item."
    )
    computed_score_share: float | None = Field(
        default=None, description="Share of option scores whose basis is computed or evidence."
    )

    @property
    def blocking(self) -> bool:
        """Return ``True`` if any finding is blocking."""
        return any(f.severity is Severity.BLOCKING for f in self.findings)


def check_process_versions(decision: DecisionObject) -> list[SufficiencyFinding]:
    """Return process-version guard findings for every claim in ``decision``.

    The guard follows the process-version evidence-recovery work: evidence about one
    version of a process must not silently support a claim about another version.

    * ``process-version-mismatch`` (blocking for supporting evidence, warning for
      contradicting evidence): the claim names a process version and the evidence names a
      different one.
    * ``process-version-unknown`` (warning): the claim names a process version and the
      evidence records none, so the match cannot be checked.
    * ``mixed-process-versions`` (warning): the claim names no process version but its
      supporting evidence spans more than one.

    Matching is exact string equality. OrgX does not know which versions are compatible;
    an analyst who decides that two versions are equivalent should record that decision
    (for example as an assumption) and align the version labels.
    """
    findings: list[SufficiencyFinding] = []
    evidence = decision.evidence_by_id()
    for claim in decision.claims:
        wanted = claim.process_version
        if not wanted:
            seen = sorted(
                {
                    evidence[e].process_version
                    for e in claim.supporting_evidence_ids
                    if evidence[e].process_version
                }
            )
            if len(seen) > 1:
                findings.append(
                    SufficiencyFinding(
                        code="mixed-process-versions",
                        severity=Severity.WARNING,
                        subject_id=claim.claim_id,
                        message="Supporting evidence spans process versions "
                        f"{', '.join(seen)} but the claim names none.",
                    )
                )
            continue
        for role, ids, mismatch_severity in (
            ("supporting", claim.supporting_evidence_ids, Severity.BLOCKING),
            ("contradicting", claim.contradicting_evidence_ids, Severity.WARNING),
        ):
            for evidence_id in ids:
                have = evidence[evidence_id].process_version
                if not have:
                    findings.append(
                        SufficiencyFinding(
                            code="process-version-unknown",
                            severity=Severity.WARNING,
                            subject_id=claim.claim_id,
                            message=f"{role.capitalize()} evidence '{evidence_id}' records no "
                            f"process version; the claim is about '{wanted}'.",
                        )
                    )
                elif have != wanted:
                    findings.append(
                        SufficiencyFinding(
                            code="process-version-mismatch",
                            severity=mismatch_severity,
                            subject_id=claim.claim_id,
                            message=f"{role.capitalize()} evidence '{evidence_id}' describes "
                            f"process version '{have}'; the claim is about '{wanted}'.",
                        )
                    )
    return findings


def assess_sufficiency(decision: DecisionObject) -> SufficiencyReport:
    """Run the structural sufficiency checks and return a report."""
    findings: list[SufficiencyFinding] = []
    evidence = decision.evidence_by_id()

    if not decision.evidence:
        findings.append(
            SufficiencyFinding(
                code="no-evidence",
                severity=Severity.BLOCKING,
                subject_id=decision.decision_id,
                message="No evidence is registered for this decision.",
            )
        )
    for record in decision.evidence:
        if record.synthetic:
            findings.append(
                SufficiencyFinding(
                    code="synthetic-evidence",
                    severity=Severity.WARNING,
                    subject_id=record.evidence_id,
                    message="Evidence is synthetic and cannot support real-world conclusions.",
                )
            )
        if record.verification_status in (
            VerificationStatus.CONFLICTING,
            VerificationStatus.REFUTED,
        ):
            findings.append(
                SufficiencyFinding(
                    code="evidence-failed-verification",
                    severity=Severity.BLOCKING,
                    subject_id=record.evidence_id,
                    message=f"Latest verification is '{record.verification_status.value}'.",
                )
            )

    fact_claims = [c for c in decision.claims if c.kind is ClaimKind.FACT]
    supported = 0
    for claim in decision.claims:
        if claim.supporting_evidence_ids:
            supported += claim.kind is ClaimKind.FACT
        else:
            findings.append(
                SufficiencyFinding(
                    code="unsupported-claim",
                    severity=(
                        Severity.BLOCKING if claim.kind is ClaimKind.FACT else Severity.WARNING
                    ),
                    subject_id=claim.claim_id,
                    message="Claim cites no supporting evidence.",
                )
            )
        if claim.contradicting_evidence_ids:
            findings.append(
                SufficiencyFinding(
                    code="contradicted-claim",
                    severity=Severity.WARNING,
                    subject_id=claim.claim_id,
                    message="Claim has contradicting evidence that must be addressed.",
                )
            )
        sources = {evidence[e].source.system for e in claim.supporting_evidence_ids}
        if claim.kind is ClaimKind.FACT and len(sources) == 1:
            findings.append(
                SufficiencyFinding(
                    code="single-source-claim",
                    severity=Severity.INFO,
                    subject_id=claim.claim_id,
                    message="Fact claim rests on a single source system.",
                )
            )

    findings.extend(check_process_versions(decision))

    total_scores = 0
    grounded = 0
    criteria = {c.criterion_id for c in decision.criteria}
    for option in decision.options:
        scored = {s.criterion_id for s in option.scores}
        for missing in sorted(criteria - scored):
            findings.append(
                SufficiencyFinding(
                    code="missing-score",
                    severity=Severity.BLOCKING,
                    subject_id=option.option_id,
                    message=f"No score for criterion '{missing}'.",
                )
            )
        for score in option.scores:
            total_scores += 1
            if score.basis in (ScoreBasis.COMPUTED, ScoreBasis.EVIDENCE):
                grounded += 1
            if score.basis is ScoreBasis.EVIDENCE and not score.evidence_ids:
                findings.append(
                    SufficiencyFinding(
                        code="evidence-score-without-evidence",
                        severity=Severity.BLOCKING,
                        subject_id=option.option_id,
                        message=f"Score on '{score.criterion_id}' claims an evidence basis "
                        "but cites no evidence.",
                    )
                )
            if score.basis is ScoreBasis.COMPUTED and score.analysis_id is None:
                findings.append(
                    SufficiencyFinding(
                        code="computed-score-without-analysis",
                        severity=Severity.BLOCKING,
                        subject_id=option.option_id,
                        message=f"Score on '{score.criterion_id}' claims to be computed "
                        "but cites no analysis.",
                    )
                )
            if score.basis is ScoreBasis.ASSUMED:
                findings.append(
                    SufficiencyFinding(
                        code="assumed-score",
                        severity=Severity.WARNING,
                        subject_id=option.option_id,
                        message=f"Score on '{score.criterion_id}' is assumed, not measured.",
                    )
                )

    return SufficiencyReport(
        findings=tuple(findings),
        claim_support_rate=(supported / len(fact_claims)) if fact_claims else None,
        computed_score_share=(grounded / total_scores) if total_scores else None,
    )
