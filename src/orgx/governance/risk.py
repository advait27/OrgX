"""Rule-based risk-tier classification with a configurable, validated policy.

The rules are explicit so that reviewers can audit and adjust them. The defaults in
:class:`RiskPolicy` are a starting policy, not a calibrated risk model: organisations are
expected to supply their own thresholds and factor tiers (for example loaded from a JSON
file with :meth:`RiskPolicy.from_json_file`) and to check them against labelled cases with
:func:`orgx.evaluation.evaluate_risk_policy`.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field, model_validator

from orgx.domain.base import OrgXModel
from orgx.domain.decision import Reversibility, RiskTier


class RiskFactors(OrgXModel):
    """Inputs to tier classification."""

    reversibility: Reversibility = Reversibility.REVERSIBLE
    financial_exposure: float = Field(default=0.0, ge=0.0)
    affects_safety: bool = False
    affects_individuals_rights: bool = False
    regulated_domain: bool = False
    external_side_effects: bool = False


class TierAssessment(OrgXModel):
    """The tier with the reasons that produced it."""

    tier: RiskTier
    reasons: tuple[str, ...]
    policy_id: str = Field(default="orgx-default", description="Policy that produced the tier.")


_ORDER = [RiskTier.LOW, RiskTier.MEDIUM, RiskTier.HIGH, RiskTier.CRITICAL]


def tier_rank(tier: RiskTier) -> int:
    """Return the position of ``tier`` from low (0) to critical (3)."""
    return _ORDER.index(tier)


class RiskPolicy(OrgXModel):
    """Thresholds and factor tiers used by :func:`classify_risk_tier`.

    Each boolean factor maps to the tier it raises the decision to. A factor mapped to
    ``low`` has no effect. Validation rejects internally inconsistent policies (for
    example a high-exposure threshold below the medium one, or an irreversible decision
    ranked below a costly-to-reverse one), so that a mistyped configuration fails loudly
    rather than silently lowering approval requirements.
    """

    policy_id: str = Field(default="orgx-default", min_length=1)
    description: str = (
        "OrgX default starting policy: unvalidated; replace with an organisation-specific one."
    )
    medium_exposure: float = Field(default=10_000.0, gt=0.0)
    high_exposure: float = Field(default=250_000.0, gt=0.0)
    critical_exposure: float | None = Field(
        default=None, gt=0.0, description="Optional threshold that raises the tier to critical."
    )
    costly_to_reverse_tier: RiskTier = RiskTier.MEDIUM
    irreversible_tier: RiskTier = RiskTier.HIGH
    external_side_effects_tier: RiskTier = RiskTier.MEDIUM
    regulated_domain_tier: RiskTier = RiskTier.HIGH
    individuals_rights_tier: RiskTier = RiskTier.HIGH
    safety_tier: RiskTier = RiskTier.CRITICAL

    @model_validator(mode="after")
    def _check_consistency(self) -> RiskPolicy:
        if self.high_exposure <= self.medium_exposure:
            raise ValueError("high_exposure must be greater than medium_exposure.")
        if self.critical_exposure is not None and self.critical_exposure <= self.high_exposure:
            raise ValueError("critical_exposure must be greater than high_exposure.")
        if tier_rank(self.irreversible_tier) < tier_rank(self.costly_to_reverse_tier):
            raise ValueError("irreversible_tier must not be lower than costly_to_reverse_tier.")
        if tier_rank(self.safety_tier) < tier_rank(RiskTier.HIGH):
            raise ValueError("safety_tier must be at least 'high'.")
        return self

    @classmethod
    def from_json_file(cls, path: str | Path) -> RiskPolicy:
        """Load and validate a policy from a JSON file."""
        return cls.model_validate_json(Path(path).read_text(encoding="utf-8"))


DEFAULT_RISK_POLICY = RiskPolicy()


def classify_risk_tier(
    factors: RiskFactors,
    medium_exposure: float | None = None,
    high_exposure: float | None = None,
    *,
    policy: RiskPolicy | None = None,
) -> TierAssessment:
    """Return the highest tier triggered by any factor, with reasons.

    ``policy`` supplies thresholds and factor tiers (default :data:`DEFAULT_RISK_POLICY`).
    ``medium_exposure`` and ``high_exposure`` are kept for compatibility and override the
    policy's thresholds; the combination is validated like any policy.
    """
    policy = policy or DEFAULT_RISK_POLICY
    if medium_exposure is not None or high_exposure is not None:
        overrides: dict[str, float] = {}
        if medium_exposure is not None:
            overrides["medium_exposure"] = medium_exposure
        if high_exposure is not None:
            overrides["high_exposure"] = high_exposure
        policy = RiskPolicy.model_validate({**policy.model_dump(), **overrides})

    tier = RiskTier.LOW
    reasons: list[str] = []

    def raise_to(t: RiskTier, why: str) -> None:
        nonlocal tier
        if t is RiskTier.LOW:
            return
        reasons.append(f"{why} -> {t.value}")
        if tier_rank(t) > tier_rank(tier):
            tier = t

    exposure = factors.financial_exposure
    if policy.critical_exposure is not None and exposure >= policy.critical_exposure:
        raise_to(RiskTier.CRITICAL, f"financial exposure >= {policy.critical_exposure:g}")
    elif exposure >= policy.high_exposure:
        raise_to(RiskTier.HIGH, f"financial exposure >= {policy.high_exposure:g}")
    elif exposure >= policy.medium_exposure:
        raise_to(RiskTier.MEDIUM, f"financial exposure >= {policy.medium_exposure:g}")
    if factors.reversibility is Reversibility.COSTLY_TO_REVERSE:
        raise_to(policy.costly_to_reverse_tier, "costly to reverse")
    if factors.reversibility is Reversibility.IRREVERSIBLE:
        raise_to(policy.irreversible_tier, "irreversible")
    if factors.external_side_effects:
        raise_to(policy.external_side_effects_tier, "external side effects")
    if factors.regulated_domain:
        raise_to(policy.regulated_domain_tier, "regulated domain")
    if factors.affects_individuals_rights:
        raise_to(policy.individuals_rights_tier, "affects individuals' rights")
    if factors.affects_safety:
        raise_to(policy.safety_tier, "affects safety")
    if not reasons:
        reasons.append("no elevating factor -> low")
    return TierAssessment(tier=tier, reasons=tuple(reasons), policy_id=policy.policy_id)
