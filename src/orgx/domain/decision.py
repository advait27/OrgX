"""The canonical OrgX Decision Object and its parts.

The Decision Object is the shared record used by both translation directions
(business-to-technology and technology-to-business). Its validators enforce the structural
invariants that make it reviewable:

* every cross-reference resolves to an existing element;
* recommendations, approvals and executions are separate records;
* an approval can only be granted by a ``human`` actor;
* a side-effecting execution must cite an approval that granted it;
* the ``approved`` and later statuses require a granted approval for a recommendation.

These are structural guarantees. They do not establish that the content is correct.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import AwareDatetime, Field, model_validator

from orgx.domain.actors import Actor
from orgx.domain.base import Identifier, OrgXModel, Probability, Text
from orgx.domain.context import (
    Assumption,
    Constraint,
    Direction,
    Objective,
    Organisation,
    Stakeholder,
)
from orgx.domain.evidence import Claim, EvidenceRecord, Hypothesis

SCHEMA_VERSION = "0.2.0"


class DecisionStatus(str, Enum):
    """Lifecycle status of a decision. See :mod:`orgx.decision.lifecycle` for transitions."""

    DRAFT = "draft"
    FRAMED = "framed"
    ANALYSED = "analysed"
    RECOMMENDED = "recommended"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTING = "executing"
    EXECUTED = "executed"
    EVALUATED = "evaluated"
    WITHDRAWN = "withdrawn"


class ProblemStatement(OrgXModel):
    """The organisational problem and the decision it calls for."""

    statement: Text
    decision_question: Text
    decision_owner: str = ""
    horizon: str = ""
    problem_type: str = Field(
        default="", description="Problem profile key used by method selection, if known."
    )


class Criterion(OrgXModel):
    """A decision criterion with weight and direction."""

    criterion_id: Identifier
    name: Text
    direction: Direction
    weight: float = Field(gt=0.0)
    unit: str = ""
    objective_id: Identifier | None = None


class ScoreBasis(str, Enum):
    """Where a criterion score came from. Keeps computed values apart from judgement."""

    COMPUTED = "computed"
    EVIDENCE = "evidence"
    EXPERT_JUDGEMENT = "expert_judgement"
    ASSUMED = "assumed"


class CriterionScore(OrgXModel):
    """The value of one option on one criterion, with its basis and provenance."""

    criterion_id: Identifier
    value: float
    basis: ScoreBasis
    evidence_ids: tuple[Identifier, ...] = ()
    analysis_id: Identifier | None = None
    assumption_ids: tuple[Identifier, ...] = ()
    note: str = ""


class Reversibility(str, Enum):
    """How easily the consequences of an option can be undone."""

    REVERSIBLE = "reversible"
    COSTLY_TO_REVERSE = "costly_to_reverse"
    IRREVERSIBLE = "irreversible"


class Option(OrgXModel):
    """An alternative course of action. An option is never itself a decision."""

    option_id: Identifier
    title: Text
    description: str = ""
    is_status_quo: bool = False
    reversibility: Reversibility = Reversibility.REVERSIBLE
    scores: tuple[CriterionScore, ...] = ()
    violates_constraint_ids: tuple[Identifier, ...] = ()
    risk_ids: tuple[Identifier, ...] = ()


class ExecutionMode(str, Enum):
    """Whether an analysis was actually run or is only proposed."""

    COMPUTED = "computed"
    PROPOSED = "proposed"


class MethodSelection(OrgXModel):
    """The analytical method chosen for the decision and why."""

    method_id: Identifier
    rationale: Text
    alternatives_considered: tuple[Identifier, ...] = ()
    missing_inputs: tuple[str, ...] = ()
    implemented_in_orgx: bool


class AnalysisResult(OrgXModel):
    """The output of an analytical method.

    ``mode == computed`` means deterministic code ran on the recorded inputs and produced
    ``outputs``. ``mode == proposed`` means the analysis is specified but was not run, and
    ``outputs`` must be empty.
    """

    analysis_id: Identifier
    method_id: Identifier
    mode: ExecutionMode
    summary: Text
    inputs: dict[str, Any] = Field(default_factory=dict)
    outputs: dict[str, Any] = Field(default_factory=dict)
    inputs_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    implementation: str = Field(default="", description="Library/function and version used.")
    executed_at: datetime | None = None
    executed_by: Actor | None = None
    evidence_ids: tuple[Identifier, ...] = ()
    limitations: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _mode_consistency(self) -> AnalysisResult:
        if self.mode is ExecutionMode.PROPOSED and self.outputs:
            raise ValueError("A proposed analysis cannot carry outputs; it was not run.")
        if self.mode is ExecutionMode.COMPUTED and (
            self.executed_at is None or self.executed_by is None or not self.implementation
        ):
            raise ValueError(
                "A computed analysis must record executed_at, executed_by and implementation."
            )
        return self


class Recommendation(OrgXModel):
    """Advice to choose an option. A recommendation is never an approval."""

    recommendation_id: Identifier
    option_id: Identifier
    rationale: Text
    authored_by: Actor
    authored_at: datetime
    analysis_ids: tuple[Identifier, ...] = ()
    claim_ids: tuple[Identifier, ...] = ()
    confidence: Probability | None = None
    conditions: tuple[str, ...] = ()


class RiskLevel(str, Enum):
    """Ordinal likelihood or impact level."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Risk(OrgXModel):
    """A risk associated with the decision or with an option."""

    risk_id: Identifier
    description: Text
    likelihood: RiskLevel
    impact: RiskLevel
    category: str = ""
    mitigation: str = ""
    owner: str = ""


