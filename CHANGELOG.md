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
