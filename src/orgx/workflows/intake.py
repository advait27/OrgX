"""Intake: turning a leader's prose into a :class:`DecisionBrief`, behind a pluggable interface.

OrgX itself does not read free text and adds no language-model dependency. Instead it
defines :class:`BriefDrafter`, a small protocol that any drafter can implement: a human
analyst's form, a rules-based parser, or a language model called through whatever client
the caller already uses. OrgX then treats the draft as *untrusted*:

1. :func:`draft_brief` runs the drafter, records provenance (drafter name, SHA-256 of the
   source text, time) and checks grounding: every cited quote must occur in the source
   text, and every numeric baseline or target must appear in it (a cheap guard against
   invented numbers).
2. :func:`frame_from_draft` frames the brief as usual and records an information gap for
   every unresolved question, ungrounded citation and ungrounded number, plus a gap
   stating that no human has reviewed the draft unless a human reviewer is named.

:class:`CallableBriefDrafter` adapts any ``prompt -> JSON`` function (for example an LLM
call) and :func:`drafter_prompt` builds a provider-neutral instruction prompt for it.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable, Iterable, Mapping
from datetime import datetime
from typing import Any, Protocol, runtime_checkable

from pydantic import Field

from orgx.domain.actors import Actor
from orgx.domain.base import OrgXModel, utc_now
from orgx.domain.decision import DecisionObject, InformationGap, RiskLevel
from orgx.evidence.registry import sha256_bytes
from orgx.workflows.business_to_technology import DecisionBrief, _gap, _update, frame


class SourceSpan(OrgXModel):
    """A verbatim quote from the source text that supports one field of the brief."""

    field: str = Field(description="Dotted path in the brief, e.g. 'objectives[0].target'.")
    quote: str = Field(min_length=1, description="Verbatim excerpt from the source text.")


class DrafterOutput(OrgXModel):
    """What a :class:`BriefDrafter` returns."""

    brief: DecisionBrief
    citations: tuple[SourceSpan, ...] = ()
    unresolved: tuple[str, ...] = Field(
        default=(), description="Questions the drafter could not answer from the text."
    )


@runtime_checkable
class BriefDrafter(Protocol):
    """Anything that can draft a :class:`DecisionBrief` from prose."""

    name: str

    def draft(self, text: str) -> DrafterOutput:
        """Return a draft brief for ``text``; must not invent facts absent from it."""
        ...


class BriefDraft(OrgXModel):
    """A drafted brief with provenance and grounding results. Not yet trusted."""

    brief: DecisionBrief
    drafter: str
    source_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    drafted_at: datetime
    citations: tuple[SourceSpan, ...] = ()
    unresolved: tuple[str, ...] = ()
    ungrounded_citations: tuple[str, ...] = Field(
        default=(), description="Fields whose cited quote does not occur in the source text."
    )
    ungrounded_values: tuple[str, ...] = Field(
        default=(), description="Numeric baselines or targets that do not appear in the text."
    )

    @property
    def grounded(self) -> bool:
        """Return ``True`` when every citation and number was found in the source."""
        return not (self.ungrounded_citations or self.ungrounded_values)


# --------------------------------------------------------------------------- grounding
def _normalise(text: str) -> str:
    return " ".join(text.replace("\u2019", "'").split()).casefold()


_NUMBER = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(%|(?:k|m|bn|million|billion)\b)?"
)
_MULTIPLIER = {"k": 1e3, "m": 1e6, "million": 1e6, "bn": 1e9, "billion": 1e9}


def numbers_in_text(text: str) -> set[float]:
    """Return the numbers written in ``text``, with percentages and k/m/bn expanded.

    A percentage contributes both its written value and its fraction (``15%`` gives 15
    and 0.15), because briefs record rates either way.
    """
    found: set[float] = set()
    for whole, frac, suffix in _NUMBER.findall(text.casefold()):
        value = float(whole.replace(",", "") + (frac or ""))
        found.add(value)
        if suffix == "%":
            found.add(value / 100)
        elif suffix:
            found.add(value * _MULTIPLIER[suffix])
    return found


def _numeric_fields(brief: DecisionBrief) -> Iterable[tuple[str, float]]:
    for i, o in enumerate(brief.objectives):
        for name in ("baseline", "target"):
            value = getattr(o, name)
            if value is not None:
                yield f"objectives[{i}].{name}", value
    for i, sc in enumerate(brief.success_criteria):
        if sc.baseline is not None:
            yield f"success_criteria[{i}].baseline", sc.baseline
        yield f"success_criteria[{i}].target", sc.target


def _value_in(value: float, numbers: set[float]) -> bool:
    return any(math.isclose(value, n, rel_tol=1e-9, abs_tol=1e-12) for n in numbers)


def draft_brief(text: str, drafter: BriefDrafter) -> BriefDraft:
    """Run ``drafter`` on ``text`` and return the draft with provenance and grounding."""
    if not text.strip():
        raise ValueError("Source text is empty.")
    output = drafter.draft(text)
    haystack = _normalise(text)
    ungrounded_citations = tuple(
        c.field for c in output.citations if _normalise(c.quote) not in haystack
    )
    numbers = numbers_in_text(text)
    ungrounded_values = tuple(
        f"{path}={value:g}"
        for path, value in _numeric_fields(output.brief)
        if not _value_in(value, numbers)
    )
    return BriefDraft(
        brief=output.brief,
        drafter=drafter.name,
        source_sha256=sha256_bytes(text.encode("utf-8")),
        drafted_at=utc_now(),
        citations=output.citations,
        unresolved=output.unresolved,
        ungrounded_citations=ungrounded_citations,
        ungrounded_values=ungrounded_values,
    )


def frame_from_draft(
    draft: BriefDraft,
    decision_id: str | None = None,
    reviewed_by: Actor | None = None,
) -> DecisionObject:
    """Frame ``draft.brief`` and record the draft's open issues as information gaps.

    Unless ``reviewed_by`` names a human who has checked the brief against the source,
    a high-priority gap records that the brief is an unreviewed machine or analyst draft.
    """
    if reviewed_by is not None and not reviewed_by.is_human:
        raise ValueError("Only a human can review a drafted brief.")
    decision = frame(draft.brief, decision_id)
    source = f"source text sha256 {draft.source_sha256[:12]}"
    gaps: list[InformationGap] = []
    if reviewed_by is None:
        gaps.append(
            _gap(
                f"Brief was drafted from prose by '{draft.drafter}' ({source}) and has not "
                "been reviewed by a human.",
                priority=RiskLevel.HIGH,
                source="decision owner",
            )
        )
    for question in draft.unresolved:
        gaps.append(_gap(f"Unresolved from intake: {question}", source="decision owner"))
    for field in draft.ungrounded_citations:
        gaps.append(
            _gap(
                f"Intake citation for '{field}' does not occur in the source text.",
                priority=RiskLevel.HIGH,
            )
        )
    for value in draft.ungrounded_values:
        gaps.append(
            _gap(
                f"Intake value {value} does not appear in the source text; confirm or remove.",
                priority=RiskLevel.HIGH,
            )
        )
    if not gaps:
        return decision
    return _update(decision, information_gaps=(*decision.information_gaps, *gaps))


# --------------------------------------------------------------------------- adapters
_PROMPT = """You turn an organisational problem description into a JSON object for OrgX.

