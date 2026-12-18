"""Milestone 1 example: hub turnaround delays (synthetic data only).

Run with ``python -m orgx.examples.airline_turnaround``. Every number is generated from a
fixed seed; the organisation, data and costs are fictitious.

The example walks the ten milestone steps:

1. structure the problem (``frame``)            6. generate/compare options (MCDA)
2. objectives and constraints                   7. structured decision record
3. register available evidence                  8. technical requirements
4. identify missing evidence                    9. measurable success criteria
5. select a method                             10. required human approvals
"""

from __future__ import annotations

import csv
import io
import random
import statistics

from orgx.domain import (
    KPI,
    Actor,
    ActorKind,
    Assumption,
    Constraint,
    ConstraintCategory,
    ConstraintKind,
    Criterion,
    CriterionScore,
    DecisionObject,
    Direction,
    EvidenceKind,
    EvidenceRecord,
    Objective,
    Option,
    Organisation,
    ProblemStatement,
    Reversibility,
    Risk,
    RiskLevel,
    ScoreBasis,
    SourceRef,
    Stakeholder,
    StakeholderRole,
    SuccessCriterion,
    utc_now,
)
from orgx.evidence import EvidenceRegistry
from orgx.governance import RiskFactors
from orgx.methods import ProblemProfile, ProblemType, mmc
from orgx.workflows import (
    DecisionBrief,
    EvidenceNeed,
    apply_governance,
    attach_evidence,
    attach_queueing,
    choose_method,
    derive_technical_requirements,
    frame,
    propose_analysis,
    recommend,
    render_markdown,
    run_mcda,
    set_option_scores,
)

SEED = 20261218
ANALYST_AGENT = Actor(actor_id="agent-orgx", kind=ActorKind.AGENT, role="orgx_analyst")
SYSTEM = Actor(actor_id="sys-orgx", kind=ActorKind.SYSTEM, role="orgx_runtime")


def synthetic_turnaround_data(seed: int = SEED, n: int = 2000) -> tuple[bytes, bytes]:
    """Return (arrivals CSV, service-times CSV) generated from ``seed``.

    Arrivals follow a Poisson process at 4.8 aircraft/hour; crew service times are
    exponential with mean 30 minutes. These parameters are fictitious.
    """
    rng = random.Random(seed)
    arrivals = io.StringIO()
    service = io.StringIO()
    aw, sw = csv.writer(arrivals), csv.writer(service)
    aw.writerow(["turn_id", "interarrival_minutes"])
    sw.writerow(["turn_id", "service_minutes"])
    for i in range(n):
        aw.writerow([i, round(rng.expovariate(4.8 / 60), 3)])
        sw.writerow([i, round(rng.expovariate(1 / 30), 3)])
    return arrivals.getvalue().encode(), service.getvalue().encode()


def _column_mean(content: bytes, column: str) -> float:
    rows = csv.DictReader(io.StringIO(content.decode()))
    return statistics.fmean(float(r[column]) for r in rows)


