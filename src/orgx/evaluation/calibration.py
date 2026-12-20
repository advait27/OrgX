"""Check risk policies and method-selection weights against labelled cases.

OrgX's default risk thresholds and selection weights are unvalidated starting points.
This module gives an organisation a deterministic way to test its own configuration
against cases its reviewers have labelled ("this decision should be high risk", "this
problem should be analysed with queueing"), and to see where the configuration disagrees.

For risk tiers the direction of disagreement matters: an *under-classified* case would
receive fewer human approvals than reviewers think it needs, so it is reported
separately from over-classification.

The reference cases shipped here (:data:`REFERENCE_RISK_CASES`,
:data:`REFERENCE_SELECTION_CASES`) encode the documented intent of the default rules.
They are regression checks written by the OrgX authors, **not** empirical validation:
agreement with them shows the configuration does what the documentation says, not that
it is right for any organisation.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from pydantic import Field

from orgx.domain.base import Identifier, OrgXModel
from orgx.domain.decision import Reversibility, RiskTier
from orgx.governance.risk import RiskFactors, RiskPolicy, classify_risk_tier, tier_rank
from orgx.methods.catalogue import CATALOGUE, MethodSpec, ProblemType
from orgx.methods.selection import ProblemProfile, SelectionWeights, select_methods


class RiskCase(OrgXModel):
    """A decision profile with the tier reviewers expect."""

    case_id: Identifier
    factors: RiskFactors
    expected_tier: RiskTier
    source: str = Field(default="", description="Who labelled the case and on what basis.")


class RiskCaseResult(OrgXModel):
    """The tier a policy produced for one case."""

    case_id: str
    expected_tier: RiskTier
    actual_tier: RiskTier
    reasons: tuple[str, ...]

    @property
    def agrees(self) -> bool:
        """Return ``True`` when the policy matched the expected tier."""
        return self.actual_tier is self.expected_tier


class RiskPolicyEvaluation(OrgXModel):
    """Agreement between a risk policy and labelled cases."""

    policy_id: str
    results: tuple[RiskCaseResult, ...]
    agreement: float | None = Field(description="Share of cases with exactly the expected tier.")
    under_classified: tuple[str, ...] = Field(
        description="Cases given a lower tier than expected (fewer approvals than intended)."
    )
    over_classified: tuple[str, ...]
    confusion: dict[RiskTier, dict[RiskTier, int]] = Field(
        description="Counts indexed as confusion[expected][actual]."
    )

    @property
    def safe(self) -> bool:
        """Return ``True`` when no case is under-classified."""
        return not self.under_classified


def evaluate_risk_policy(
    cases: Iterable[RiskCase], policy: RiskPolicy | None = None
) -> RiskPolicyEvaluation:
    """Classify every case with ``policy`` and compare with the expected tiers."""
    policy = policy or RiskPolicy()
    results: list[RiskCaseResult] = []
    confusion = {e: dict.fromkeys(RiskTier, 0) for e in RiskTier}
    for case in cases:
        got = classify_risk_tier(case.factors, policy=policy)
        results.append(
            RiskCaseResult(
                case_id=case.case_id,
                expected_tier=case.expected_tier,
                actual_tier=got.tier,
                reasons=got.reasons,
            )
        )
        confusion[case.expected_tier][got.tier] += 1
    under = tuple(
        r.case_id for r in results if tier_rank(r.actual_tier) < tier_rank(r.expected_tier)
    )
    over = tuple(
        r.case_id for r in results if tier_rank(r.actual_tier) > tier_rank(r.expected_tier)
    )
    return RiskPolicyEvaluation(
        policy_id=policy.policy_id,
        results=tuple(results),
        agreement=(sum(r.agrees for r in results) / len(results)) if results else None,
        under_classified=under,
        over_classified=over,
        confusion=confusion,
    )


class SelectionCase(OrgXModel):
    """A problem profile with the methods reviewers consider appropriate."""

    case_id: Identifier
    profile: ProblemProfile
    acceptable_method_ids: tuple[str, ...] = Field(min_length=1)
    source: str = ""


class SelectionCaseResult(OrgXModel):
    """The ranking produced for one case."""

    case_id: str
    ranked_method_ids: tuple[str, ...]
    acceptable_method_ids: tuple[str, ...]
    rank_of_first_acceptable: int | None = Field(
        description="1-based rank of the best-ranked acceptable method; None if not proposed."
    )


class SelectionEvaluation(OrgXModel):
    """Agreement between selection weights and labelled cases."""

    weights_id: str
    k: int
    results: tuple[SelectionCaseResult, ...]
    top1_accuracy: float | None
    topk_accuracy: float | None
    misses: tuple[str, ...] = Field(description="Cases with no acceptable method in the top k.")


def evaluate_selection(
    cases: Iterable[SelectionCase],
    weights: SelectionWeights | None = None,
    k: int = 3,
    catalogue: Sequence[MethodSpec] = CATALOGUE,
) -> SelectionEvaluation:
    """Rank methods for every case and report top-1 and top-``k`` agreement."""
    if k < 1:
        raise ValueError("k must be at least 1.")
    weights = weights or SelectionWeights()
    results: list[SelectionCaseResult] = []
    for case in cases:
        ranked = tuple(c.method.method_id for c in select_methods(case.profile, weights, catalogue))
        rank = next((i + 1 for i, m in enumerate(ranked) if m in case.acceptable_method_ids), None)
        results.append(
            SelectionCaseResult(
                case_id=case.case_id,
                ranked_method_ids=ranked,
                acceptable_method_ids=case.acceptable_method_ids,
                rank_of_first_acceptable=rank,
            )
        )
    n = len(results)
    top1 = sum(r.rank_of_first_acceptable == 1 for r in results)
    topk = [
        r
        for r in results
        if r.rank_of_first_acceptable is not None and r.rank_of_first_acceptable <= k
    ]
    return SelectionEvaluation(
        weights_id=weights.weights_id,
        k=k,
        results=tuple(results),
        top1_accuracy=(top1 / n) if n else None,
        topk_accuracy=(len(topk) / n) if n else None,
        misses=tuple(r.case_id for r in results if r not in topk),
    )


_AUTHORS = "OrgX authors: encodes the documented intent of the default rules (not empirical)"

REFERENCE_RISK_CASES: tuple[RiskCase, ...] = (
    RiskCase(
        case_id="routine-reversible",
        factors=RiskFactors(financial_exposure=2_000),
        expected_tier=RiskTier.LOW,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="moderate-spend",
        factors=RiskFactors(financial_exposure=50_000),
        expected_tier=RiskTier.MEDIUM,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="large-spend",
        factors=RiskFactors(financial_exposure=400_000),
        expected_tier=RiskTier.HIGH,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="costly-rollback",
        factors=RiskFactors(reversibility=Reversibility.COSTLY_TO_REVERSE),
        expected_tier=RiskTier.MEDIUM,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="one-way-door",
        factors=RiskFactors(reversibility=Reversibility.IRREVERSIBLE, financial_exposure=1_000),
        expected_tier=RiskTier.HIGH,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="customer-facing-change",
        factors=RiskFactors(external_side_effects=True),
        expected_tier=RiskTier.MEDIUM,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="regulated-reporting",
        factors=RiskFactors(regulated_domain=True),
        expected_tier=RiskTier.HIGH,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="automated-eligibility",
        factors=RiskFactors(affects_individuals_rights=True),
        expected_tier=RiskTier.HIGH,
        source=_AUTHORS,
    ),
    RiskCase(
        case_id="safety-procedure",
        factors=RiskFactors(affects_safety=True, financial_exposure=500),
        expected_tier=RiskTier.CRITICAL,
        source=_AUTHORS,
    ),
)

REFERENCE_SELECTION_CASES: tuple[SelectionCase, ...] = (
    SelectionCase(
        case_id="vendor-choice",
        profile=ProblemProfile(problem_types=(ProblemType.DISCRETE_CHOICE,)),
        acceptable_method_ids=("mcda.weighted_sum",),
        source=_AUTHORS,
    ),
    SelectionCase(
        case_id="staffing-queue",
        profile=ProblemProfile(
            problem_types=(ProblemType.CAPACITY_WAITING, ProblemType.DISCRETE_CHOICE)
        ),
        acceptable_method_ids=("queueing.mmc",),
        source=_AUTHORS,
    ),
    SelectionCase(
        case_id="budget-split",
        profile=ProblemProfile(problem_types=(ProblemType.RESOURCE_ALLOCATION,)),
        acceptable_method_ids=("optimisation.linear_programming",),
        source=_AUTHORS,
    ),
    SelectionCase(
        case_id="uncertain-project-cost",
        profile=ProblemProfile(problem_types=(ProblemType.UNCERTAIN_OUTCOME,)),
        acceptable_method_ids=("simulation.monte_carlo",),
        source=_AUTHORS,
    ),
    SelectionCase(
        case_id="defect-root-cause",
        profile=ProblemProfile(
            problem_types=(ProblemType.ROOT_CAUSE, ProblemType.PROCESS_VARIATION)
        ),
        acceptable_method_ids=("six_sigma.dmaic", "investigation.hypothesis_tree"),
        source=_AUTHORS,
    ),
    SelectionCase(
        case_id="pricing-response",
        profile=ProblemProfile(problem_types=(ProblemType.STRATEGIC_INTERACTION,)),
        acceptable_method_ids=("game_theory.normal_form",),
        source=_AUTHORS,
    ),
)
