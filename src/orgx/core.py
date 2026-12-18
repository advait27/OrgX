"""Deterministic foundational models for OrgX's early prototype."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(frozen=True)
class Assumption:
    """An explicit proposition used in analysis but not yet established as fact."""

    statement: str
    rationale: str = ""
    confidence: float | None = None

    def __post_init__(self) -> None:
        if not self.statement.strip():
            raise ValueError("Assumption statement cannot be empty.")
        if self.confidence is not None and not 0.0 <= self.confidence <= 1.0:
            raise ValueError("Assumption confidence must be between 0 and 1.")


@dataclass(frozen=True)
class Organisation:
    """Minimal context for an organisational problem."""

    name: str
    objective: str
    constraints: list[str] = field(default_factory=list)
    context: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name.strip():
            raise ValueError("Organisation name cannot be empty.")
        if not self.objective.strip():
            raise ValueError("Organisation objective cannot be empty.")
        if any(not item.strip() for item in self.constraints):
            raise ValueError("Constraints cannot contain empty values.")


@dataclass(frozen=True)
class EvidenceItem:
    """A reference to evidence; OrgX does not claim to verify source truth automatically."""

    evidence_id: str
    source: str
    description: str
    evidence_type: str
    limitations: list[str] = field(default_factory=list)
    observed_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for name in ("evidence_id", "source", "description", "evidence_type"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} cannot be empty.")


class EvidenceRegistry:
    """In-memory evidence registry with stable identifiers and duplicate protection."""

    def __init__(self) -> None:
        self._items: dict[str, EvidenceItem] = {}

    def add(self, item: EvidenceItem) -> None:
        if item.evidence_id in self._items:
            raise ValueError(f"Evidence ID already registered: {item.evidence_id}")
        self._items[item.evidence_id] = item

    def get(self, evidence_id: str) -> EvidenceItem:
        return self._items[evidence_id]

    def list(self) -> list[EvidenceItem]:
        return list(self._items.values())

    def __len__(self) -> int:
        return len(self._items)


@dataclass
class DecisionRecord:
    """A versionable record separating analysis inputs from recommendations."""

    decision_id: str
    organisation: str
    problem: str
    objective: str
    constraints: list[str]
    options: list[str]
    evidence_ids: list[str]
    assumptions: list[Assumption]
    recommendations: list[str]
    limitations: list[str]
    status: str = "draft"
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    methodology: str = "transparent-baseline-v0"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class DecisionEngine:
    """Creates transparent decision records; does not autonomously choose an option."""

    def __init__(self, organisation: Organisation) -> None:
        self.organisation = organisation

    def analyse(
        self,
        problem: str,
        evidence: EvidenceRegistry,
        options: list[str],
        assumptions: list[Assumption] | None = None,
    ) -> DecisionRecord:
        if not problem.strip():
            raise ValueError("Problem statement cannot be empty.")
        if not options or any(not option.strip() for option in options):
            raise ValueError("At least one non-empty option is required.")

        limitations = [
            "This baseline structures a decision; it does not rank alternatives.",
            "Evidence references are registered, not independently authenticated.",
            "No causal or financial impact is inferred without a suitable study design.",
            "Human review is required before consequential decisions or actions.",
        ]
        if len(evidence) == 0:
            limitations.append("No evidence items were supplied.")

        return DecisionRecord(
            decision_id=str(uuid4()),
            organisation=self.organisation.name,
            problem=problem,
            objective=self.organisation.objective,
            constraints=list(self.organisation.constraints),
            options=list(options),
            evidence_ids=[item.evidence_id for item in evidence.list()],
            assumptions=list(assumptions or []),
            recommendations=[],
            limitations=limitations,
        )
