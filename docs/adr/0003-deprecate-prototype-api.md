# ADR-0003: Keep the 0.1.0 API, deprecated, until 0.3.0

- Status: Accepted (2026-12-18)
- Context: The new domain model reuses names (`Organisation`, `Assumption`) with
  different shapes. Project rules ask for care with breaking changes.
- Decision: The 0.1.0 classes stay importable from `orgx` unchanged (`orgx.core`). New
  code uses `orgx.domain`, `orgx.workflows` and the other subpackages. The old API is
  removed in 0.3.0.
- Consequences: Two `Organisation` classes coexist for one minor version. Documentation
  points only to the new API.
