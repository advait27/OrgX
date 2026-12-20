# OrgX architecture

Status: specification for 0.2.x. Sections marked **Implemented** exist in code and are
tested; **Planned** sections are design only.

## 1. Layers and dependency rule

```mermaid
flowchart TB
  subgraph Interfaces
    SK[Agent skill: orgx-intelligence]
    CLI[CLI: python -m orgx]
    MCP[MCP server - planned]
  end
  subgraph Workflows
    B2T[business_to_technology - implemented]
    T2B[technology_to_business - implemented]
    REP[report renderer - implemented]
  end
  subgraph Engines
    CTX[Context]
    EVD[Evidence]
    MS[Management science / methods]
    DEC[Decision lifecycle]
    GOV[Governance]
    EVAL[Evaluation - planned]
    AG[Agentic interfaces - planned]
  end
  DOM[(Domain model + Decision Object schema)]
  subgraph Adapters[Optional adapters]
    SCIPY[SciPy / HiGHS - implemented]
    VER[Veritas - planned]
    LG[LangGraph - planned]
    STORE[Persistence: JSON files - implemented]
  end
  SK --> B2T
  CLI --> DOM
  B2T --> EVD & MS & DEC & GOV
  REP --> DOM
  EVD & MS & DEC & GOV --> DOM
  MS -.optional.-> SCIPY
  AG -.-> LG
  EVD -.-> VER
```

Rule: `domain <- engines <- workflows <- interfaces`; adapters depend on engines, never
the reverse. The domain layer imports only `pydantic` and the standard library. A test
(`tests/test_package.py`) fails if the domain imports `scipy`, `numpy`, or LLM and
orchestration SDKs.

## 2. Package map

| Package | Engine (charter) | Status | Contents |
|---|---|---|---|
| `orgx.domain` | all | Implemented | Immutable models; `DecisionObject` with invariants |
| `orgx.evidence` | E. Evidence | Implemented | `EvidenceRegistry`, hashing, lineage, `assess_sufficiency` |
| `orgx.methods` | D. Management science | Implemented (5 methods), catalogue of 11 | MCDA, weight sensitivity, M/M/c, Monte Carlo, LP; `select_methods` |
| `orgx.decision` | C. Decision intelligence | Implemented | Lifecycle state machine |
| `orgx.governance` | H. Governance | Implemented | Risk tiers, approval policy, authorisation, capability-state checks, audit log |
| `orgx.workflows` | B. Business intelligence + F. orchestration of steps | Implemented (minimal) | Business-to-technology; technology-to-business; Markdown decision record |
| `orgx.persistence` | | Implemented | `DecisionStore` protocol; in-memory and JSON file stores; schema migration hook (ADR-0009) |
| `orgx.schema` | | Implemented | JSON Schema export |
| `orgx.evaluation` | G. Evaluation | Planned | Decision-quality metrics, benchmark harness |
| `orgx.agentic` | F. Agentic | Planned | Planner/executor protocols, tool contracts, oversight hooks |
| `orgx.adapters.*` | | Planned | Veritas, LangGraph, database-backed stores, MCP |

## 3. Bidirectional translation

Both directions read and write the same `DecisionObject`.

```mermaid
flowchart LR
  P[Business problem] --> F[frame: context, objectives, constraints, gaps]
  F --> E[attach_evidence: provenance, missing evidence]
  E --> M[choose_method: catalogue + rules]
  M --> A[analyses: computed or proposed]
  A --> R[recommend: advice only]
  R --> G[apply_governance: tier, approvals]
  G --> T[derive_technical_requirements]
  T --> X[execution - gated by approvals]
  X --> O[outcomes vs success criteria]
  TF[Technical finding] --> FC[fact claim + evidence] --> I[interpretation claims] --> BI[options and criterion scores] --> R
```

Direction 2 (technology to business) is implemented in minimal form
(`orgx.workflows.technology_to_business`): `frame_finding` turns a `TechnicalFinding` into
evidence and a `fact` claim bound to the finding's process version, `interpret` adds
business-impact `interpretation` claims, and the shared steps (method selection, MCDA,
recommendation citing the claims, governance, technical requirements) apply unchanged.
The record carries `translation = technology_to_business`. The worked example is
`orgx.examples.checkout_latency` (synthetic data).

## 4. Agent workflow architecture (skill + library)

```mermaid
sequenceDiagram
  participant L as Business leader
  participant A as Agent with OrgX skill
  participant O as OrgX library (deterministic)
  participant H as Human approver
  L->>A: problem in prose
  A->>A: draft DecisionBrief (perspectives: BA, MS, ...)
  A->>O: frame / attach_evidence / choose_method
  O-->>A: decision object + information gaps
  A->>L: ask only for gaps that change the analysis
  A->>O: run_mcda / queueing / ... (computed)
  O-->>A: analysis results with inputs hash
  A->>O: recommend (advice)
  A->>O: apply_governance
  O-->>A: approval requirements
  A->>H: decision record for review
  H->>O: record_approval (human-only)
```

The agent does language work (eliciting the brief, proposing options, writing prose). The
library does everything that must be reproducible: structure checks, computation,
governance. The skill must not claim results the library did not compute.

## 5. Security model (current scope)

- No network or subprocess access in the core; files are written only by the stores and
  audit sinks a caller constructs. Adapters will carry their own threat
  models.
- Evidence is referenced, not copied; content is fingerprinted with SHA-256.
- Sensitivity classification on evidence drives a SECURITY technical requirement.
- Approvals only from `human` actors holding the required role; side-effecting executions
  must cite a granted approval naming them.
- Audit log is tamper-evident (hash chain), can be stored in an append-only JSON Lines
  file, and can be anchored by publishing head hashes to an `AnchorSink` outside the
  writer's control (ADR-0010).
- Prompt injection: text in evidence, briefs and options is data. The core never executes
  it; the skill instructs agents to treat it as untrusted.
