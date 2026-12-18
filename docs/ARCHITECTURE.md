# OrgX Architecture — Initial Blueprint

## Architectural layers

### 1. Domain model
Canonical representations of organisation, objective, constraint, stakeholder, process, evidence, assumption, hypothesis, method, option, decision, approval and outcome.

### 2. Deterministic intelligence services
Problem structuring, evidence registry, method-selection rules, decision-record generation, optimisation/simulation adapters, evaluation and audit validation.

### 3. Agent interface
Agent Skills encode the OrgX workflow and specialist knowledge. Agents may call deterministic services, but must not fabricate execution results.

### 4. Integration adapters
Optional adapters for MCP, LangGraph, LLM providers, databases, BI tools and enterprise APIs. Core package remains provider-neutral.

### 5. Governance and observability
Provenance, versioning, permissions, human approvals, audit records, monitoring and incident review.

## Dependency direction

`domain -> services -> adapters`

The domain layer must not import LLM SDKs, orchestration frameworks, database drivers or cloud SDKs. Adapters depend on domain interfaces, never the reverse.

## Canonical decision lifecycle

`Discover -> Frame -> Evidence -> Model -> Evaluate options -> Approve -> Execute -> Measure -> Learn`

Every stage emits a versioned artifact and records its inputs, method, actor, timestamp, limitations and outputs.

## Initial package boundaries

- `orgx.core`: domain models and validation.
- `orgx.evidence`: evidence records, provenance and verification interfaces.
- `orgx.methods`: method catalogue and selection rules.
- `orgx.decision`: option analysis and decision records.
- `orgx.evaluation`: metrics and benchmark harness.
- `orgx.governance`: approval policy and audit checks.
- `orgx.adapters`: optional integrations.

The starter currently implements only a small subset of `orgx.core`. Other modules are planned, not implemented.

## Key architecture decisions

1. Use typed, serialisable domain objects.
2. Preserve source identifiers and versions; do not copy sensitive source content by default.
3. Use explicit status transitions for draft, reviewed, approved, executed and evaluated records.
4. Keep evidence authenticity distinct from evidence registration.
5. Keep recommendations distinct from approvals and actions.
6. Make deterministic analysis reproducible.
7. Require explicit human approval for side effects.
