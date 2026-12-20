# ADR-0009: DecisionStore protocol, JSON file store and migration hook

- Status: Accepted (2026-12-20)
- Context: Decision records lived only in memory, so a decision could not outlive the
  process that built it, and there was no way to read records written under an older
  schema. The roadmap asks for a persistence interface (JSON files first) and a schema
  migration hook, with pydantic as the only mandatory dependency (ADR-0002).
- Decision:
  - `orgx.persistence.DecisionStore` is a `typing.Protocol` with four methods: `save`,
    `load(decision_id, revision=None)`, `revisions` and `decision_ids`. Any backend
    (SQL, object storage, an event log) can implement it without subclassing.
  - Stores are append-only, following ADR-0004: a stored revision never changes. Saving
    an identical copy is a no-op; different content under a stored revision, or a
    revision lower than the latest, raises `RevisionConflictError`.
  - Two implementations ship in the core, using only the standard library:
    `InMemoryDecisionStore` and `JsonFileDecisionStore` (one pretty-printed JSON file
    per revision, `<root>/<percent-encoded id>/<revision:08d>.json`, written to a temp
    file and moved into place).
  - `MigrationRegistry` holds single-step migrations keyed by source `schema_version`.
    Stores apply the chain on every load, before validation. The registry sets
    `schema_version` after each step and never mutates the caller's payload. The default
    registry is empty: 0.2.0 is the first persisted schema, and the 0.1.0 prototype
    record is a different model that is not migrated (ADR-0003).
- Alternatives: SQLite (stdlib, but harder to diff and review than JSON files); an event
  log (more faithful to ADR-0004, but every reader would need to replay events);
  overwriting the latest record (loses the audit trail).
- Consequences: Records are human-readable and diffable, and old revisions stay
  available. The JSON store assumes one writer per decision and does not lock; a
  multi-writer backend should implement the protocol with real concurrency control.
  Adding optional fields with defaults (as 0.2.0 does for capability state and claim
  process versions) needs no migration; renaming or removing a field does.
