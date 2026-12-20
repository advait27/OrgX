from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from orgx.domain import (
    KPI,
    Actor,
    Direction,
    Objective,
    Organisation,
    ProblemStatement,
    RiskLevel,
)
from orgx.domain.decision import SuccessCriterion
from orgx.workflows import (
    BriefDrafter,
    CallableBriefDrafter,
    DecisionBrief,
    DrafterOutput,
    SourceSpan,
    StaticBriefDrafter,
    draft_brief,
    drafter_output_schema,
    drafter_prompt,
    frame_from_draft,
    numbers_in_text,
)

PROSE = (
    "Our average aircraft turnaround at Lisbon is 47 minutes and we want it down to "
    "40 minutes by Q3. Ops director Ana Silva owns this. Delays cost about EUR 1.2m a "
    "month, and on-time departure is 81% today."
)


def _output(target: float = 40, quote: str = "down to 40 minutes") -> DrafterOutput:
    return DrafterOutput(
        brief=DecisionBrief(
            organisation=Organisation(organisation_id="org-air", name="Airline"),
            problem=ProblemStatement(
                statement="Turnaround at Lisbon is too slow.",
                decision_question="How should we cut turnaround time?",
                decision_owner="Ana Silva",
            ),
            objectives=(
                Objective(
                    objective_id="obj-turn",
                    statement="Reduce turnaround",
                    kpi=KPI(
                        kpi_id="k-turn",
                        name="Turnaround",
                        unit="min",
                        direction=Direction.MINIMISE,
                    ),
                    baseline=47,
                    target=target,
                ),
            ),
            success_criteria=(
                SuccessCriterion(
                    criterion_id="sc-otp",
                    objective_id="obj-turn",
                    metric="on-time departure",
                    direction=Direction.MAXIMISE,
                    baseline=0.81,
                    target=0.9,
                    measurement_method="ops dashboard",
                ),
            ),
        ),
        citations=(
            SourceSpan(field="objectives[0].target", quote=quote),
            SourceSpan(field="problem.decision_owner", quote="Ops  director Ana Silva owns"),
        ),
        unresolved=("What on-time departure target is wanted?",),
    )


def test_numbers_in_text() -> None:
    found = numbers_in_text("cut 1,200 flights by 12.5% with $3k or 2 million, not Q3 nor v2")
    assert {1200.0, 12.5, 0.125, 3.0, 3000.0, 2.0, 2e6} <= found
    assert 3.0 in found and not any(n == 2026 for n in found)
    assert 12e6 not in numbers_in_text("12 minutes")


def test_draft_records_provenance_and_grounding() -> None:
    drafter = StaticBriefDrafter(_output(), name="analyst-form")
    assert isinstance(drafter, BriefDrafter)
    draft = draft_brief(PROSE, drafter)
    assert draft.drafter == "analyst-form" and len(draft.source_sha256) == 64
    assert draft.ungrounded_citations == ()
    assert draft.ungrounded_values == ("success_criteria[0].target=0.9",)
    assert not draft.grounded
    with pytest.raises(ValueError):
        draft_brief("   ", drafter)


def test_invented_quote_and_number_become_high_priority_gaps(human: Actor, agent: Actor) -> None:
    draft = draft_brief(PROSE, StaticBriefDrafter(_output(35, "down to 35 minutes")))
    assert draft.ungrounded_citations == ("objectives[0].target",)
    assert "objectives[0].target=35" in draft.ungrounded_values
    decision = frame_from_draft(draft, decision_id="dec-intake")
    texts = [g.description for g in decision.information_gaps]
    assert any("has not been reviewed by a human" in t for t in texts)
    assert any(t.startswith("Unresolved from intake: What on-time") for t in texts)
    assert any("citation for 'objectives[0].target'" in t for t in texts)
    flagged = [g for g in decision.information_gaps if "objectives[0].target=35" in g.description]
    assert flagged and flagged[0].priority is RiskLevel.HIGH

    reviewed = frame_from_draft(draft, reviewed_by=human)
    assert not any("reviewed by a human" in g.description for g in reviewed.information_gaps)
    with pytest.raises(ValueError, match="human"):
        frame_from_draft(draft, reviewed_by=agent)


def test_clean_reviewed_draft_adds_no_intake_gaps(human: Actor) -> None:
    out = _output()
    sc = out.brief.success_criteria[0].model_copy(update={"target": 0.81})
    clean = out.model_copy(
        update={
            "brief": out.brief.model_copy(update={"success_criteria": (sc,)}),
            "unresolved": (),
        }
    )
    draft = draft_brief(PROSE, StaticBriefDrafter(clean))
    assert draft.grounded
    from orgx.workflows import frame

    plain = frame(clean.brief, decision_id="d")
    framed = frame_from_draft(draft, decision_id="d", reviewed_by=human)
    assert len(framed.information_gaps) == len(plain.information_gaps)


def test_callable_drafter_accepts_json_or_mapping() -> None:
    payload = _output().model_dump(mode="json")
    prompts: list[str] = []

    def fake_llm(prompt: str) -> str:
        prompts.append(prompt)
        return json.dumps(payload)

    draft = draft_brief(PROSE, CallableBriefDrafter(fake_llm, name="fake-llm"))
    assert draft.drafter == "fake-llm" and draft.brief.problem.decision_owner == "Ana Silva"
    assert PROSE in prompts[0] and '"unresolved"' in prompts[0]
    mapped = CallableBriefDrafter(lambda _p: payload, name="m", prompt_builder=str.upper)
    assert mapped.draft("x").brief.organisation.name == "Airline"
    with pytest.raises(ValidationError):
        CallableBriefDrafter(lambda _p: '{"brief": {}}', name="bad").draft("x")
    assert "brief" in drafter_output_schema()["properties"]
    assert "Do not invent numbers" in drafter_prompt("hello")
