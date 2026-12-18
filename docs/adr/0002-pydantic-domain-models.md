# ADR-0002: Pydantic v2 for domain models and JSON Schema

- Status: Accepted (2026-12-18)
- Context: The Decision Object needs typed nested models, validation, JSON round-trip
  and JSON Schema export. The starter used stdlib dataclasses with no validation.
- Options:
  1. Stdlib dataclasses plus a hand-written JSON Schema. No dependency; schema and code
     drift; validation hand-written.
  2. `attrs` + `cattrs` + separate schema tooling. Light, but schema generation is not
     first-class.
  3. Pydantic v2. One mature dependency; validation, serialisation and JSON Schema from
     the same source; already used by Veritas and EADIP.
- Decision: Option 3, pinned `pydantic>=2.7,<3`. It is the only mandatory runtime
  dependency.
- Consequences: Pydantic's major version is a constraint on users; models are frozen and
  use tuples for true immutability. The project instructions ask for approval before new
  mandatory dependencies; this is flagged to the owner and is easy to revisit while the
  API is pre-1.0.
