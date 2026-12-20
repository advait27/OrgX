"""Technology-to-business example: a checkout latency regression (synthetic data only).

Run with ``python -m orgx.examples.checkout_latency``. Every number is generated from a
fixed seed; the organisation, systems, data and costs are fictitious.

The example walks direction 2 of the translation:

1. a technical finding (p95 checkout latency rose after a release) with evidence;
2. the finding becomes a fact claim bound to the checkout process version;
3. business-impact claims interpret it (conversion and revenue at risk);
4. response options are scored on business criteria and ranked by MCDA;
5. a recommendation cites the claims; the same governance derives human approvals.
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
    BusinessProcess,
    Claim,
    ClaimKind,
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
from orgx.methods import ProblemProfile, ProblemType
from orgx.workflows import (
    DecisionBrief,
    FindingKind,
    TechnicalFinding,
    apply_governance,
    choose_method,
    derive_technical_requirements,
    finding_claim_id,
    frame_finding,
    interpret,
    recommend,
    render_markdown,
    run_mcda,
    set_option_scores,
)

SEED = 20261220
PROCESS_VERSION = "checkout-flow-v7"
ENGINEER = Actor(actor_id="u-sre", kind=ActorKind.HUMAN, role="site_reliability_engineer")
ANALYST_AGENT = Actor(actor_id="agent-orgx", kind=ActorKind.AGENT, role="orgx_analyst")
SYSTEM = Actor(actor_id="sys-orgx", kind=ActorKind.SYSTEM, role="orgx_runtime")


def synthetic_checkout_data(seed: int = SEED, n: int = 4000) -> tuple[bytes, bytes]:
    """Return (latency CSV, funnel CSV) for sessions before and after a release.

    Latencies are log-normal; conversion probability falls with latency by construction.
    """
    rng = random.Random(seed)
    latency = io.StringIO()
    funnel = io.StringIO()
    lw = csv.writer(latency)
    fw = csv.writer(funnel)
    lw.writerow(["period", "latency_ms"])
    fw.writerow(["period", "converted"])
    for period, median in (("before", 300.0), ("after", 700.0)):
        for _ in range(n):
            ms = rng.lognormvariate(0, 0.45) * median
            lw.writerow([period, f"{ms:.1f}"])
            p_convert = max(0.01, 0.042 - 0.000006 * ms)
            fw.writerow([period, int(rng.random() < p_convert)])
    return latency.getvalue().encode(), funnel.getvalue().encode()


def _p95(content: bytes, period: str) -> float:
    rows = csv.DictReader(io.StringIO(content.decode()))
    values = sorted(float(r["latency_ms"]) for r in rows if r["period"] == period)
    return statistics.quantiles(values, n=20)[-1]


def _conversion(content: bytes, period: str) -> float:
    rows = csv.DictReader(io.StringIO(content.decode()))
    return statistics.fmean(int(r["converted"]) for r in rows if r["period"] == period)


def build_brief(conversion_baseline: float | None = None) -> DecisionBrief:
    """The business frame: objectives, criteria, options and success criteria."""
    return DecisionBrief(
        organisation=Organisation(
            organisation_id="org-demo-shop",
            name="Demo Shop (fictitious)",
            sector="Online retail",
            processes=(
                BusinessProcess(
                    process_id="proc-checkout",
                    name="Web checkout",
                    version=PROCESS_VERSION,
                    owner="Head of E-commerce",
                ),
            ),
        ),
        problem=ProblemStatement(
            statement=(
                "Checkout pages became slower after the latest release, and the business "
                "needs to know what that costs and how to respond."
            ),
            decision_question="How should we respond to the checkout latency regression?",
            decision_owner="Head of E-commerce",
            horizon="Next 30 days",
            problem_type="discrete_choice",
        ),
        objectives=(
            Objective(
                objective_id="obj-conversion",
                statement="Restore checkout conversion",
                kpi=KPI(
                    kpi_id="kpi-conv",
                    name="Checkout conversion",
                    unit="share of sessions",
                    direction=Direction.MAXIMISE,
                ),
                baseline=conversion_baseline,
                target=0.0385,
            ),
        ),
        stakeholders=(
            Stakeholder(
                stakeholder_id="sh-ecom",
                name="Head of E-commerce",
                role=StakeholderRole.ACCOUNTABLE,
                influence=5,
            ),
            Stakeholder(
                stakeholder_id="sh-platform",
                name="Platform engineering",
                role=StakeholderRole.RESPONSIBLE,
                influence=4,
            ),
        ),
        criteria=(
            Criterion(
                criterion_id="crit-revenue",
                name="Monthly revenue at risk",
                direction=Direction.MINIMISE,
                weight=0.5,
                unit="EUR k / month",
                objective_id="obj-conversion",
            ),
            Criterion(
                criterion_id="crit-cost",
                name="One-off cost",
                direction=Direction.MINIMISE,
                weight=0.3,
                unit="EUR k",
            ),
            Criterion(
                criterion_id="crit-days",
                name="Days to relief",
                direction=Direction.MINIMISE,
                weight=0.2,
                unit="days",
            ),
        ),
        options=(
            Option(
                option_id="opt-rollback",
                title="Roll back the release",
                description="Revert to the previous checkout release; re-ship later.",
            ),
            Option(
                option_id="opt-cache",
                title="Add a pricing cache",
                description="Cache the pricing call introduced by the release.",
                reversibility=Reversibility.REVERSIBLE,
            ),
            Option(
                option_id="opt-scale",
                title="Scale the database tier",
                description="Add read replicas to absorb the extra queries.",
                reversibility=Reversibility.COSTLY_TO_REVERSE,
                risk_ids=("risk-cost-creep",),
            ),
        ),
        risks=(
            Risk(
                risk_id="risk-cost-creep",
                description="Infrastructure cost stays elevated after the fix.",
                likelihood=RiskLevel.MEDIUM,
                impact=RiskLevel.MEDIUM,
            ),
        ),
        success_criteria=(
            SuccessCriterion(
                criterion_id="sc-p95",
                objective_id="obj-conversion",
                metric="p95 checkout latency (ms)",
                direction=Direction.MINIMISE,
                target=700,
                measurement_method="APM percentile over all checkout sessions",
                window="7 days after the change",
            ),
        ),
    )


def build_example() -> DecisionObject:
    """Run the technology-to-business steps and return the decision object."""
    latency_csv, funnel_csv = synthetic_checkout_data()
    now = utc_now()
    registry = EvidenceRegistry()
    common = {
        "registered_by": SYSTEM,
        "registered_at": now,
        "synthetic": True,
        "process_version": PROCESS_VERSION,
    }
    registry.register(
        EvidenceRecord(
            evidence_id="ev-latency",
            title="Checkout latency before and after release (synthetic)",
            kind=EvidenceKind.SYSTEM_RECORD,
            source=SourceRef(
                system="apm", locator="synthetic://latency.csv", version=f"seed={SEED}"
            ),
            observation_version="apm-agent-2",
            **common,
        ),
        content=latency_csv,
    )
    registry.register(
        EvidenceRecord(
            evidence_id="ev-funnel",
            title="Checkout funnel outcomes before and after release (synthetic)",
            kind=EvidenceKind.DATASET,
            source=SourceRef(
                system="analytics", locator="synthetic://funnel.csv", version=f"seed={SEED}"
            ),
            observation_version="analytics-events-5",
            **common,
        ),
        content=funnel_csv,
    )
    p95_before, p95_after = _p95(latency_csv, "before"), _p95(latency_csv, "after")
    conv_before, conv_after = _conversion(funnel_csv, "before"), _conversion(funnel_csv, "after")
    summary = (
        f"p95_before={p95_before:.0f}ms p95_after={p95_after:.0f}ms "
        f"conv_before={conv_before:.4f} conv_after={conv_after:.4f}"
    ).encode()
    registry.register(
        EvidenceRecord(
            evidence_id="ev-summary",
            title="Latency percentiles and conversion rates by period",
            kind=EvidenceKind.COMPUTATION,
            source=SourceRef(system="orgx.examples", locator="percentiles and means of CSVs"),
            derived_from=("ev-latency", "ev-funnel"),
            **common,
        ),
        content=summary,
    )
    registry.register(
        EvidenceRecord(
            evidence_id="ev-revenue",
            title="Monthly checkout sessions and average order value (synthetic)",
            kind=EvidenceKind.DOCUMENT,
            source=SourceRef(system="finance", locator="synthetic://finance/checkout-volume"),
            registered_by=SYSTEM,
            registered_at=now,
            synthetic=True,
        ),
        content=b"sessions_per_month=1200000 aov_eur=58",
    )
    # The summary is derived from both datasets, so the finding carries all three.
    finding_evidence = tuple(registry.get(e) for e in ("ev-latency", "ev-funnel", "ev-summary"))
    finding = TechnicalFinding(
        finding_id="find-checkout-p95",
        title="Checkout p95 latency regression",
        statement=(
            f"p95 checkout latency rose from {p95_before:.0f} ms to {p95_after:.0f} ms "
            "after release 4.2."
        ),
        kind=FindingKind.PERFORMANCE,
        reported_by=ENGINEER,
        reported_at=now,
        evidence=finding_evidence,
        process_version=PROCESS_VERSION,
        affected_process_ids=("proc-checkout",),
    )

    brief = build_brief(conversion_baseline=round(conv_before, 4))
    decision = frame_finding(finding, brief, decision_id="dec-demo-checkout")

    # Business impact: interpretation claims citing evidence.
    sessions, aov = 1_200_000, 58.0
    revenue_at_risk_k = round((conv_before - conv_after) * sessions * aov / 1000, 1)
    decision = interpret(
        decision,
        (
            Claim(
                claim_id="clm-conversion-drop",
                statement=(
                    f"Checkout conversion fell from {conv_before:.2%} to {conv_after:.2%} in "
                    "the same period, consistent with the latency regression."
                ),
                kind=ClaimKind.INTERPRETATION,
                supporting_evidence_ids=("ev-funnel", "ev-summary"),
                process_version=PROCESS_VERSION,
                confidence=0.6,
            ),
            Claim(
                claim_id="clm-revenue-at-risk",
                statement=(
                    f"If the drop persists, about EUR {revenue_at_risk_k:g}k of monthly "
                    "revenue is at risk."
                ),
                kind=ClaimKind.INTERPRETATION,
                supporting_evidence_ids=("ev-summary", "ev-revenue"),
                confidence=0.5,
            ),
        ),
        evidence=(registry.get("ev-revenue"),),
    )

    decision = choose_method(
        decision,
        ProblemProfile(
            problem_types=(ProblemType.DISCRETE_CHOICE,),
            available_inputs=("options", "criteria with weights and direction", "score matrix"),
        ),
    )

    def revenue(share_recovered: float, basis: ScoreBasis) -> CriterionScore:
        return CriterionScore(
            criterion_id="crit-revenue",
            value=round(revenue_at_risk_k * (1 - share_recovered), 1),
            basis=basis,
            evidence_ids=("ev-summary", "ev-revenue"),
            note=f"{share_recovered:.0%} of the conversion drop assumed recovered",
        )

    def judged(criterion_id: str, value: float) -> CriterionScore:
        return CriterionScore(
            criterion_id=criterion_id, value=value, basis=ScoreBasis.EXPERT_JUDGEMENT
        )

    decision = set_option_scores(
        decision,
        {
            "opt-status-quo": (
                revenue(0.0, ScoreBasis.EVIDENCE),
                judged("crit-cost", 0),
                judged("crit-days", 30),
            ),
            "opt-rollback": (
                revenue(1.0, ScoreBasis.ASSUMED),
                judged("crit-cost", 15),
                judged("crit-days", 1),
            ),
            "opt-cache": (
                revenue(0.8, ScoreBasis.ASSUMED),
                judged("crit-cost", 25),
                judged("crit-days", 7),
            ),
            "opt-scale": (
                revenue(0.7, ScoreBasis.ASSUMED),
                judged("crit-cost", 60),
                judged("crit-days", 3),
            ),
        },
    )
    decision = run_mcda(decision, ANALYST_AGENT)
    mcda = next(a for a in decision.analyses if a.method_id == "mcda.weighted_sum")
    sens = next(a for a in decision.analyses if a.method_id == "sensitivity.weights")
    decision = recommend(
        decision,
        mcda.outputs["ranking"][0],
        rationale=(
            "Ranks first in the weighted-sum analysis. "
            f"{sens.summary} Recovery shares are assumed, so this is provisional."
        ),
        actor=ANALYST_AGENT,
        analysis_ids=(mcda.analysis_id, sens.analysis_id),
        claim_ids=(finding_claim_id(finding), "clm-conversion-drop", "clm-revenue-at-risk"),
        conditions=("Confirm the conversion drop is not seasonal before acting.",),
    )
    decision = apply_governance(
        decision,
        RiskFactors(
            financial_exposure=revenue_at_risk_k * 1000,
            reversibility=Reversibility.REVERSIBLE,
        ),
    )
    return derive_technical_requirements(decision)


def main() -> None:
    """Print the decision record as Markdown."""
    print(render_markdown(build_example()))


if __name__ == "__main__":
    main()
