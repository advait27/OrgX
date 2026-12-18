# OrgX — Organisational Intelligence Engineering

OrgX is an open-source research and engineering framework for connecting organisational objectives, management science, evidence, AI reasoning, technical implementation, and outcome measurement.

> Status: early research prototype. APIs and research constructs are provisional.

## Three coordinated workstreams

1. **OrgX Core** — deterministic Python primitives for organisational context, evidence, decisions, and traceability.
2. **OrgX Intelligence** — an agent skill that applies the OrgX methodology in compatible agent environments.
3. **OrgX Research** — theory, literature review, benchmarks, and reproducible evaluation.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
```

```python
from orgx import Organisation, DecisionEngine, EvidenceRegistry, EvidenceItem

organisation = Organisation(
    name="Airline Operations",
    objective="Reduce controllable operating costs",
    constraints=["Maintain safety standards", "Respect fleet availability"],
)

evidence = EvidenceRegistry()
evidence.add(EvidenceItem(
    evidence_id="ops-001",
    source="synthetic_demo_dataset",
    description="Illustrative operational cost observations",
    evidence_type="dataset",
    limitations=["Synthetic demonstration data; not operational evidence"],
))

decision = DecisionEngine(organisation).analyse(
    problem="Identify options to reduce controllable operating costs",
    evidence=evidence,
    options=["Improve resource allocation", "Reduce avoidable delays"],
)

print(decision.to_dict())
```

## Design principles

- Evidence before assertions.
- Separate facts, assumptions, hypotheses, and recommendations.
- Deterministic methods for deterministic tasks.
- Explicit uncertainty and evidence limitations.
- Human approval for consequential or side-effecting actions.
- Reproducible, versioned decision records.
- Provider- and orchestration-neutral core.

## Repository map

- `src/orgx/`: Python package
- `skills/orgx-intelligence/`: portable agent skill
- `research/`: research charter, hypotheses, evaluation plan
- `docs/`: architecture and project instructions
- `tests/`: initial tests

## Scope of this prototype

The first implementation provides typed organisational context, evidence registration, decision records, and a transparent baseline decision analysis. It does **not** yet perform autonomous research, optimise real operations, connect to enterprise systems, or validate business impact.

## License

Apache-2.0. See `LICENSE`.
