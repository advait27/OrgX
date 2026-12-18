# OrgX: Organisational Intelligence Engineering

OrgX is an open-source research and engineering project. It investigates how to connect
organisational objectives, management science, evidence, AI reasoning, technical execution
and measurable outcomes in one governed record, the **Decision Object**.

> **Status: pre-alpha research prototype (`0.2.0.dev0`).** Not published to PyPI. APIs and
> research constructs are provisional. No research claim has been validated; see
> [`research/CLAIMS_REGISTER.md`](research/CLAIMS_REGISTER.md).

## What exists today

| Area | Implemented and tested | Planned |
|---|---|---|
| Decision Object | Typed, immutable, versioned schema (0.2.0) with integrity invariants; JSON Schema in `schemas/` | Migrations, persistence |
| Evidence | Registry with provenance, SHA-256 fingerprints, derivation lineage, process/observation versions, structural sufficiency checks | Recomputation-based verification adapters (e.g. Veritas) |
| Management science | Method catalogue (11 methods), rule-based selection; weighted-sum MCDA, weight sensitivity, M/M/c queueing, seeded Monte Carlo, LP/MILP via SciPy/HiGHS (optional extra) | Forecasting, causal inference, DMAIC/SPC, CP, game theory, system dynamics |
| Decision lifecycle | State machine with guards | |
| Governance | Risk tiers, approval policy, human-only approvals with role checks, execution authorisation, hash-chained audit log | Persistence, external anchoring, calibrated policies |
| Workflows | Business-to-technology workflow; Markdown decision record that tags `[COMPUTED]` vs `[PROPOSED]` | Technology-to-business |
| Evaluation | Descriptive outcome-vs-target comparison | Decision-quality metrics, benchmark harness |
| Agent skill | `skills/orgx-intelligence/` with references, workflows, perspectives, scripts, templates | Cross-environment testing |
| Research | SLR protocol, seed related-work matrix, benchmark design, RDRs | Executing the review and experiments |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m orgx.examples.airline_turnaround   # synthetic end-to-end decision record
```

The example takes a (fictitious) hub-operations problem through ten steps: structure the
problem, record objectives and constraints, register evidence with hashes, detect missing
evidence, select a method, compute queueing and MCDA results, propose an analysis it
cannot run, write a recommendation (advice only), derive technical requirements and
success criteria, and list the human approvals required. It never approves itself.

## Design principles

- Evidence before assertions; registration is not verification.
- Facts, interpretations, assumptions, hypotheses, recommendations, approvals and
  executions are separate record types.
- Deterministic methods for deterministic tasks; an LLM never stands in for a solver.
- Every analysis is either computed (with implementation, executor, time, inputs hash) or
  proposed (no results).
- Only humans approve; side effects need an approval bound to that action.
- Provider- and orchestration-neutral core (one runtime dependency: pydantic).

## Repository map

- `src/orgx/` - Python package (`domain`, `evidence`, `methods`, `decision`, `governance`,
  `workflows`, `evaluation`, `schema`, `examples`)
- `schemas/` - generated JSON Schema for the Decision Object
- `skills/orgx-intelligence/` - agent skill
- `docs/` - architecture, ADRs, audits (MkDocs site)
- `research/` - charter, evaluation plan, SLR protocol, benchmark design, claims register
- `PROJECT_STATE.md` - current state and next steps (read first)

## Related projects

OrgX draws on, and is designed to integrate with, separate projects by the same founder:
Veritas (evidence-backed data investigation), EADIP (governed multi-agent decision
intelligence), HalluciMap, and published preprints on oversight-ready telemetry and
process-version-aware evidence recovery. See
[`docs/audit/existing-assets-review.md`](docs/audit/existing-assets-review.md).

## Licence

Apache-2.0. See `LICENSE` and `NOTICE`.