def build_brief() -> DecisionBrief:
    """Steps 1-2 and 9: the structured problem, objectives, constraints and success criteria."""
    delay_kpi = KPI(
        kpi_id="kpi-wait",
        name="Mean wait for a ground crew",
        unit="minutes per turnaround",
        direction=Direction.MINIMISE,
    )
    return DecisionBrief(
        organisation=Organisation(
            organisation_id="org-demo-air",
            name="Demo Air (fictitious)",
            sector="Aviation",
            strategic_priorities=("On-time performance", "Cost discipline"),
        ),
        problem=ProblemStatement(
            statement=(
                "Aircraft at the hub wait too long for a ground-handling crew, which delays "
                "turnarounds and knocks on to departures."
            ),
            decision_question="How should the hub reduce waiting for ground crews?",
            decision_owner="Head of Hub Operations",
            horizon="Next summer schedule",
            problem_type="capacity_waiting",
        ),
        objectives=(
            Objective(
                objective_id="obj-wait",
                statement="Reduce mean crew wait per turnaround",
                kpi=delay_kpi,
                baseline=None,  # no measured baseline exists; the queue model is not one
                target=5.0,
            ),
        ),
        stakeholders=(
            Stakeholder(
                stakeholder_id="sh-hub",
                name="Head of Hub Operations",
                role=StakeholderRole.ACCOUNTABLE,
                influence=5,
            ),
            Stakeholder(
                stakeholder_id="sh-ground",
                name="Ground handling teams",
                role=StakeholderRole.CONSULTED,
                interests=("workload", "safety"),
            ),
            Stakeholder(
                stakeholder_id="sh-finance",
                name="Finance",
                role=StakeholderRole.CONSULTED,
                interests=("annual cost",),
            ),
        ),
        constraints=(
            Constraint(
                constraint_id="con-safety",
                statement="Minimum ground times and safety procedures are not reduced",
                kind=ConstraintKind.HARD,
                category=ConstraintCategory.SAFETY,
            ),
            Constraint(
                constraint_id="con-budget",
                statement="Additional annual cost below 400k (fictitious currency)",
                kind=ConstraintKind.HARD,
                category=ConstraintCategory.BUDGET,
            ),
        ),
        assumptions=(
            Assumption(
                assumption_id="asm-poisson",
                statement="Turnaround demand is approximately Poisson in peak hours",
                rationale="Standard first approximation; to be tested on real data",
                confidence=0.6,
            ),
            Assumption(
                assumption_id="asm-seq-gain",
                statement="Re-sequencing stands raises effective crew service rate by 10%",
                rationale="Expert estimate; no measurement exists",
                confidence=0.4,
            ),
        ),
        criteria=(
            Criterion(
                criterion_id="crit-wait",
                name="Mean crew wait (minutes)",
                direction=Direction.MINIMISE,
                weight=0.5,
                unit="minutes",
                objective_id="obj-wait",
            ),
            Criterion(
                criterion_id="crit-cost",
                name="Additional annual cost (k)",
                direction=Direction.MINIMISE,
                weight=0.3,
                unit="k",
            ),
            Criterion(
                criterion_id="crit-time",
                name="Time to implement (weeks)",
                direction=Direction.MINIMISE,
                weight=0.2,
                unit="weeks",
            ),
        ),
        options=(
            Option(option_id="opt-status-quo", title="Status quo (no change)", is_status_quo=True),
            Option(
                option_id="opt-add-crew",
                title="Add a fourth ground crew",
                reversibility=Reversibility.COSTLY_TO_REVERSE,
                risk_ids=("rsk-staffing",),
            ),
            Option(
                option_id="opt-resequence",
                title="Re-sequence stand allocation",
                risk_ids=("rsk-adoption",),
            ),
            Option(
                option_id="opt-cut-buffer",
                title="Shorten minimum ground time",
                violates_constraint_ids=("con-safety",),
            ),
        ),
        risks=(
            Risk(
                risk_id="rsk-staffing",
                description="New crew cannot be recruited in time",
                likelihood=RiskLevel.MEDIUM,
                impact=RiskLevel.MEDIUM,
                mitigation="Temporary contract staff",
            ),
            Risk(
                risk_id="rsk-adoption",
                description="Re-sequencing rules not followed",
                likelihood=RiskLevel.MEDIUM,
                impact=RiskLevel.LOW,
                mitigation="Pilot on one pier first",
            ),
        ),
        success_criteria=(
            SuccessCriterion(
                criterion_id="sc-wait",
                objective_id="obj-wait",
                metric="Mean crew wait per turnaround (minutes)",
                direction=Direction.MINIMISE,
                target=5.0,
                measurement_method="Crew dispatch timestamps vs. on-block time",
                window="8 peak weeks after go-live",
            ),
        ),
        evidence_needs=(
            EvidenceNeed(
                need_id="need-arrivals",
                description="Peak-hour turnaround arrivals",
                candidate_evidence_ids=("ev-arrivals",),
                affects=("crit-wait",),
            ),
            EvidenceNeed(
                need_id="need-service",
                description="Crew service-time records",
                candidate_evidence_ids=("ev-service",),
                affects=("crit-wait",),
            ),
            EvidenceNeed(
                need_id="need-cost",
                description="Fully loaded cost of one crew",
                candidate_evidence_ids=("ev-crew-cost",),
                affects=("crit-cost",),
            ),
            EvidenceNeed(
                need_id="need-vendor",
                description="Vendor quote for stand re-sequencing",
                candidate_evidence_ids=("ev-vendor-quote",),
                affects=("opt-resequence", "crit-cost"),
                priority=RiskLevel.HIGH,
                suggested_source="Procurement",
            ),
            EvidenceNeed(
                need_id="need-safety-case",
                description="Safety assessment for shortened minimum ground time",
                candidate_evidence_ids=("ev-safety-case",),
                affects=("opt-cut-buffer",),
                priority=RiskLevel.HIGH,
                suggested_source="Safety department",
            ),
        ),
    )


