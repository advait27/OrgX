"""Rule-based risk-tier classification.

The rules are explicit so that reviewers can audit and adjust them. They are a starting
policy, not a calibrated risk model, and organisations are expected to supply their own
thresholds via :class:`RiskFactors` and a custom policy.
"""

from __future__ import annotations

from pydantic import Field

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


_ORDER = [RiskTier.LOW, RiskTier.MEDIUM, RiskTier.HIGH, RiskTier.CRITICAL]


def classify_risk_tier(
    factors: RiskFactors,
    medium_exposure: float = 10_000.0,
    high_exposure: float = 250_000.0,
) -> TierAssessment:
    """Return the highest tier triggered by any factor, with reasons."""
    tier = RiskTier.LOW
    reasons: list[str] = []

    def raise_to(t: RiskTier, why: str) -> None:
        nonlocal tier
        reasons.append(f"{why} -> {t.value}")
        if _ORDER.index(t) > _ORDER.index(tier):
            tier = t

    if factors.financial_exposure >= high_exposure:
        raise_to(RiskTier.HIGH, f"financial exposure >= {high_exposure:g}")
    elif factors.financial_exposure >= medium_exposure:
        raise_to(RiskTier.MEDIUM, f"financial exposure >= {medium_exposure:g}")
    if factors.reversibility is Reversibility.COSTLY_TO_REVERSE:
        raise_to(RiskTier.MEDIUM, "costly to reverse")
    if factors.reversibility is Reversibility.IRREVERSIBLE:
        raise_to(RiskTier.HIGH, "irreversible")
    if factors.external_side_effects:
        raise_to(RiskTier.MEDIUM, "external side effects")
    if factors.regulated_domain:
        raise_to(RiskTier.HIGH, "regulated domain")
    if factors.affects_individuals_rights:
        raise_to(RiskTier.HIGH, "affects individuals' rights")
    if factors.affects_safety:
        raise_to(RiskTier.CRITICAL, "affects safety")
    if not reasons:
        reasons.append("no elevating factor -> low")
    return TierAssessment(tier=tier, reasons=tuple(reasons))
