"""Technology-to-business workflow: from a technical finding to a governed decision record.

This is direction 2 of the bidirectional translation. A technical finding (a performance
regression, a reliability incident, a new capability) becomes evidence and a ``fact``
claim; its business implications become ``interpretation`` claims; responses become
options scored against business criteria; and the **same** governance applies as in the
business-to-technology direction (risk tier, human approval, technical requirements).

Like the other direction, the workflow is deterministic and does not read prose. Writing
the impact claims and options is the job of an analyst or an agent using the OrgX skill;
the workflow records them with provenance and makes gaps visible.

Steps:

1. :func:`frame_finding` - draft a decision from a :class:`TechnicalFinding` and a
   :class:`~orgx.workflows.DecisionBrief`; the finding becomes evidence plus a fact claim.
2. :func:`interpret` - add business-impact claims that cite evidence.
3. Reuse the shared steps: :func:`~orgx.workflows.choose_method`,
   :func:`~orgx.workflows.set_option_scores`, :func:`~orgx.workflows.run_mcda`,
   :func:`~orgx.workflows.recommend` (pass ``claim_ids``),
   :func:`~orgx.workflows.apply_governance` and
   :func:`~orgx.workflows.derive_technical_requirements`.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from enum import Enum

from orgx.domain.actors import Actor
from orgx.domain.base import Identifier, OrgXModel, Text
from orgx.domain.decision import (
    DecisionObject,
    InformationGap,
    RiskLevel,
    TranslationDirection,
)
from orgx.domain.evidence import Claim, ClaimKind, EvidenceRecord
from orgx.workflows.business_to_technology import DecisionBrief, _gap, _update, frame


class FindingKind(str, Enum):
    """What kind of technical observation the finding reports."""

    PERFORMANCE = "performance"
    RELIABILITY = "reliability"
    SECURITY = "security"
    COST = "cost"
    DATA_QUALITY = "data_quality"
    CAPABILITY = "capability"
    COMPLIANCE = "compliance"


class TechnicalFinding(OrgXModel):
    """A technical observation whose business implications need a decision.

    ``statement`` should report what was observed, not what it means for the business;
    the meaning belongs in separate interpretation claims (:func:`interpret`).
    """

    finding_id: Identifier
    title: Text
    statement: Text
    kind: FindingKind
    reported_by: Actor
    reported_at: datetime
    evidence: tuple[EvidenceRecord, ...] = ()
    process_version: str = ""
    affected_process_ids: tuple[Identifier, ...] = ()
    affected_capability_ids: tuple[Identifier, ...] = ()


def finding_claim_id(finding: TechnicalFinding) -> str:
    """Return the id of the fact claim that :func:`frame_finding` creates for ``finding``."""
    return f"clm-{finding.finding_id}"[:128]


def frame_finding(
    finding: TechnicalFinding, brief: DecisionBrief, decision_id: str | None = None
) -> DecisionObject:
    """Draft a technology-to-business decision from ``finding`` and ``brief``.

    Runs :func:`~orgx.workflows.frame` on the brief, then registers the finding's evidence
    and adds a ``fact`` claim (id :func:`finding_claim_id`) for the finding statement,
    bound to the finding's process version. Records a gap when the finding has no
    evidence or process version, names a process or capability the organisation does not
    list, or describes a process version other than the organisation's current one.
    """
    base = frame(brief, decision_id)
    gaps: list[InformationGap] = list(base.information_gaps)
    fid = finding.finding_id
    if not finding.evidence:
        gaps.append(_gap(f"Technical finding '{fid}' cites no evidence.", [fid], RiskLevel.HIGH))
    if not finding.process_version:
        gaps.append(
            _gap(
                f"Technical finding '{fid}' records no process version; the process-version "
                "guard cannot check its evidence.",
                [fid],
            )
        )
    processes = {p.process_id: p for p in brief.organisation.processes}
    for pid in finding.affected_process_ids:
        process = processes.get(pid)
        if process is None:
            gaps.append(_gap(f"Finding '{fid}' names unknown process '{pid}'.", [fid, pid]))
        elif (
            finding.process_version
            and process.version
            and process.version != finding.process_version
        ):
            gaps.append(
                _gap(
                    f"Finding '{fid}' describes process version '{finding.process_version}' "
                    f"but process '{pid}' is at version '{process.version}'.",
                    [fid, pid],
                    RiskLevel.HIGH,
                )
            )
    capabilities = {c.capability_id for c in brief.organisation.capabilities}
    for cid in finding.affected_capability_ids:
        if cid not in capabilities:
            gaps.append(_gap(f"Finding '{fid}' names unknown capability '{cid}'.", [fid, cid]))

    claim = Claim(
        claim_id=finding_claim_id(finding),
        statement=finding.statement,
        kind=ClaimKind.FACT,
        supporting_evidence_ids=tuple(e.evidence_id for e in finding.evidence),
        process_version=finding.process_version,
    )
    return DecisionObject.model_validate(
        {
            **base.model_dump(),
            "translation": TranslationDirection.TECHNOLOGY_TO_BUSINESS,
            "evidence": (*base.evidence, *finding.evidence),
            "claims": (*base.claims, claim),
            "information_gaps": tuple(gaps),
        }
    )


def interpret(
    decision: DecisionObject,
    claims: Iterable[Claim],
    evidence: Iterable[EvidenceRecord] = (),
) -> DecisionObject:
    """Add business-impact claims (and any further evidence they cite).

    Impact claims are normally ``interpretation`` claims: they infer a business
    consequence from technical evidence. Their evidence links are validated by the
    Decision Object; their sufficiency and process versions are checked by
    :func:`~orgx.evidence.assess_sufficiency`. A gap is recorded if no interpretation
    claim exists after this step.
    """
    new_claims = tuple(claims)
    all_claims = (*decision.claims, *new_claims)
    gaps = list(decision.information_gaps)
    if not any(c.kind is ClaimKind.INTERPRETATION for c in all_claims):
        gaps.append(
            _gap(
                "No business-impact (interpretation) claim interprets the technical finding.",
                priority=RiskLevel.HIGH,
            )
        )
    return _update(
        decision,
        evidence=(*decision.evidence, *evidence),
        claims=all_claims,
        information_gaps=tuple(gaps),
    )
