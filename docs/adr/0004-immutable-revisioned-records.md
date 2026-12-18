# ADR-0004: Immutable records with revision numbers

- Status: Accepted (2026-12-18)
- Context: Audit requires that a recorded decision cannot change silently.
- Decision: All domain models are frozen; collections are tuples. Every workflow step
  returns a new `DecisionObject` with `revision + 1`, re-validated in full.
- Alternatives: mutable models with change events (harder to guarantee invariants);
  event sourcing (planned for persistence, too heavy for the core now).
- Consequences: Re-validation costs O(size) per step, acceptable for decision-sized
  records. Persistence can store each revision or an event log later.
