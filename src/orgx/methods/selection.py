"""Rule-based, deterministic method selection.

Given a :class:`ProblemProfile`, :func:`select_methods` returns ranked candidate methods
with a rationale and the inputs that are still missing. The rules are explicit and
inspectable; they are a starting point to be evaluated (research question RQ3), not a
validated selection policy.
"""

from __future__ import annotations

from pydantic import Field

from orgx.domain.base import OrgXModel
from orgx.methods.catalogue import CATALOGUE, MethodSpec, ProblemType


class ProblemProfile(OrgXModel):
    """Characteristics of a problem that drive method selection."""

    problem_types: tuple[ProblemType, ...] = Field(min_length=1)
    available_inputs: tuple[str, ...] = Field(
        default=(), description="Inputs available, named as in MethodSpec.required_inputs."
    )
    prefer_implemented: bool = True


class MethodCandidate(OrgXModel):
    """A method proposed for the problem, with the reasoning behind it."""

    method: MethodSpec
    score: int
    rationale: str
    missing_inputs: tuple[str, ...]


def select_methods(profile: ProblemProfile) -> list[MethodCandidate]:
    """Return candidate methods ordered by a transparent score.

    Scoring: +10 per matching problem type (primary type counts double), +3 if implemented
    in OrgX (when ``prefer_implemented``), +1 per available required input. Ties are broken
    by method id so the result is deterministic.
    """
    available = set(profile.available_inputs)
    candidates: list[MethodCandidate] = []
    for spec in CATALOGUE:
        matches = [t for t in profile.problem_types if t in spec.problem_types]
        if not matches:
            continue
        score = 0
        reasons: list[str] = []
        for t in matches:
            weight = 20 if t == profile.problem_types[0] else 10
            score += weight
            reasons.append(f"fits problem type '{t.value}' (+{weight})")
        if spec.implemented and profile.prefer_implemented:
            score += 3
            reasons.append("deterministic implementation available in OrgX (+3)")
        elif not spec.implemented:
            reasons.append("catalogued only: analysis must be marked proposed")
        have = [i for i in spec.required_inputs if i in available]
        score += len(have)
        missing = tuple(i for i in spec.required_inputs if i not in available)
        if have:
            reasons.append(f"{len(have)} required input(s) available (+{len(have)})")
        candidates.append(
            MethodCandidate(
                method=spec, score=score, rationale="; ".join(reasons), missing_inputs=missing
            )
        )
    candidates.sort(key=lambda c: (-c.score, c.method.method_id))
    return candidates