class RiskTier(str, Enum):
    """Governance tier assigned to a decision; drives approval requirements."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ApprovalRequirement(OrgXModel):
    """A human approval that must be obtained before something may proceed."""

    requirement_id: Identifier
    subject_id: Identifier = Field(description="Recommendation or action that needs approval.")
    required_role: Text
    reason: Text
    tier: RiskTier


class ApprovalOutcome(str, Enum):
    """The approver's verdict."""

    GRANTED = "granted"
    DENIED = "denied"
    CHANGES_REQUESTED = "changes_requested"


class ApprovalRecord(OrgXModel):
    """A human verdict on a recommendation or a proposed action (authorisation binding)."""

    approval_id: Identifier
    subject_id: Identifier
    requirement_id: Identifier | None = None
    outcome: ApprovalOutcome
    approver: Actor
    decided_at: datetime
    rationale: str = ""
    conditions: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _human_only(self) -> ApprovalRecord:
        if not self.approver.is_human:
            raise ValueError("Approvals can only be recorded for human approvers.")
        return self


class Effect(str, Enum):
    """Effect signature of an action."""

    READ = "read"
    WRITE = "write"
    EXTERNAL = "external"
    IRREVERSIBLE = "irreversible"


class ExecutionStatus(str, Enum):
    """Status of an executed or attempted action."""

    PLANNED = "planned"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


class CapabilityState(OrgXModel):
    """The state of the capability an execution relied on (oversight "capability state").

    Records *who* held the capability (``principal``), *what* it covered (``scope``, a set
    of resource patterns matched with :func:`fnmatch.fnmatchcase`; empty means unscoped) and
    *when* it was valid. Times must be timezone-aware so they compare unambiguously.

    The record is descriptive: an execution that used an expired or out-of-scope capability
    can still be recorded, so that oversight can see it. Use
    :func:`orgx.governance.check_capabilities` to flag such executions and
    :func:`orgx.governance.authorise_execution` to refuse them before they run.
    """

    capability: Text = Field(description="Must equal the execution's ``capability``.")
    principal: Actor = Field(description="The actor the capability was issued to.")
    scope: tuple[Text, ...] = ()
    issued_by: str = Field(default="", description="Authority or system that issued it.")
    issued_at: AwareDatetime | None = None
    valid_from: AwareDatetime | None = None
    valid_until: AwareDatetime | None = None
    revoked_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def _window(self) -> CapabilityState:
        if (
            self.valid_from is not None
            and self.valid_until is not None
            and self.valid_until <= self.valid_from
        ):
            raise ValueError("Capability valid_until must be later than valid_from.")
        return self


