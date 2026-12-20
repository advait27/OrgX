# OrgX: Organisational Intelligence Engineering

OrgX is an open-source research and engineering project. It investigates how to connect
organisational objectives, management science, evidence, AI reasoning, technical execution
and measurable outcomes in one governed record, the **Decision Object**.

> **Status: pre-alpha research prototype (`0.2.0.dev0`).** Not published to PyPI. APIs and
> research constructs are provisional. No research claim has been validated; see
> [`research/CLAIMS_REGISTER.md`](research/CLAIMS_REGISTER.md).

## Architecture

![OrgX architecture: a business leader frames a problem, workflows drive the evidence
engine, management-science methods and governance around one Decision Object, and a
human approver signs off before any execution](docs/assets/orgx-architecture.svg)

*Diagram generated with [Archify](https://github.com/tt-a1i/archify) from
[`docs/architecture/orgx-architecture.archify.json`](docs/architecture/orgx-architecture.archify.json),
with each component tied to source files in this repository. An interactive version is in
[`docs/assets/orgx-architecture.html`](docs/assets/orgx-architecture.html) (download and
open locally).*

How a decision flows through the library:

1. **Frame.** A business leader (directly or through an agent using the
   `orgx-intelligence` skill) states the problem, objectives, constraints and options.
2. **Workflows** (`orgx.workflows`) orchestrate the steps and write everything into a
   single, immutable, versioned **Decision Object** (`orgx.domain`).
3. **Evidence engine** (`orgx.evidence`) registers sources with provenance and SHA-256
   fingerprints, tracks derivation lineage, and flags missing or insufficient evidence.
4. **Management science** (`orgx.methods`) selects a method from the catalogue and runs
   deterministic computations (MCDA, sensitivity, queueing, Monte Carlo, LP/MILP through
   the optional SciPy/HiGHS extra). Anything not computed is recorded as *proposed*.
5. **Decision lifecycle** (`orgx.decision`) moves the record through guarded states.
6. **Governance** (`orgx.governance`) assigns a risk tier, derives the approvals needed,
   accepts approvals only from humans with the right role, and keeps a hash-chained audit
   log. No side-effecting execution is allowed without a matching approval.
7. **Decision record.** The workflow renders a Markdown record that tags every result as
   `[COMPUTED]` or `[PROPOSED]` for the human approver.

Veritas integration (recomputation-based evidence verification) is planned and not yet
implemented. More detail: [`docs/architecture/overview.md`](docs/architecture/overview.md)
and [`docs/architecture/domain-model.md`](docs/architecture/domain-model.md).

## What exists today

| Area | Implemented and tested | Planned |
|---|---|---|
| Decision Object | Typed, immutable, versioned schema (0.2.0) with integrity invariants; JSON Schema in `schemas/`; append-only in-memory and JSON file stores with a migration hook | Database-backed stores |
| Evidence | Registry with provenance, SHA-256 fingerprints, derivation lineage, process/observation versions, process-version guard, structural sufficiency checks | Recomputation-based verification adapters (e.g. Veritas) |
| Management science | Method catalogue (11 methods), rule-based selection; weighted-sum MCDA, weight sensitivity, M/M/c queueing, seeded Monte Carlo, LP/MILP via SciPy/HiGHS (optional extra) | Forecasting, causal inference, DMAIC/SPC, CP, game theory, system dynamics |
| Decision lifecycle | State machine with guards | |
| Governance | Risk tiers, approval policy, human-only approvals with role checks, execution authorisation, capability-state checks (principal, scope, validity), hash-chained audit log | Audit-log persistence, external anchoring, calibrated policies |
| Workflows | Business-to-technology and minimal technology-to-business workflows; Markdown decision record that tags `[COMPUTED]` vs `[PROPOSED]` | Richer technology-to-business (cost and capability models) |
| Evaluation | Descriptive outcome-vs-target comparison | Decision-quality metrics, benchmark harness |
| Agent skill | `skills/orgx-intelligence/` with references, workflows, perspectives, scripts, templates | Cross-environment testing |
| Research | SLR protocol, seed related-work matrix, benchmark design, RDRs | Executing the review and experiments |

## Quick start

Requires Python 3.10 or newer.

```bash
git clone https://github.com/advait27/orgx.git && cd orgx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"          # add ,optimisation for the LP/MILP extra
pytest
python -m orgx.examples.airline_turnaround   # synthetic end-to-end decision record
python -m orgx.examples.checkout_latency     # technology-to-business example (synthetic)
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

## Using the agent skill

`skills/orgx-intelligence/` is a self-contained agent skill (`SKILL.md` plus references,
workflows, perspective prompts, helper scripts and templates). Copy the folder into your
agent's skills directory. It teaches the agent to build Decision Objects, keep computed and
proposed work apart, and stop for human approval before any side effect.

## Contributing

See [`CONTRIBUTING.md`](CONTRIBUTING.md). Checks run in CI on Python 3.10 to 3.13:
`ruff check`, `ruff format --check`, `mypy --strict`, `pytest` (coverage gate 85%), a
package build and a strict MkDocs build.

## Related projects

OrgX draws on, and is designed to integrate with, separate projects by the same founder:
Veritas (evidence-backed data investigation), EADIP (governed multi-agent decision
intelligence), HalluciMap, and published preprints on oversight-ready telemetry and
process-version-aware evidence recovery. See
[`docs/audit/existing-assets-review.md`](docs/audit/existing-assets-review.md).

## Licence

Apache-2.0. See [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). The architecture diagram
was produced with Archify (Apache-2.0). The exported files under `docs/assets/` embed
Archify's viewer code and fonts (SIL Open Font License 1.1), with their licence notices
carried inside the files.
