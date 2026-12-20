"""Business-to-technology workflow: from a structured brief to a governed decision record.

The workflow is deterministic. It does **not** read free text or invent options: turning a
leader's prose into a :class:`DecisionBrief` is the job of a human analyst or an agent
using the OrgX skill. What the workflow guarantees is that the resulting decision record
separates computed results from proposals, records gaps, and cannot be approved without
the required human approvals.

Steps (each is a public function and can be used on its own):

1. :func:`frame` - build a draft decision and record structural information gaps.
2. :func:`attach_evidence` - register evidence and record unmet evidence needs.
3. :func:`choose_method` - select a method and record missing inputs.
4. :func:`run_mcda` / :func:`attach_queueing` / :func:`propose_analysis` - compute or
   propose analyses.
5. :func:`recommend` - author a recommendation (never an approval).
6. :func:`apply_governance` - assign a risk tier and derive approval requirements.
7. :func:`derive_technical_requirements` - list implementation requirements.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from pydantic import Field

from orgx.domain.actors import Actor
from orgx.domain.base import Identifier, OrgXModel, Text, new_id, utc_now
from orgx.domain.context import (
    Assumption,
    Constraint,
    ConstraintKind,
    Objective,
    Organisation,
    Stakeholder,
    StakeholderRole,
)
from orgx.domain.decision import (
    AnalysisResult,
    Criterion,
    CriterionScore,
    DecisionObject,
    ExecutionMode,
    InformationGap,
    MethodSelection,
    Option,
    ProblemStatement,
    Recommendation,
    RequirementCategory,
    Risk,
    RiskLevel,
    RiskTier,
    SuccessCriterion,
    TechnicalRequirement,
)
from orgx.domain.evidence import EvidenceRecord, Sensitivity
from orgx.evidence.registry import sha256_json
from orgx.governance.policy import ApprovalPolicy, derive_approval_requirements
from orgx.governance.risk import RiskFactors, RiskPolicy, classify_risk_tier
from orgx.methods.catalogue import get_method
from orgx.methods.mcda import score_matrix, weighted_sum
from orgx.methods.queueing import MMCResult
from orgx.methods.selection import ProblemProfile, SelectionWeights, select_methods
from orgx.methods.sensitivity import weight_sensitivity

_IMPL = "orgx"


def _impl(name: str) -> str:
    from orgx import __version__

    return f"{name} ({_IMPL} {__version__})"


class EvidenceNeed(OrgXModel):
    """Evidence the analysis needs; satisfied when any candidate evidence id is registered."""

    need_id: Identifier
    description: Text
    candidate_evidence_ids: tuple[Identifier, ...] = ()
    affects: tuple[Identifier, ...] = ()
    priority: RiskLevel = RiskLevel.MEDIUM
    suggested_source: str = ""


class DecisionBrief(OrgXModel):
    """Structured statement of an organisational problem."""

    organisation: Organisation
    problem: ProblemStatement
    objectives: tuple[Objective, ...] = ()
    stakeholders: tuple[Stakeholder, ...] = ()
    constraints: tuple[Constraint, ...] = ()
    assumptions: tuple[Assumption, ...] = ()
    criteria: tuple[Criterion, ...] = ()
    options: tuple[Option, ...] = ()
    risks: tuple[Risk, ...] = ()
    success_criteria: tuple[SuccessCriterion, ...] = ()
    evidence_needs: tuple[EvidenceNeed, ...] = ()
    add_status_quo: bool = Field(
        default=True, description="Add a 'do nothing' baseline option if none is present."
    )


def _gap(
    description: str,
    affects: Iterable[str] = (),
    priority: RiskLevel = RiskLevel.MEDIUM,
    source: str = "",
) -> InformationGap:
    return InformationGap(
        gap_id=new_id("gap"),
        description=description,
        affects=tuple(affects),
        priority=priority,
        suggested_source=source,
    )


def _update(decision: DecisionObject, **changes: Any) -> DecisionObject:
    data = decision.model_dump()
    data.update(changes)
    data["revision"] = decision.revision + 1
    return DecisionObject.model_validate(data)


# --------------------------------------------------------------------------- step 1
def frame(brief: DecisionBrief, decision_id: str | None = None) -> DecisionObject:
    """Create a draft decision from ``brief`` and record structural gaps."""
    gaps: list[InformationGap] = []
    if not brief.objectives:
        gaps.append(_gap("No business objective is stated.", priority=RiskLevel.HIGH))
    for o in brief.objectives:
        if not o.is_measurable:
            missing = [
                n
                for n, v in (("KPI", o.kpi), ("baseline", o.baseline), ("target", o.target))
                if v is None
            ]
            gaps.append(
                _gap(
                    f"Objective '{o.objective_id}' has no measured {', '.join(missing)}.",
                    [o.objective_id],
                    RiskLevel.HIGH,
                )
            )
    if not brief.problem.decision_owner:
        gaps.append(_gap("No decision owner is named.", priority=RiskLevel.HIGH))
    if not any(s.role is StakeholderRole.ACCOUNTABLE for s in brief.stakeholders):
        gaps.append(_gap("No accountable stakeholder is identified."))
    if not any(c.kind is ConstraintKind.HARD for c in brief.constraints):
        gaps.append(
            _gap("No hard constraints are stated; confirm none apply.", priority=RiskLevel.LOW)
        )
    if not brief.success_criteria:
        gaps.append(_gap("No measurable success criteria are defined.", priority=RiskLevel.HIGH))
    if not brief.criteria:
        gaps.append(_gap("No decision criteria are defined."))

    options = list(brief.options)
    if brief.add_status_quo and not any(o.is_status_quo for o in options):
        options.insert(
            0,
            Option(
                option_id="opt-status-quo",
                title="Status quo (no change)",
                description="Baseline added by OrgX so alternatives are compared against "
                "doing nothing. Scores must be supplied like any other option.",
                is_status_quo=True,
            ),
        )
    if len([o for o in options if not o.is_status_quo]) < 2:
        gaps.append(_gap("Fewer than two non-baseline options; consider generating more."))

    return DecisionObject(
        decision_id=decision_id or new_id("dec"),
        created_at=utc_now(),
        organisation=brief.organisation,
        problem=brief.problem,
        objectives=brief.objectives,
        stakeholders=brief.stakeholders,
        constraints=brief.constraints,
        assumptions=brief.assumptions,
        criteria=brief.criteria,
        options=tuple(options),
        risks=brief.risks,
        success_criteria=brief.success_criteria,
        information_gaps=tuple(gaps),
    )


# --------------------------------------------------------------------------- step 2
def attach_evidence(
    decision: DecisionObject,
    records: Iterable[EvidenceRecord],
    needs: Iterable[EvidenceNeed] = (),
) -> DecisionObject:
    """Add evidence records and record a gap for every unmet evidence need."""
    evidence = (*decision.evidence, *records)
    ids = {e.evidence_id for e in evidence}
    gaps = list(decision.information_gaps)
    for need in needs:
        if not any(c in ids for c in need.candidate_evidence_ids):
            gaps.append(
                _gap(
                    f"Missing evidence: {need.description}",
                    need.affects,
                    need.priority,
                    need.suggested_source,
                )
            )
    return _update(decision, evidence=evidence, information_gaps=tuple(gaps))


# --------------------------------------------------------------------------- step 3
def choose_method(
    decision: DecisionObject,
    profile: ProblemProfile,
    weights: SelectionWeights | None = None,
) -> DecisionObject:
    """Select the top-ranked method for ``profile`` and record its missing inputs.

    ``weights`` overrides the default selection weights (see :class:`SelectionWeights`).
    """
    candidates = select_methods(profile, weights)
    if not candidates:
        raise ValueError("No catalogued method fits the problem profile.")
    best = candidates[0]
    selection = MethodSelection(
        method_id=best.method.method_id,
        rationale=best.rationale,
        alternatives_considered=tuple(c.method.method_id for c in candidates[1:]),
        missing_inputs=best.missing_inputs,
        implemented_in_orgx=best.method.implemented,
    )
    gaps = list(decision.information_gaps)
    for missing in best.missing_inputs:
        gaps.append(
            _gap(
                f"Method '{best.method.method_id}' needs input: {missing}", priority=RiskLevel.HIGH
            )
        )
    return _update(decision, method=selection, information_gaps=tuple(gaps))


# --------------------------------------------------------------------------- step 4
def set_option_scores(
    decision: DecisionObject, scores: Mapping[str, Sequence[CriterionScore]]
) -> DecisionObject:
    """Replace the scores of the named options (other options are unchanged)."""
    unknown = set(scores) - {o.option_id for o in decision.options}
    if unknown:
        raise ValueError(f"Unknown option ids: {sorted(unknown)}")
    options = tuple(
        o.model_copy(update={"scores": tuple(scores[o.option_id])}) if o.option_id in scores else o
        for o in decision.options
    )
    return _update(decision, options=options)


def run_mcda(decision: DecisionObject, actor: Actor, steps: int = 100) -> DecisionObject:
    """Run weighted-sum MCDA and weight sensitivity on the decision's options.

    Options that violate a hard constraint are excluded before ranking. Both analyses are
    recorded as ``computed`` with a hash of their inputs.
    """
    hard = {c.constraint_id for c in decision.constraints if c.kind is ConstraintKind.HARD}
    excluded = {
        o.option_id: "violates hard constraint(s): "
        + ", ".join(sorted(set(o.violates_constraint_ids) & hard))
        for o in decision.options
        if set(o.violates_constraint_ids) & hard
    }
    matrix = score_matrix(decision.options)
    inputs: dict[str, Any] = {
        "criteria": [c.model_dump(mode="json") for c in decision.criteria],
        "matrix": matrix,
        "excluded": excluded,
    }
    result = weighted_sum(decision.criteria, matrix, excluded=excluded)
    now = utc_now()
    evidence_ids = tuple(
        sorted({e for o in decision.options for s in o.scores for e in s.evidence_ids})
    )
    mcda = AnalysisResult(
        analysis_id=new_id("ana"),
        method_id="mcda.weighted_sum",
        mode=ExecutionMode.COMPUTED,
        summary=f"Weighted-sum ranking: {' > '.join(result.ranking)}",
        inputs=inputs,
        outputs=result.model_dump(mode="json"),
        inputs_sha256=sha256_json(inputs),
        implementation=_impl("orgx.methods.mcda.weighted_sum"),
        executed_at=now,
        executed_by=actor,
        evidence_ids=evidence_ids,
        limitations=(
            "Assumes preferential independence and linear compensatory trade-offs.",
            "Min-max normalisation depends on the option set; adding options can change ranks.",
            "Ranking quality is bounded by the basis of each score (see score basis).",
        ),
    )
    sens = weight_sensitivity(decision.criteria, matrix, excluded=excluded, steps=steps)
    sens_inputs = {**inputs, "steps": steps}
    sensitivity = AnalysisResult(
        analysis_id=new_id("ana"),
        method_id="sensitivity.weights",
        mode=ExecutionMode.COMPUTED,
        summary=(
            f"Leader '{sens.base_leader}' is "
            + (
                "robust to any single-weight change."
                if sens.robust
                else "sensitive to some single-weight changes."
            )
        ),
        inputs=sens_inputs,
        outputs=sens.model_dump(mode="json"),
        inputs_sha256=sha256_json(sens_inputs),
        implementation=_impl("orgx.methods.sensitivity.weight_sensitivity"),
        executed_at=now,
        executed_by=actor,
        evidence_ids=evidence_ids,
        limitations=("One-at-a-time sweep; joint weight changes are not explored.",),
    )
    return _update(decision, analyses=(*decision.analyses, mcda, sensitivity))


def attach_queueing(
    decision: DecisionObject,
    result: MMCResult,
    label: str,
    actor: Actor,
    evidence_ids: Iterable[str] = (),
    time_unit: str = "hours",
) -> DecisionObject:
    """Record an M/M/c computation as a ``computed`` analysis.

    ``time_unit`` names the unit implied by the rates (e.g. rates per hour -> hours).
    """
    inputs = {
        "arrival_rate": result.arrival_rate,
        "service_rate": result.service_rate,
        "servers": result.servers,
        "label": label,
        "time_unit": time_unit,
    }
    analysis = AnalysisResult(
        analysis_id=new_id("ana"),
        method_id="queueing.mmc",
        mode=ExecutionMode.COMPUTED,
        summary=(
            f"{label}: utilisation {result.utilisation:.2f}, "
            f"mean wait {result.mean_wait:.3f} {time_unit}"
        ),
        inputs=inputs,
        outputs=result.model_dump(mode="json"),
        inputs_sha256=sha256_json(inputs),
        implementation=_impl("orgx.methods.queueing.mmc"),
        executed_at=utc_now(),
        executed_by=actor,
        evidence_ids=tuple(evidence_ids),
        limitations=get_method("queueing.mmc").key_assumptions,
    )
    return _update(decision, analyses=(*decision.analyses, analysis))


def propose_analysis(decision: DecisionObject, method_id: str, summary: str) -> DecisionObject:
    """Record an analysis that is specified but **not run** (``mode == proposed``)."""
    spec = get_method(method_id)
    analysis = AnalysisResult(
        analysis_id=new_id("ana"),
        method_id=method_id,
        mode=ExecutionMode.PROPOSED,
        summary=summary,
        inputs={"required_inputs": list(spec.required_inputs)},
        limitations=("Not executed. No results exist for this analysis.",),
    )
    return _update(decision, analyses=(*decision.analyses, analysis))


# --------------------------------------------------------------------------- step 5
def recommend(
    decision: DecisionObject,
    option_id: str,
    rationale: str,
    actor: Actor,
    analysis_ids: Iterable[str] = (),
    confidence: float | None = None,
    conditions: Iterable[str] = (),
    claim_ids: Iterable[str] = (),
) -> DecisionObject:
    """Append a recommendation. This never approves anything.

    ``claim_ids`` cites the claims the recommendation relies on (for example the
    business-impact claims of a technology-to-business translation).
    """
    rec = Recommendation(
        recommendation_id=new_id("rec"),
        option_id=option_id,
        rationale=rationale,
        authored_by=actor,
        authored_at=utc_now(),
        analysis_ids=tuple(analysis_ids),
        confidence=confidence,
        conditions=tuple(conditions),
        claim_ids=tuple(claim_ids),
    )
    return _update(decision, recommendations=(*decision.recommendations, rec))


# --------------------------------------------------------------------------- step 6
def apply_governance(
    decision: DecisionObject,
    factors: RiskFactors,
    policy: ApprovalPolicy | None = None,
    risk_policy: RiskPolicy | None = None,
) -> DecisionObject:
    """Classify the risk tier and derive approval requirements.

    ``policy`` maps tiers to approving roles; ``risk_policy`` sets the thresholds and
    factor tiers used to classify the decision (see :class:`RiskPolicy`).
    """
    assessment = classify_risk_tier(factors, policy=risk_policy)
    tiered = _update(decision, risk_tier=assessment.tier)
    reqs = derive_approval_requirements(tiered, policy)
    return _update(tiered, approval_requirements=reqs)


# --------------------------------------------------------------------------- step 7
def derive_technical_requirements(decision: DecisionObject) -> DecisionObject:
    """Derive implementation requirements from gaps, method, success criteria and governance.

    Rules (all produced with status ``proposed``):

    * each evidence gap -> a DATA requirement to acquire or connect the source;
    * the selected method -> a COMPUTATION requirement naming the implementation;
    * each success criterion -> a MONITORING requirement to instrument the metric;
    * personal or confidential evidence -> a SECURITY requirement;
    * risk tier medium or above -> a GOVERNANCE requirement for approval workflow.
    """
    reqs: list[TechnicalRequirement] = []

    def add(category: RequirementCategory, statement: str, derived: Iterable[str] = ()) -> None:
        reqs.append(
            TechnicalRequirement(
                requirement_id=f"tr-{len(reqs) + 1:03d}",
                category=category,
                statement=statement,
                derived_from=tuple(derived),
            )
        )

    for gap in decision.information_gaps:
        if gap.description.startswith("Missing evidence:"):
            src = f" (suggested source: {gap.suggested_source})" if gap.suggested_source else ""
            add(
                RequirementCategory.DATA,
                f"Acquire or connect data for: {gap.description[18:]}{src}",
                gap.affects,
            )
    if decision.method is not None:
        spec = get_method(decision.method.method_id)
        where = spec.implementation if spec.implemented else "an external, validated tool"
        dep = f"; requires {spec.optional_dependency}" if spec.optional_dependency else ""
        add(
            RequirementCategory.COMPUTATION,
            f"Run '{spec.name}' using {where}{dep}; record inputs hash and version.",
        )
    for sc in decision.success_criteria:
        base = f"baseline {sc.baseline:g}, " if sc.baseline is not None else ""
        add(
            RequirementCategory.MONITORING,
            f"Instrument '{sc.metric}' ({base}target {sc.target:g}, {sc.direction.value}) "
            f"measured by {sc.measurement_method}"
            + (f" over {sc.window}" if sc.window else "")
            + ".",
            (sc.criterion_id, sc.objective_id),
        )
    sensitive = [
        e.evidence_id
        for e in decision.evidence
        if e.sensitivity in (Sensitivity.PERSONAL, Sensitivity.CONFIDENTIAL)
    ]
    if sensitive:
        add(
            RequirementCategory.SECURITY,
            "Apply access control and data minimisation to confidential or personal evidence; "
            "store references and hashes rather than copies.",
            sensitive,
        )
    if decision.risk_tier in (RiskTier.MEDIUM, RiskTier.HIGH, RiskTier.CRITICAL):
        roles = sorted({r.required_role for r in decision.approval_requirements})
        add(
            RequirementCategory.GOVERNANCE,
            f"Route the recommendation through human approval by: {', '.join(roles)}; "
            "log approvals in the audit trail.",
        )
    return _update(decision, technical_requirements=(*decision.technical_requirements, *reqs))
