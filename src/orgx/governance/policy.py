"""Approval policy: which human roles must approve what, by risk tier."""

from __future__ import annotations

from pydantic import Field

from orgx.domain.base import OrgXModel
from orgx.domain.decision import (
    ApprovalRequirement,
    DecisionObject,
    Effect,
    ExecutionStatus,
    RiskTier,
)


class ApprovalPolicy(OrgXModel):
    """Maps a risk tier to the human roles whose approval is required.

    Every tier requires at least one approval of a recommendation: OrgX has no tier in
    which a recommendation becomes a decision automatically.
    """

    roles_by_tier: dict[RiskTier, tuple[str, ...]] = Field(
        default_factory=lambda: {
            RiskTier.LOW: ("decision_owner",),
            RiskTier.MEDIUM: ("decision_owner",),
            RiskTier.HIGH: ("decision_owner", "risk_officer"),
            RiskTier.CRITICAL: ("decision_owner", "risk_officer", "executive_sponsor"),
        }
    )
    side_effect_role: str = "system_owner"


def derive_approval_requirements(
    decision: DecisionObject, policy: ApprovalPolicy | None = None
) -> tuple[ApprovalRequirement, ...]:
    """Return the approval requirements implied by ``policy`` for ``decision``.

    One requirement per required role per recommendation, plus one per planned
    side-effecting execution. Requires ``decision.risk_tier`` to be set.
    """
    policy = policy or ApprovalPolicy()
    if decision.risk_tier is None:
        raise ValueError("Classify the decision's risk tier before deriving approvals.")
    tier = decision.risk_tier
    roles = policy.roles_by_tier[tier]
    if not roles:
        raise ValueError("Policy must require at least one approval role for every tier.")
    reqs: list[ApprovalRequirement] = []
    for rec in decision.recommendations:
        for role in roles:
            reqs.append(
                ApprovalRequirement(
                    requirement_id=f"req-{rec.recommendation_id}-{role}",
                    subject_id=rec.recommendation_id,
                    required_role=role,
                    reason=f"Recommendation at risk tier '{tier.value}' needs {role} approval",
                    tier=tier,
                )
            )
    for ex in decision.executions:
        if ex.effect is not Effect.READ and ex.status is ExecutionStatus.PLANNED:
            reqs.append(
                ApprovalRequirement(
                    requirement_id=f"req-{ex.execution_id}-{policy.side_effect_role}",
                    subject_id=ex.execution_id,
                    required_role=policy.side_effect_role,
                    reason=f"Action with effect '{ex.effect.value}' needs explicit approval",
                    tier=tier,
                )
            )
    return tuple(reqs)


def unmet_requirements(decision: DecisionObject) -> tuple[ApprovalRequirement, ...]:
    """Return requirements without a granted approval from a human holding the role."""
    unmet = []
    for req in decision.approval_requirements:
        ok = any(
            a.requirement_id == req.requirement_id and a.approver.role == req.required_role
            for a in decision.granted_approvals_for(req.subject_id)
        )
        if not ok:
            unmet.append(req)
    return tuple(unmet)
