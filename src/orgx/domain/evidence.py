"""Evidence, claims and hypotheses.

OrgX keeps four epistemic categories apart:

* **Evidence** - a registered reference to a source, with provenance. Registration is not
  verification.
* **Claim** - a proposition. ``fact`` claims assert something observed; ``interpretation``
  claims draw an inference. Each claim lists the evidence that supports or contradicts it.
* **Hypothesis** - a proposition under test, optionally arranged in a tree.
* **Assumption** (see :mod:`orgx.domain.context`) - accepted for analysis without proof.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import Field

from orgx.domain.actors import Actor
from orgx.domain.base import Identifier, OrgXModel, Probability, Text


class EvidenceKind(str, Enum):
    """Source typing: what kind of thing the evidence is."""

    DATASET = "dataset"
    QUERY_RESULT = "query_result"
    DOCUMENT = "document"
    SYSTEM_RECORD = "system_record"
    INTERVIEW = "interview"
    EXPERT_JUDGEMENT = "expert_judgement"
    LITERATURE = "literature"
    COMPUTATION = "computation"


class Sensitivity(str, Enum):
    """Data classification used for minimisation and access decisions."""

    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    PERSONAL = "personal"


class VerificationStatus(str, Enum):
    """Outcome of verifying a piece of evidence or a claim.

    ``verified`` means a named, deterministic check passed (for example a content hash or a
    recomputation). It never means the source is true in the world.
    """

    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    CONFLICTING = "conflicting"
    REFUTED = "refuted"


class SourceRef(OrgXModel):
    """Where evidence came from: system, locator, version and retrieval time."""

    system: Text
    locator: Text = Field(description="URI, path, table name or document identifier.")
    version: str = ""
    retrieved_at: datetime | None = None


class Verification(OrgXModel):
    """A record of one verification check."""

    status: VerificationStatus
    method: Text
    checked_at: datetime
    checked_by: Actor
    detail: str = ""


class EvidenceRecord(OrgXModel):
    """A registered piece of evidence and its provenance.

    ``process_version`` and ``observation_version`` bind evidence to the version of the
    process it describes and to the version of the measurement that produced it, so that a
    change to either can be detected rather than silently mixed.
    """

    evidence_id: Identifier
    title: Text
    kind: EvidenceKind
    source: SourceRef
    registered_by: Actor
    registered_at: datetime
    content_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    observed_from: datetime | None = None
    observed_to: datetime | None = None
    process_version: str = ""
    observation_version: str = ""
    derived_from: tuple[Identifier, ...] = Field(
        default=(), description="Derivation edges: evidence this record was computed from."
    )
    sensitivity: Sensitivity = Sensitivity.INTERNAL
    synthetic: bool = False
    limitations: tuple[str, ...] = ()
    verifications: tuple[Verification, ...] = ()

    @property
    def verification_status(self) -> VerificationStatus:
        """Return the status of the most recent verification, or ``unverified``."""
        if not self.verifications:
            return VerificationStatus.UNVERIFIED
        return self.verifications[-1].status


class ClaimKind(str, Enum):
    """Whether a claim reports an observation or draws an inference."""

    FACT = "fact"
    INTERPRETATION = "interpretation"


class Claim(OrgXModel):
    """A proposition with explicit links to supporting and contradicting evidence."""

    claim_id: Identifier
    statement: Text
    kind: ClaimKind
    supporting_evidence_ids: tuple[Identifier, ...] = ()
    contradicting_evidence_ids: tuple[Identifier, ...] = ()
    confidence: Probability | None = None
    status: VerificationStatus = VerificationStatus.UNVERIFIED
    process_version: str = Field(
        default="",
        description="Version of the process the claim is about. When set, supporting "
        "evidence must describe the same process version (see the process-version guard).",
    )


class HypothesisStatus(str, Enum):
    """Lifecycle of a hypothesis."""

    PROPOSED = "proposed"
    TESTING = "testing"
    SUPPORTED = "supported"
    REFUTED = "refuted"
    INCONCLUSIVE = "inconclusive"


class Hypothesis(OrgXModel):
    """A testable proposition, optionally a child of another hypothesis."""

    hypothesis_id: Identifier
    statement: Text
    parent_id: Identifier | None = None
    status: HypothesisStatus = HypothesisStatus.PROPOSED
    test_plan: str = ""
    evidence_ids: tuple[Identifier, ...] = ()