class ExecutionRecord(OrgXModel):
    """An action taken (or attempted) in a connected system."""

    execution_id: Identifier
    action: Text
    effect: Effect
    actor: Actor
    capability: Text = Field(description="Tool or permission used, e.g. 'ticketing.create'.")
    status: ExecutionStatus
    authorised_by_approval_id: Identifier | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    output_evidence_ids: tuple[Identifier, ...] = ()
    detail: str = ""
    resource: str = Field(
        default="", description="Resource the action targeted, checked against the scope."
    )
    capability_state: CapabilityState | None = None

    @model_validator(mode="after")
    def _capability_consistency(self) -> ExecutionRecord:
        state = self.capability_state
        if state is not None and state.capability != self.capability:
            raise ValueError(
                f"capability_state.capability '{state.capability}' does not match "
                f"execution capability '{self.capability}'"
            )
        return self


class SuccessCriterion(OrgXModel):
    """A measurable condition for judging whether the decision worked."""

    criterion_id: Identifier
    objective_id: Identifier
    metric: Text
    direction: Direction
    baseline: float | None = None
    target: float
    measurement_method: Text
    window: str = ""


class OutcomeObservation(OrgXModel):
    """An observed value for a success criterion after implementation."""

    observation_id: Identifier
    success_criterion_id: Identifier
    value: float
    observed_at: datetime
    evidence_id: Identifier


class EvaluationResult(OrgXModel):
    """A structured evaluation of the decision or of its outcomes."""

    evaluation_id: Identifier
    metric: Text
    value: float | str | bool
    method: Text
    evaluated_at: datetime
    evaluated_by: Actor
    notes: str = ""


class RequirementCategory(str, Enum):
    """Category of a technical implementation requirement."""

    DATA = "data"
    INTEGRATION = "integration"
    COMPUTATION = "computation"
    SECURITY = "security"
    MONITORING = "monitoring"
    GOVERNANCE = "governance"


class TechnicalRequirement(OrgXModel):
    """A requirement for implementing the decision or the analysis behind it."""

    requirement_id: Identifier
    category: RequirementCategory
    statement: Text
    derived_from: tuple[Identifier, ...] = ()
    status: Literal["proposed", "accepted", "implemented"] = "proposed"


class InformationGap(OrgXModel):
    """Information that is missing and would change or strengthen the analysis."""

    gap_id: Identifier
    description: Text
    affects: tuple[Identifier, ...] = ()
    priority: RiskLevel = RiskLevel.MEDIUM
    suggested_source: str = ""


class LifecycleEvent(OrgXModel):
    """A recorded status transition."""

    from_status: DecisionStatus | None
    to_status: DecisionStatus
    actor: Actor
    at: datetime
    reason: str = ""


class TranslationDirection(str, Enum):
    """Which way a decision translates between the business and technology views."""

    BUSINESS_TO_TECHNOLOGY = "business_to_technology"
    TECHNOLOGY_TO_BUSINESS = "technology_to_business"


_POST_APPROVAL = {
    DecisionStatus.APPROVED,
    DecisionStatus.EXECUTING,
    DecisionStatus.EXECUTED,
    DecisionStatus.EVALUATED,
}


