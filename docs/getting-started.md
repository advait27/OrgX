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
store.save(decision)  # appends; stored revisions never change
latest = store.load(decision.decision_id)  # or store.load(id, revision=1)
```

Stores are append-only (ADR-0009). Records written under an older schema are migrated on
load through `orgx.persistence.MigrationRegistry`.

## From a technical finding to a business decision

`orgx.workflows.frame_finding` starts the other direction: a `TechnicalFinding` with its
evidence becomes a fact claim, `interpret` adds business-impact claims, and the same
method, recommendation and governance steps follow. See
`src/orgx/examples/checkout_latency.py`.

## Configuring rules and checking them against your cases

Risk thresholds and method-selection weights are configurable and validated. The defaults
are unvalidated starting points; check your own policy against cases your reviewers have
labelled.

```python
from orgx.evaluation import RiskCase, evaluate_risk_policy
from orgx.governance import RiskFactors, RiskPolicy
from orgx.domain import RiskTier

policy = RiskPolicy.from_json_file("risk-policy.json")  # or RiskPolicy(...)
cases = [
    RiskCase(
        case_id="vendor-lock-in",
        factors=RiskFactors(reversibility="costly_to_reverse"),
        expected_tier=RiskTier.HIGH,
    )
]
report = evaluate_risk_policy(cases, policy)
print(report.agreement, report.under_classified)  # under-classified = too few approvals
```

Pass the policy to `apply_governance(decision, factors, risk_policy=policy)`, and
`SelectionWeights` to `choose_method(decision, profile, weights)`.

## Persisting and anchoring the audit log

```python
from orgx.governance import AuditLog, JsonlAnchorSink, JsonlAuditSink

log = AuditLog(
    JsonlAuditSink("audit.jsonl"),
    anchor_sink=JsonlAnchorSink("/mnt/auditor/anchors.jsonl"),
)
log.append(actor, "approval.granted", "rec-1", {"note": "ok"})
log.anchor()  # publish the head hash somewhere the log writer cannot rewrite
assert log.check().ok
```

## Starting from prose

OrgX does not read prose itself. Plug in any drafter, for example your own LLM client:

```python
from orgx.workflows import CallableBriefDrafter, draft_brief, frame_from_draft

drafter = CallableBriefDrafter(my_llm_call, name="my-model-2026-12")  # prompt -> JSON
draft = draft_brief(text, drafter)
decision = frame_from_draft(draft)  # ungrounded quotes/numbers and open questions -> gaps
```