Rules:
- Use only information stated in the text. Do not invent numbers, owners, options or
  constraints. If something needed is missing, leave it out and add a question to
  "unresolved".
- For every value you fill in, add a citation with the field path (for example
  "objectives[0].target") and a verbatim quote from the text that supports it.
- Return only JSON matching this JSON Schema:

{schema}

Text:
<<<
{text}
>>>
"""


def drafter_output_schema() -> dict[str, Any]:
    """Return the JSON Schema a drafter's output must satisfy."""
    return DrafterOutput.model_json_schema()


def drafter_prompt(text: str) -> str:
    """Return a provider-neutral instruction prompt asking a model to draft a brief."""
    return _PROMPT.format(schema=json.dumps(drafter_output_schema(), indent=1), text=text)


class CallableBriefDrafter:
    """Adapts a ``prompt -> JSON`` function, such as a language-model call, to a drafter.

    ``fn`` receives the prompt built by ``prompt_builder`` (default :func:`drafter_prompt`)
    and returns a JSON string or an already-parsed mapping. The result is validated
    against :class:`DrafterOutput`; invalid output raises ``pydantic.ValidationError``.
    """

    def __init__(
        self,
        fn: Callable[[str], str | Mapping[str, Any]],
        name: str,
        prompt_builder: Callable[[str], str] = drafter_prompt,
    ) -> None:
        self._fn = fn
        self._prompt_builder = prompt_builder
        self.name = name

    def draft(self, text: str) -> DrafterOutput:
        """Call the wrapped function and validate its output."""
        raw = self._fn(self._prompt_builder(text))
        if isinstance(raw, str):
            return DrafterOutput.model_validate_json(raw)
        return DrafterOutput.model_validate(raw)


class StaticBriefDrafter:
    """Returns a fixed output: for analysts who write the brief by hand, and for tests."""

    def __init__(self, output: DrafterOutput, name: str = "manual") -> None:
        self._output = output
        self.name = name

    def draft(self, text: str) -> DrafterOutput:
        """Return the fixed output, ignoring ``text``."""
        return self._output
