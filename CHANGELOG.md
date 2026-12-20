# Changelog

All notable changes to this project are documented here. Format: Keep a Changelog.
Versions follow SemVer; pre-1.0 minor versions may break APIs.

## [Unreleased] - 0.2.0.dev0

### Added
- `orgx.domain`: immutable pydantic models and the versioned `DecisionObject` (schema
  0.2.0) with referential-integrity and governance invariants.
- `orgx.evidence`: `EvidenceRegistry` (hashing, lineage, verification history) and
  `assess_sufficiency`.
- `orgx.methods`: method catalogue, `select_methods`, `weighted_sum`, `weight_sensitivity`,
  `mmc`, `monte_carlo`, `linear_program` (optional SciPy extra).
- `orgx.decision`: lifecycle state machine.
- `orgx.governance`: risk tiers, approval policy, `record_approval`,
  `authorise_execution`, hash-chained `AuditLog`.
- `orgx.workflows`: business-to-technology workflow and `render_markdown`.
- `orgx.evaluation.assess_outcomes`; `orgx.schema`; `python -m orgx {schema,version}`.
- Synthetic end-to-end example `orgx.examples.airline_turnaround`.
- `orgx.persistence`: `DecisionStore` protocol, append-only `InMemoryDecisionStore` and
  `JsonFileDecisionStore`, and `MigrationRegistry` applied on load (ADR-0009).
- Process-version guard: `Claim.process_version` and `orgx.evidence.check_process_versions`,
  run by `assess_sufficiency` (mismatched supporting evidence is blocking).
- Technology-to-business workflow: `TechnicalFinding`, `frame_finding`, `interpret`;
  `recommend(..., claim_ids=...)`; `DecisionObject.translation`; synthetic example
  `orgx.examples.checkout_latency`.
- Capability state: `CapabilityState` (principal, scope, validity, revocation) and
  `ExecutionRecord.resource` / `capability_state`; `orgx.governance.check_capabilities`;
  `authorise_execution(..., at=...)` refuses blocking capability findings.
- Decision record renders claims, the translation direction and executions with
  capability findings.
- Skill package with references, workflows, perspectives, scripts and templates.
- Research: SLR protocol, seed related-work matrix, benchmark design, claims register,
  RDRs. Docs: architecture, ADR-0002..0008, audits. CI workflow, MkDocs config.

### Changed
- Full Apache-2.0 licence text (the starter contained only the header); `NOTICE` added.
- mypy strict now covers tests; coverage gate 85%.

### Deprecated
- Top-level 0.1.0 API (`orgx.DecisionEngine`, `orgx.Organisation`, ...); removal in 0.3.0.

## [0.1.0] - starter kit
- Initial prototype models, in-memory evidence registry, baseline decision record, skill,
  research charter.
