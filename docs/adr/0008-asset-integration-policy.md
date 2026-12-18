# ADR-0008: Integrate existing projects through adapters, not merges

- Status: Accepted (2026-12-18)
- Context: Veritas, EADIP, HalluciMap and the research artifacts have their own licences,
  stacks and authorship. See `docs/audit/existing-assets-review.md`.
- Decision: OrgX core takes concepts (with attribution in docs) and integrates running
  systems only through optional adapters that map their outputs to OrgX evidence,
  claims and verifications. No source is copied without a compatible licence and a
  provenance note.
- Consequences: The core stays light and provider-neutral; each project keeps its identity
  and can be cited separately.