class DecisionObject(OrgXModel):
    """The canonical, versioned OrgX decision record."""

    schema_version: Literal["0.2.0"] = "0.2.0"
    decision_id: Identifier
    revision: int = Field(default=1, ge=1)
    status: DecisionStatus = DecisionStatus.DRAFT
    translation: TranslationDirection = TranslationDirection.BUSINESS_TO_TECHNOLOGY
    created_at: datetime
    organisation: Organisation
    problem: ProblemStatement
    objectives: tuple[Objective, ...] = ()
    stakeholders: tuple[Stakeholder, ...] = ()
    constraints: tuple[Constraint, ...] = ()
    assumptions: tuple[Assumption, ...] = ()
    evidence: tuple[EvidenceRecord, ...] = ()
    claims: tuple[Claim, ...] = ()
    hypotheses: tuple[Hypothesis, ...] = ()
    method: MethodSelection | None = None
    criteria: tuple[Criterion, ...] = ()
    options: tuple[Option, ...] = ()
    analyses: tuple[AnalysisResult, ...] = ()
    recommendations: tuple[Recommendation, ...] = ()
    risks: tuple[Risk, ...] = ()
    risk_tier: RiskTier | None = None
    approval_requirements: tuple[ApprovalRequirement, ...] = ()
    approvals: tuple[ApprovalRecord, ...] = ()
    executions: tuple[ExecutionRecord, ...] = ()
    success_criteria: tuple[SuccessCriterion, ...] = ()
    outcomes: tuple[OutcomeObservation, ...] = ()
    evaluations: tuple[EvaluationResult, ...] = ()
    technical_requirements: tuple[TechnicalRequirement, ...] = ()
    information_gaps: tuple[InformationGap, ...] = ()
    history: tuple[LifecycleEvent, ...] = ()

    # ------------------------------------------------------------------ lookups
    def evidence_by_id(self) -> dict[str, EvidenceRecord]:
        """Return evidence keyed by identifier."""
        return {e.evidence_id: e for e in self.evidence}

    def granted_approvals_for(self, subject_id: str) -> list[ApprovalRecord]:
        """Return granted approvals whose subject is ``subject_id``."""
        return [
            a
            for a in self.approvals
            if a.subject_id == subject_id and a.outcome is ApprovalOutcome.GRANTED
        ]

    # --------------------------------------------------------------- invariants
    @model_validator(mode="after")
    def _integrity(self) -> DecisionObject:
        errors: list[str] = []
        _check_unique(errors, "objective", [o.objective_id for o in self.objectives])
        _check_unique(errors, "stakeholder", [s.stakeholder_id for s in self.stakeholders])
        _check_unique(errors, "constraint", [c.constraint_id for c in self.constraints])
        _check_unique(errors, "assumption", [a.assumption_id for a in self.assumptions])
        _check_unique(errors, "evidence", [e.evidence_id for e in self.evidence])
        _check_unique(errors, "claim", [c.claim_id for c in self.claims])
        _check_unique(errors, "hypothesis", [h.hypothesis_id for h in self.hypotheses])
        _check_unique(errors, "criterion", [c.criterion_id for c in self.criteria])
        _check_unique(errors, "option", [o.option_id for o in self.options])
        _check_unique(errors, "analysis", [a.analysis_id for a in self.analyses])
        _check_unique(errors, "recommendation", [r.recommendation_id for r in self.recommendations])
        _check_unique(errors, "risk", [r.risk_id for r in self.risks])
        _check_unique(errors, "approval", [a.approval_id for a in self.approvals])
        _check_unique(errors, "execution", [e.execution_id for e in self.executions])

        ev = {e.evidence_id for e in self.evidence}
        objectives = {o.objective_id for o in self.objectives}
        constraints = {c.constraint_id for c in self.constraints}
        assumptions = {a.assumption_id for a in self.assumptions}
        criteria = {c.criterion_id for c in self.criteria}
        options = {o.option_id for o in self.options}
        analyses = {a.analysis_id for a in self.analyses}
        recs = {r.recommendation_id for r in self.recommendations}
        risks = {r.risk_id for r in self.risks}
        hyps = {h.hypothesis_id for h in self.hypotheses}
        claims = {c.claim_id for c in self.claims}
        executions = {e.execution_id for e in self.executions}
        requirements = {r.requirement_id for r in self.approval_requirements}
        success = {s.criterion_id for s in self.success_criteria}

        def need(ref: str | None, pool: set[str], where: str) -> None:
            if ref is not None and ref not in pool:
                errors.append(f"{where} references unknown id '{ref}'")

        for e in self.evidence:
            for d in e.derived_from:
                need(d, ev, f"evidence {e.evidence_id}.derived_from")
        for a in self.assumptions:
            for d in a.evidence_ids:
                need(d, ev, f"assumption {a.assumption_id}")
        for c in self.claims:
            for d in (*c.supporting_evidence_ids, *c.contradicting_evidence_ids):
                need(d, ev, f"claim {c.claim_id}")
        for h in self.hypotheses:
            need(h.parent_id, hyps, f"hypothesis {h.hypothesis_id}.parent_id")
            for d in h.evidence_ids:
                need(d, ev, f"hypothesis {h.hypothesis_id}")
        for cr in self.criteria:
            need(cr.objective_id, objectives, f"criterion {cr.criterion_id}")
        for o in self.options:
            for s in o.scores:
                need(s.criterion_id, criteria, f"option {o.option_id} score")
                need(s.analysis_id, analyses, f"option {o.option_id} score")
                for d in s.evidence_ids:
                    need(d, ev, f"option {o.option_id} score")
                for d in s.assumption_ids:
                    need(d, assumptions, f"option {o.option_id} score")
            for d in o.violates_constraint_ids:
                need(d, constraints, f"option {o.option_id}")
            for d in o.risk_ids:
                need(d, risks, f"option {o.option_id}")
        for an in self.analyses:
            for d in an.evidence_ids:
                need(d, ev, f"analysis {an.analysis_id}")
        for r in self.recommendations:
            need(r.option_id, options, f"recommendation {r.recommendation_id}")
            for d in r.analysis_ids:
                need(d, analyses, f"recommendation {r.recommendation_id}")
            for d in r.claim_ids:
                need(d, claims, f"recommendation {r.recommendation_id}")
        subjects = recs | executions
        for req in self.approval_requirements:
            need(req.subject_id, subjects, f"approval requirement {req.requirement_id}")
        for ap in self.approvals:
            need(ap.subject_id, subjects, f"approval {ap.approval_id}")
            need(ap.requirement_id, requirements, f"approval {ap.approval_id}")
        approvals = {a.approval_id: a for a in self.approvals}
        for ex in self.executions:
            need(ex.authorised_by_approval_id, set(approvals), f"execution {ex.execution_id}")
            for d in ex.output_evidence_ids:
                need(d, ev, f"execution {ex.execution_id}")
            if ex.effect is not Effect.READ and ex.status is not ExecutionStatus.PLANNED:
                ap_id = ex.authorised_by_approval_id
                approval = approvals.get(ap_id) if ap_id else None
                if approval is None or approval.outcome is not ApprovalOutcome.GRANTED:
                    errors.append(
                        f"execution {ex.execution_id} has effect '{ex.effect.value}' "
                        "but no granted approval authorises it"
                    )
        for sc in self.success_criteria:
            need(sc.objective_id, objectives, f"success criterion {sc.criterion_id}")
        for ob in self.outcomes:
            need(ob.success_criterion_id, success, f"outcome {ob.observation_id}")
            need(ob.evidence_id, ev, f"outcome {ob.observation_id}")

        if self.status in _POST_APPROVAL and not any(
            self.granted_approvals_for(r.recommendation_id) for r in self.recommendations
        ):
            errors.append(
                f"status '{self.status.value}' requires a granted human approval "
                "of a recommendation"
            )
        if errors:
            raise ValueError("Decision object integrity errors: " + "; ".join(errors))
        return self


def _check_unique(errors: list[str], label: str, ids: list[str]) -> None:
    seen: set[str] = set()
    for i in ids:
        if i in seen:
            errors.append(f"duplicate {label} id '{i}'")
        seen.add(i)
