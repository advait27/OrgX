"""Rule-based, deterministic method selection.

Given a :class:`ProblemProfile`, :func:`select_methods` returns ranked candidate methods
with a rationale and the inputs that are still missing. The rules are explicit and
inspectable; they are a starting point to be evaluated (research question RQ3), not a
validated selection policy. The scoring weights are configurable through
:class:`SelectionWeights` and can be checked against labelled cases with
:func:`orgx.evaluation.evaluate_selection`.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from pydantic import Field, model_validator

from orgx.domain.base import OrgXModel
from orgx.methods.catalogue import CATALOGUE, MethodSpec, ProblemType


class ProblemProfile(OrgXModel):
    """Characteristics of a problem that drive method selection."""

    problem_types: tuple[ProblemType, ...] = Field(min_length=1)
    available_inputs: tuple[str, ...] = Field(
        default=(), description="Inputs available, named as in MethodSpec.required_inputs."
    )
    prefer_implemented: bool = True


class SelectionWeights(OrgXModel):
    """Weights of the transparent selection score.

    Validation keeps the score's intent: fitting the primary problem type matters at least
    as much as fitting a secondary one, and problem fit dominates the implementation and
    input bonuses (a method that fits no stated type is never proposed at all).
    """

    weights_id: str = Field(default="orgx-default", min_length=1)
    primary_type: int = Field(default=20, gt=0)
    secondary_type: int = Field(default=10, gt=0)
    implemented_bonus: int = Field(default=3, ge=0)
    per_available_input: int = Field(default=1, ge=0)
    max_inputs_counted: int = Field(
        default=5, gt=0, description="Upper bound used to check that fit dominates bonuses."
    )

    @model_validator(mode="after")
    def _check_consistency(self) -> SelectionWeights:
        if self.primary_type < self.secondary_type:
            raise ValueError("primary_type must be at least secondary_type.")
        bonus = self.implemented_bonus + self.per_available_input * self.max_inputs_counted
        if bonus >= self.secondary_type:
            raise ValueError(
                "implemented_bonus + per_available_input * max_inputs_counted must be below "
                "secondary_type, so problem fit dominates convenience."
            )
        return self

    @classmethod
    def from_json_file(cls, path: str | Path) -> SelectionWeights:
        """Load and validate weights from a JSON file."""
        return cls.model_validate_json(Path(path).read_text(encoding="utf-8"))


DEFAULT_SELECTION_WEIGHTS = SelectionWeights()


class MethodCandidate(OrgXModel):
    """A method proposed for the problem, with the reasoning behind it."""

    method: MethodSpec
    score: int
    rationale: str
    missing_inputs: tuple[str, ...]


def select_methods(
    profile: ProblemProfile,
    weights: SelectionWeights | None = None,
    catalogue: Sequence[MethodSpec] = CATALOGUE,
) -> list[MethodCandidate]:
    """Return candidate methods ordered by a transparent score.

    Default scoring (see :class:`SelectionWeights`): +20 for the primary problem type, +10
    per other matching type, +3 if implemented in OrgX (when ``prefer_implemented``), +1
    per available required input. Ties are broken by method id so the result is
    deterministic. ``catalogue`` lets an organisation add or restrict methods.
    """
    w = weights or DEFAULT_SELECTION_WEIGHTS
    available = set(profile.available_inputs)
    candidates: list[MethodCandidate] = []
    for spec in catalogue:
        matches = [t for t in profile.problem_types if t in spec.problem_types]
        if not matches:
            continue
        score = 0
        reasons: list[str] = []
        for t in matches:
            weight = w.primary_type if t == profile.problem_types[0] else w.secondary_type
            score += weight
            reasons.append(f"fits problem type '{t.value}' (+{weight})")
        if spec.implemented and profile.prefer_implemented:
            score += w.implemented_bonus
            reasons.append(
                f"deterministic implementation available in OrgX (+{w.implemented_bonus})"
            )
        elif not spec.implemented:
            reasons.append("catalogued only: analysis must be marked proposed")
        have = [i for i in spec.required_inputs if i in available]
        input_points = len(have) * w.per_available_input
        score += input_points
        missing = tuple(i for i in spec.required_inputs if i not in available)
        if have:
            reasons.append(f"{len(have)} required input(s) available (+{input_points})")
        candidates.append(
            MethodCandidate(
                method=spec, score=score, rationale="; ".join(reasons), missing_inputs=missing
            )
        )
    candidates.sort(key=lambda c: (-c.score, c.method.method_id))
    return candidates
