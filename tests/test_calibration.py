from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from orgx.domain import DecisionObject, Reversibility, RiskTier
from orgx.evaluation import (
    REFERENCE_RISK_CASES,
    REFERENCE_SELECTION_CASES,
    RiskCase,
    SelectionCase,
    evaluate_risk_policy,
    evaluate_selection,
)
from orgx.governance import RiskFactors, RiskPolicy, classify_risk_tier
from orgx.methods import CATALOGUE, ProblemProfile, ProblemType, SelectionWeights, select_methods
from orgx.workflows import apply_governance, choose_method


def test_default_policy_matches_previous_behaviour() -> None:
    assert classify_risk_tier(RiskFactors()).tier is RiskTier.LOW
    assert classify_risk_tier(RiskFactors(financial_exposure=10_000)).tier is RiskTier.MEDIUM
    assert classify_risk_tier(RiskFactors(financial_exposure=250_000)).tier is RiskTier.HIGH
    assert classify_risk_tier(RiskFactors(affects_safety=True)).tier is RiskTier.CRITICAL
    legacy = classify_risk_tier(
        RiskFactors(financial_exposure=5_000), medium_exposure=1_000, high_exposure=4_000
    )
    assert legacy.tier is RiskTier.HIGH and legacy.policy_id == "orgx-default"


def test_custom_policy_changes_tiers_and_is_recorded() -> None:
    strict = RiskPolicy(
        policy_id="bank-2027",
        medium_exposure=1_000,
        high_exposure=5_000,
        critical_exposure=1_000_000,
        external_side_effects_tier=RiskTier.HIGH,
        regulated_domain_tier=RiskTier.CRITICAL,
    )
    a = classify_risk_tier(RiskFactors(external_side_effects=True), policy=strict)
    assert a.tier is RiskTier.HIGH and a.policy_id == "bank-2027"
    assert classify_risk_tier(RiskFactors(financial_exposure=2e6), policy=strict).tier is (
        RiskTier.CRITICAL
    )
    lenient = RiskPolicy(external_side_effects_tier=RiskTier.LOW)
    b = classify_risk_tier(RiskFactors(external_side_effects=True), policy=lenient)
    assert b.tier is RiskTier.LOW and b.reasons == ("no elevating factor -> low",)


@pytest.mark.parametrize(
    "bad",
    [
        {"medium_exposure": 100, "high_exposure": 50},
        {"critical_exposure": 100_000},
        {"irreversible_tier": "low", "costly_to_reverse_tier": "medium"},
        {"safety_tier": "medium"},
        {"medium_exposure": 0},
    ],
)
def test_inconsistent_policies_are_rejected(bad: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RiskPolicy.model_validate(bad)


def test_policy_loads_from_json(tmp_path: Path) -> None:
    path = tmp_path / "policy.json"
    path.write_text('{"policy_id": "ops", "medium_exposure": 500, "high_exposure": 900}')
    policy = RiskPolicy.from_json_file(path)
    assert classify_risk_tier(RiskFactors(financial_exposure=600), policy=policy).tier is (
        RiskTier.MEDIUM
    )
    path.write_text('{"medium_exposure": 500, "high_exposure": 100}')
    with pytest.raises(ValidationError):
        RiskPolicy.from_json_file(path)


def test_apply_governance_uses_risk_policy(base_decision: DecisionObject) -> None:
    factors = RiskFactors(financial_exposure=2_000)
    assert apply_governance(base_decision, factors).risk_tier is RiskTier.LOW
    policy = RiskPolicy(medium_exposure=1_000, high_exposure=1_500)
    assert apply_governance(base_decision, factors, risk_policy=policy).risk_tier is RiskTier.HIGH


def test_reference_cases_pass_with_defaults() -> None:
    risk = evaluate_risk_policy(REFERENCE_RISK_CASES)
    assert risk.agreement == 1.0 and risk.safe and not risk.over_classified
    assert sum(sum(row.values()) for row in risk.confusion.values()) == len(REFERENCE_RISK_CASES)
    sel = evaluate_selection(REFERENCE_SELECTION_CASES)
    assert sel.top1_accuracy == 1.0 and sel.topk_accuracy == 1.0 and not sel.misses


def test_evaluation_reports_under_and_over_classification() -> None:
    cases = [
        RiskCase(
            case_id="vendor-lock",
            factors=RiskFactors(reversibility=Reversibility.COSTLY_TO_REVERSE),
            expected_tier=RiskTier.HIGH,
            source="risk committee",
        ),
        RiskCase(
            case_id="mid-spend",
            factors=RiskFactors(financial_exposure=300_000),
            expected_tier=RiskTier.MEDIUM,
        ),
        RiskCase(case_id="ok", factors=RiskFactors(), expected_tier=RiskTier.LOW),
    ]
    ev = evaluate_risk_policy(cases)
    assert ev.under_classified == ("vendor-lock",)
    assert ev.over_classified == ("mid-spend",)
    assert not ev.safe and ev.agreement == pytest.approx(1 / 3)
    assert ev.confusion[RiskTier.HIGH][RiskTier.MEDIUM] == 1
    assert [r.agrees for r in ev.results] == [False, False, True]
    assert evaluate_risk_policy([]).agreement is None


def test_selection_weights_are_validated_and_configurable() -> None:
    with pytest.raises(ValidationError):
        SelectionWeights(primary_type=5, secondary_type=10)
    with pytest.raises(ValidationError):
        SelectionWeights(implemented_bonus=8)  # convenience would outweigh problem fit
    profile = ProblemProfile(
        problem_types=(ProblemType.ROOT_CAUSE,),
        available_inputs=("dataset", "outcome metric", "candidate drivers"),
    )
    default = [c.method.method_id for c in select_methods(profile)]
    assert default[0] == "investigation.hypothesis_tree"
    inputs_blind = SelectionWeights(weights_id="no-inputs", per_available_input=0)
    ranked = select_methods(profile, inputs_blind)
    assert ranked[0].score == ranked[1].score  # inputs no longer separate the two
    assert select_methods(profile)[0].score > select_methods(profile)[1].score
    restricted = [s for s in CATALOGUE if s.method_id != "investigation.hypothesis_tree"]
    assert [c.method.method_id for c in select_methods(profile, catalogue=restricted)] == [
        "six_sigma.dmaic"
    ]


def test_evaluate_selection_misses_and_k(base_decision: DecisionObject) -> None:
    case = SelectionCase(
        case_id="forecast-demand",
        profile=ProblemProfile(problem_types=(ProblemType.DISCRETE_CHOICE,)),
        acceptable_method_ids=("forecasting.time_series",),
    )
    ev = evaluate_selection([case], k=1)
    assert ev.misses == ("forecast-demand",) and ev.top1_accuracy == 0.0
    assert ev.results[0].rank_of_first_acceptable is None
    assert evaluate_selection([]).top1_accuracy is None
    with pytest.raises(ValueError):
        evaluate_selection([case], k=0)
    profile = ProblemProfile(problem_types=(ProblemType.DISCRETE_CHOICE,))
    chosen = choose_method(base_decision, profile, SelectionWeights(implemented_bonus=0))
    assert chosen.method is not None and chosen.method.method_id == "mcda.weighted_sum"


def test_selection_weights_load_from_json(tmp_path: Path) -> None:
    path = tmp_path / "weights.json"
    path.write_text('{"weights_id": "w1", "implemented_bonus": 0}')
    assert SelectionWeights.from_json_file(path).weights_id == "w1"