def build_example() -> DecisionObject:
    """Run all ten milestone steps and return the resulting decision object."""
    brief = build_brief()
    decision = frame(brief, decision_id="dec-demo-turnaround")  # steps 1-2, 9

    # Step 3: register available (synthetic) evidence with provenance and hashes.
    arrivals_csv, service_csv = synthetic_turnaround_data()
    now = utc_now()
    registry = EvidenceRegistry()
    registry.register(
        EvidenceRecord(
            evidence_id="ev-arrivals",
            title="Peak-hour turnaround arrivals (synthetic)",
            kind=EvidenceKind.DATASET,
            source=SourceRef(
                system="orgx.examples", locator="synthetic://arrivals.csv", version=f"seed={SEED}"
            ),
            registered_by=SYSTEM,
            registered_at=now,
            synthetic=True,
            process_version="turnaround-sop-v3",
            observation_version="dispatch-log-v1",
            limitations=("Generated from a Poisson process; not real operations data.",),
        ),
        content=arrivals_csv,
    )
    registry.register(
        EvidenceRecord(
            evidence_id="ev-service",
            title="Crew service times (synthetic)",
            kind=EvidenceKind.DATASET,
            source=SourceRef(
                system="orgx.examples", locator="synthetic://service.csv", version=f"seed={SEED}"
            ),
            registered_by=SYSTEM,
            registered_at=now,
            synthetic=True,
            process_version="turnaround-sop-v3",
            observation_version="dispatch-log-v1",
            limitations=("Exponential service times assumed by construction.",),
        ),
        content=service_csv,
    )
    lam = 60 / _column_mean(arrivals_csv, "interarrival_minutes")  # aircraft per hour
    mu = 60 / _column_mean(service_csv, "service_minutes")  # turnarounds per crew-hour
    rates = f"lambda={lam:.4f}/h, mu={mu:.4f}/h".encode()
    registry.register(
        EvidenceRecord(
            evidence_id="ev-rates",
            title="Estimated arrival and service rates",
            kind=EvidenceKind.COMPUTATION,
            source=SourceRef(system="orgx.examples", locator="mean of synthetic columns"),
            registered_by=SYSTEM,
            registered_at=now,
            synthetic=True,
            derived_from=("ev-arrivals", "ev-service"),
        ),
        content=rates,
    )
    registry.register(
        EvidenceRecord(
            evidence_id="ev-crew-cost",
            title="Fully loaded annual cost of one crew (synthetic)",
            kind=EvidenceKind.DOCUMENT,
            source=SourceRef(system="orgx.examples", locator="synthetic://finance/crew-cost"),
            registered_by=SYSTEM,
            registered_at=now,
            synthetic=True,
        ),
        content=b"crew_cost_k=310",
    )
    decision = attach_evidence(decision, registry.records(), brief.evidence_needs)  # step 4

    # Step 5: method selection from a problem profile.
    profile = ProblemProfile(
        problem_types=(ProblemType.DISCRETE_CHOICE, ProblemType.CAPACITY_WAITING),
        available_inputs=(
            "options",
            "criteria with weights and direction",
            "score matrix",
            "arrival rate",
            "service rate per server",
            "number of servers",
        ),
    )
    decision = choose_method(decision, profile)

    # Computed queueing analyses feed the wait criterion.
    base = mmc(lam, mu, 3)
    plus_crew = mmc(lam, mu, 4)
    reseq = mmc(lam, mu * 1.10, 3)
    for label, res in (
        ("Status quo, 3 crews", base),
        ("Add one crew, 4 crews", plus_crew),
        ("Re-sequenced stands, 3 crews, +10% service rate", reseq),
    ):
        decision = attach_queueing(decision, res, label, ANALYST_AGENT, ("ev-rates",))
    q_ids = [a.analysis_id for a in decision.analyses if a.method_id == "queueing.mmc"]

    # Step 6: options with explicit score bases.
    def wait(minutes_h: float) -> float:
        return round(minutes_h * 60, 3)

    scores = {
        "opt-status-quo": (
            CriterionScore(
                criterion_id="crit-wait",
                value=wait(base.mean_wait),
                basis=ScoreBasis.COMPUTED,
                analysis_id=q_ids[0],
            ),
            CriterionScore(
                criterion_id="crit-cost",
                value=0,
                basis=ScoreBasis.EVIDENCE,
                evidence_ids=("ev-crew-cost",),
                note="No added cost",
            ),
            CriterionScore(criterion_id="crit-time", value=0, basis=ScoreBasis.EXPERT_JUDGEMENT),
        ),
        "opt-add-crew": (
            CriterionScore(
                criterion_id="crit-wait",
                value=wait(plus_crew.mean_wait),
                basis=ScoreBasis.COMPUTED,
                analysis_id=q_ids[1],
            ),
            CriterionScore(
                criterion_id="crit-cost",
                value=310,
                basis=ScoreBasis.EVIDENCE,
                evidence_ids=("ev-crew-cost",),
            ),
            CriterionScore(
                criterion_id="crit-time",
                value=12,
                basis=ScoreBasis.EXPERT_JUDGEMENT,
                note="Recruit and train",
            ),
        ),
        "opt-resequence": (
            CriterionScore(
                criterion_id="crit-wait",
                value=wait(reseq.mean_wait),
                basis=ScoreBasis.COMPUTED,
                analysis_id=q_ids[2],
                assumption_ids=("asm-seq-gain",),
                note="Computed, but conditional on an unmeasured assumption",
            ),
            CriterionScore(
                criterion_id="crit-cost",
                value=120,
                basis=ScoreBasis.ASSUMED,
                note="Vendor quote missing",
            ),
            CriterionScore(criterion_id="crit-time", value=8, basis=ScoreBasis.EXPERT_JUDGEMENT),
        ),
        "opt-cut-buffer": (
            CriterionScore(
                criterion_id="crit-wait",
                value=wait(base.mean_wait),
                basis=ScoreBasis.ASSUMED,
                note="Does not change crew waiting",
            ),
            CriterionScore(criterion_id="crit-cost", value=0, basis=ScoreBasis.ASSUMED),
            CriterionScore(criterion_id="crit-time", value=2, basis=ScoreBasis.ASSUMED),
        ),
    }
    decision = set_option_scores(decision, scores)
    decision = run_mcda(decision, ANALYST_AGENT)
    decision = propose_analysis(
        decision,
        "forecasting.time_series",
        "Forecast next-summer peak arrivals to check that the chosen capacity stays "
        "stable under demand growth.",
    )

    # Step 7 (record) + recommendation as advice only.
    mcda = next(a for a in decision.analyses if a.method_id == "mcda.weighted_sum")
    sens = next(a for a in decision.analyses if a.method_id == "sensitivity.weights")
    leader = mcda.outputs["ranking"][0]
    leader_scores = next(o for o in decision.options if o.option_id == leader).scores
    weak = sorted(
        s.criterion_id
        for s in leader_scores
        if s.basis is not ScoreBasis.COMPUTED or s.assumption_ids
    )
    rationale = f"Ranks first in the weighted-sum analysis. {sens.summary}"
    if weak:
        rationale += (
            " Its scores on " + ", ".join(weak) + " rest on assumptions or "
            "judgement rather than measurement, so this is provisional."
        )
    decision = recommend(
        decision,
        leader,
        rationale=rationale,
        actor=ANALYST_AGENT,
        analysis_ids=(mcda.analysis_id, sens.analysis_id),
        conditions=(
            "Validate the Poisson-arrival assumption on real dispatch data before committing.",
            "Obtain the missing vendor quote so the re-sequencing option is fairly costed.",
        ),
    )

    # Step 10: governance. Aviation ground operations are a regulated domain.
    decision = apply_governance(
        decision,
        RiskFactors(
            financial_exposure=310_000,
            reversibility=Reversibility.COSTLY_TO_REVERSE,
            regulated_domain=True,
        ),
    )
    return derive_technical_requirements(decision)  # step 8


def main() -> None:
    """Print the decision record as Markdown."""
    print(render_markdown(build_example()))


if __name__ == "__main__":
    main()
