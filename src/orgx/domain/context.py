"""Organisational context: the organisation, its objectives, stakeholders and constraints."""

from __future__ import annotations

from enum import Enum

from pydantic import Field

from orgx.domain.base import Identifier, OrgXModel, Probability, Text


class Direction(str, Enum):
    """Whether larger or smaller values of a measure are better."""

    MAXIMISE = "maximise"
    MINIMISE = "minimise"


class KPI(OrgXModel):
    """A measurable indicator with an explicit unit and direction."""

    kpi_id: Identifier
    name: Text
    unit: Text
    direction: Direction
    definition: str = ""


class Objective(OrgXModel):
    """A business objective. Measurable only when it names a KPI, baseline and target."""

    objective_id: Identifier
    statement: Text
    kpi: KPI | None = None
    baseline: float | None = None
    target: float | None = None
    priority: int = Field(default=1, ge=1, le=5, description="1 = highest priority")

    @property
    def is_measurable(self) -> bool:
        """Return ``True`` when the objective has a KPI, baseline and target."""
        return self.kpi is not None and self.baseline is not None and self.target is not None


class StakeholderRole(str, Enum):
    """RACI-style role of a stakeholder with respect to a decision."""

    RESPONSIBLE = "responsible"
    ACCOUNTABLE = "accountable"
    CONSULTED = "consulted"
    INFORMED = "informed"


class Stakeholder(OrgXModel):
    """A person or group affected by, or with authority over, a decision."""

    stakeholder_id: Identifier
    name: Text
    role: StakeholderRole
    interests: tuple[str, ...] = ()
    influence: int = Field(default=3, ge=1, le=5)


class ConstraintKind(str, Enum):
    """Hard constraints must hold; soft constraints are preferences that may be traded off."""

    HARD = "hard"
    SOFT = "soft"


class ConstraintCategory(str, Enum):
    """Broad category used for governance routing."""

    SAFETY = "safety"
    LEGAL = "legal"
    REGULATORY = "regulatory"
    PRIVACY = "privacy"
    BUDGET = "budget"
    CAPACITY = "capacity"
    POLICY = "policy"
    TECHNICAL = "technical"
    OTHER = "other"


class Constraint(OrgXModel):
    """A restriction on acceptable options."""

    constraint_id: Identifier
    statement: Text
    kind: ConstraintKind = ConstraintKind.HARD
    category: ConstraintCategory = ConstraintCategory.OTHER
    source: str = ""


class AssumptionStatus(str, Enum):
    """Lifecycle of an assumption."""

    OPEN = "open"
    VALIDATED = "validated"
    INVALIDATED = "invalidated"


class Assumption(OrgXModel):
    """A proposition used in analysis but not established as fact."""

    assumption_id: Identifier
    statement: Text
    rationale: str = ""
    confidence: Probability | None = None
    status: AssumptionStatus = AssumptionStatus.OPEN
    evidence_ids: tuple[Identifier, ...] = ()


class BusinessProcess(OrgXModel):
    """A business process, optionally pinned to a version (see process-version evidence)."""

    process_id: Identifier
    name: Text
    version: str = ""
    owner: str = ""
    description: str = ""


class Capability(OrgXModel):
    """An organisational capability, with a self-assessed maturity on a 1-5 scale."""

    capability_id: Identifier
    name: Text
    maturity: int | None = Field(default=None, ge=1, le=5)


class Organisation(OrgXModel):
    """The organisational context in which a decision is made."""

    organisation_id: Identifier
    name: Text
    sector: str = ""
    strategic_priorities: tuple[str, ...] = ()
    processes: tuple[BusinessProcess, ...] = ()
    capabilities: tuple[Capability, ...] = ()
