# Getting started

```bash
git clone <repository-url> && cd orgx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # core needs only pydantic; dev adds scipy, pytest, ruff, mypy
pytest
python -m orgx.examples.airline_turnaround   # prints a full decision record (synthetic)
python -m orgx.examples.checkout_latency     # technology-to-business example (synthetic)
python -m orgx schema                        # prints the Decision Object JSON Schema
```

## Minimal use

```python
from orgx.domain import Organisation, ProblemStatement, Objective
from orgx.workflows import DecisionBrief, frame, render_markdown

brief = DecisionBrief(
    organisation=Organisation(organisation_id="org-1", name="Example Ltd"),
    problem=ProblemStatement(
        statement="Customer onboarding takes too long.",
        decision_question="How should onboarding be shortened?",
    ),
    objectives=(Objective(objective_id="obj-1", statement="Shorten onboarding"),),
)
decision = frame(brief)
for gap in decision.information_gaps:
    print(gap.priority.value, gap.description)
```

`frame` reports what is missing (decision owner, KPI and target, success criteria,
options). The full flow, with evidence, method selection, computed analyses,
recommendation, governance and technical requirements, is in
`src/orgx/examples/airline_turnaround.py`.

## Saving and loading decisions

```python
from orgx.persistence import JsonFileDecisionStore

store = JsonFileDecisionStore("decisions")
store.save(decision)                       # appends; stored revisions never change
latest = store.load(decision.decision_id)  # or store.load(id, revision=1)
```

Stores are append-only (ADR-0009). Records written under an older schema are migrated on
load through `orgx.persistence.MigrationRegistry`.

## From a technical finding to a business decision

`orgx.workflows.frame_finding` starts the other direction: a `TechnicalFinding` with its
evidence becomes a fact claim, `interpret` adds business-impact claims, and the same
method, recommendation and governance steps follow. See
`src/orgx/examples/checkout_latency.py`.
