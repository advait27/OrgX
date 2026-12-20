"""Evidence-sufficiency checks for a decision object.

Two layers of checks run by :func:`assess_sufficiency`:

* **Structural** checks detect claims with no supporting evidence, evidence that is
  synthetic or failed verification, scores that rest only on assumptions, evidence that
  describes a different process version from the claim it supports, and similar gaps.
* **Evidence-quality** checks (:func:`check_evidence_quality`) look at what the evidence
  *is*, using its provenance: whether corroborating items are actually independent
  (distinct derivation roots), whether a fact rests only on interviews or expert
  judgement, whether evidence was derived from refuted evidence, whether a claim's
  stated confidence outruns its support, whether supporting evidence mixes measurement
  (observation) versions, and, when an ``as_of`` date is given, whether it is stale.
  Thresholds live in :class:`SufficiencyPolicy`.

Callers can add domain-specific checks through the ``checks`` argument. None of these
checks can tell whether evidence is true or whether it is enough to justify a decision in
a domain sense; that remains a human and methodological judgement.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from datetime import datetime
from enum import Enum

from pydantic import Field

from orgx.domain.base import OrgXModel
from orgx.domain.decision import DecisionObject, ScoreBasis
from orgx.domain.evidence import ClaimKind, EvidenceKind, EvidenceRecord, VerificationStatus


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


class SufficiencyPolicy(OrgXModel):
    """Thresholds for the evidence-quality checks.

    The defaults are conservative starting points, not calibrated values. Staleness is
    only checked when ``as_of`` is set, so that results stay deterministic.
    """

    as_of: datetime | None = Field(
        default=None, description="Reference time for staleness; None disables the check."
    )
    max_evidence_age_days: float = Field(default=365.0, gt=0)
    high_confidence: float = Field(
        default=0.9, gt=0, le=1, description="Claim confidence that needs strong support."
    )
    min_independent_roots_for_high_confidence: int = Field(default=2, ge=1)
    judgement_kinds: tuple[EvidenceKind, ...] = (
        EvidenceKind.INTERVIEW,
        EvidenceKind.EXPERT_JUDGEMENT,
    )


SufficiencyCheck = Callable[[DecisionObject], Iterable[SufficiencyFinding]]
"""A pluggable check: takes a decision and yields findings."""

_FAILED = (VerificationStatus.CONFLICTING, VerificationStatus.REFUTED)


def derivation_roots(evidence: dict[str, EvidenceRecord], evidence_id: str) -> frozenset[str]:
    """Return the ultimate sources of ``evidence_id`` by following ``derived_from`` edges.

    Evidence with no ``derived_from`` is its own root. Cycles are cut where they close.
    """
    roots: set[str] = set()
    seen: set[str] = set()
    stack = [evidence_id]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        parents = [p for p in evidence[current].derived_from if p in evidence]
        if not parents:
            roots.add(current)
        stack.extend(parents)
    return frozenset(roots or {evidence_id})


def _ancestors(evidence: dict[str, EvidenceRecord], evidence_id: str) -> set[str]:
    seen: set[str] = set()
    stack = list(evidence[evidence_id].derived_from)
    while stack:
        current = stack.pop()
        if current in seen or current not in evidence:
            continue
        seen.add(current)
        stack.extend(evidence[current].derived_from)
    return seen


def check_evidence_quality(
    decision: DecisionObject, policy: SufficiencyPolicy | None = None
) -> list[SufficiencyFinding]:
    """Return evidence-quality findings for ``decision`` (see the module docstring).

    * ``derivation-cycle`` (warning): evidence is, through ``derived_from``, derived
      from itself.
    * ``tainted-derivation`` (blocking): evidence derives from evidence whose latest
      verification is conflicting or refuted.
    * ``non-independent-support`` (warning): a claim cites several supporting items that
      all derive from the same single root, so they are not independent corroboration.
    * ``judgement-only-fact`` (warning): a fact claim is supported only by interviews or
      expert judgement (``policy.judgement_kinds``).
    * ``overconfident-claim`` (warning): a claim's confidence is at least
      ``policy.high_confidence`` but it has fewer independent roots than required, or no
      verified supporting evidence.
    * ``mixed-observation-versions`` (warning): a claim's supporting evidence from one
      source system was produced by more than one measurement (observation) version.
    * ``stale-evidence`` (warning, only with ``policy.as_of``): the newest time known for
      the evidence (end of observation window, else retrieval, else registration) is older
      than ``policy.max_evidence_age_days``.
    """
    policy = policy or SufficiencyPolicy()
    findings: list[SufficiencyFinding] = []
    evidence = decision.evidence_by_id()

    for record in decision.evidence:
        ancestors = _ancestors(evidence, record.evidence_id)
        if record.evidence_id in ancestors:
            findings.append(
                SufficiencyFinding(
                    code="derivation-cycle",
                    severity=Severity.WARNING,
                    subject_id=record.evidence_id,
                    message="Evidence is derived, directly or indirectly, from itself.",
                )
            )
        failed = sorted(
            a
            for a in ancestors - {record.evidence_id}
            if evidence[a].verification_status in _FAILED
        )
        if failed:
            findings.append(
                SufficiencyFinding(
                    code="tainted-derivation",
                    severity=Severity.BLOCKING,
                    subject_id=record.evidence_id,
                    message=f"Derived from evidence that failed verification: {', '.join(failed)}.",
                )
            )
        if policy.as_of is not None:
            newest = record.observed_to or record.source.retrieved_at or record.registered_at
            age_days = (policy.as_of - newest).total_seconds() / 86_400
            if age_days > policy.max_evidence_age_days:
                findings.append(
                    SufficiencyFinding(
                        code="stale-evidence",
                        severity=Severity.WARNING,
                        subject_id=record.evidence_id,
                        message=f"Evidence is {age_days:.0f} days old at "
                        f"{policy.as_of.date().isoformat()} (limit "
                        f"{policy.max_evidence_age_days:g} days).",
                    )
                )

    for claim in decision.claims:
        support = [evidence[e] for e in claim.supporting_evidence_ids]
        if not support:
            continue
        roots: set[str] = set()
        for e in support:
            roots |= derivation_roots(evidence, e.evidence_id)
        if len(support) > 1 and len(roots) == 1:
            findings.append(
                SufficiencyFinding(
                    code="non-independent-support",
                    severity=Severity.WARNING,
                    subject_id=claim.claim_id,
                    message=f"{len(support)} supporting items all derive from "
                    f"'{next(iter(roots))}'; they are not independent corroboration.",
                )
            )
        if claim.kind is ClaimKind.FACT and all(e.kind in policy.judgement_kinds for e in support):
            findings.append(
                SufficiencyFinding(
                    code="judgement-only-fact",
                    severity=Severity.WARNING,
                    subject_id=claim.claim_id,
                    message="Fact claim is supported only by interviews or expert judgement; "
                    "record it as an interpretation or add observed data.",
                )
            )
        if claim.confidence is not None and claim.confidence >= policy.high_confidence:
            verified = any(e.verification_status is VerificationStatus.VERIFIED for e in support)
            needed = policy.min_independent_roots_for_high_confidence
            if len(roots) < needed or not verified:
                why = []
                if len(roots) < needed:
                    why.append(f"{len(roots)} independent source(s), {needed} required")
                if not verified:
                    why.append("no verified supporting evidence")
                findings.append(
                    SufficiencyFinding(
                        code="overconfident-claim",
                        severity=Severity.WARNING,
                        subject_id=claim.claim_id,
                        message=f"Confidence {claim.confidence:g} exceeds its support: "
                        f"{'; '.join(why)}.",
                    )
                )
        by_system: dict[str, set[str]] = {}
        for e in support:
            if e.observation_version:
                by_system.setdefault(e.source.system, set()).add(e.observation_version)
        for system, versions in sorted(by_system.items()):
            if len(versions) > 1:
                findings.append(
                    SufficiencyFinding(
                        code="mixed-observation-versions",
                        severity=Severity.WARNING,
                        subject_id=claim.claim_id,
                        message=f"Supporting evidence from '{system}' was measured with "
                        f"different observation versions ({', '.join(sorted(versions))}); "
                        "confirm they are comparable.",
                    )
                )
    return findings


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


def assess_sufficiency(
    decision: DecisionObject,
    policy: SufficiencyPolicy | None = None,
    checks: Iterable[SufficiencyCheck] = (),
) -> SufficiencyReport:
    """Run the structural and evidence-quality checks, then any extra ``checks``.

    ``policy`` sets the evidence-quality thresholds (default :class:`SufficiencyPolicy`).
    """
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
    findings.extend(check_evidence_quality(decision, policy))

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

    for check in checks:
        findings.extend(check(decision))

    return SufficiencyReport(
        findings=tuple(findings),
        claim_support_rate=(supported / len(fact_claims)) if fact_claims else None,
        computed_score_share=(grounded / total_scores) if total_scores else None,
    )
