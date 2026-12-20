# OrgX project state

Read this first in every new session. Update it at the end of every session.

- Last updated: 2026-12-20
- Version: `0.2.0.dev0` (unreleased)
- Default branch: `main`; remote `https://github.com/advait27/orgx` (public)

## Where things are
- Code: `src/orgx/`; tests: `tests/`; schema: `schemas/decision-object-0.2.0.schema.json`
- Architecture: `docs/architecture/`; decisions: `docs/adr/` (0001-0010)
- Audits: `docs/audit/starter-kit-audit.md`, `docs/audit/existing-assets-review.md`
- Skill: `skills/orgx-intelligence/`
- Research: `research/` (start with `research/README.md` and `CLAIMS_REGISTER.md`)

## Verified status (2026-12-20)
- `pytest`: 149 passed on Python 3.13 (known-gaps branch; 119 on the 0.2.0 branch)
- Coverage 97.7% (gate 85%); `ruff check`, `ruff format --check`, `mypy --strict` (src and
  tests) clean; `mkdocs build --strict` clean
- CI workflow in `.github/workflows/ci.yml`; first run on `main` was green (2026-12-18)
- Known: with pydantic 2.7 (the declared minimum) the generated JSON Schema differs in
  form from the committed one, so `test_committed_schema_is_current` fails there; CI uses
  the latest pydantic. Pre-existing, not a behaviour difference.

## Milestone 0.2.0 completion (done 2026-12-20, branch `claude/project-thread-wmnweb`)
1. Persistence: `orgx.persistence` - `DecisionStore` protocol, append-only in-memory and
   JSON file stores, `MigrationRegistry` applied on load (ADR-0009). Default registry is
   empty (0.2.0 is the first persisted schema).
2. Process-version guard: `Claim.process_version`; `check_process_versions` runs inside
   `assess_sufficiency` (mismatched supporting evidence is blocking).
3. Technology-to-business workflow: `TechnicalFinding`, `frame_finding`, `interpret`,
   `recommend(claim_ids=...)`, `DecisionObject.translation`; example
   `orgx.examples.checkout_latency` (synthetic).
4. Capability state: `CapabilityState` on `ExecutionRecord` (principal, scope, validity,
   revocation) plus `resource`; `check_capabilities`; `authorise_execution` refuses
   blocking capability findings.
All new Decision Object fields are optional with defaults; schema stays `0.2.0`
(unreleased), and no new dependency was added.

## Known-gaps work (done 2026-12-20, branch `claude/project-thread-9duvbm`, ADR-0010)
Stacked on the 0.2.0 completion branch. No schema change, no new dependency.
1. `RiskPolicy` and `SelectionWeights`: configurable, validated, JSON-loadable; defaults
   unchanged. `orgx.evaluation.evaluate_risk_policy` / `evaluate_selection` calibrate
   against reviewer-labelled cases; shipped reference cases are author-written, not
   empirical.
2. Audit log: `AuditSink` (`InMemoryAuditSink`, `JsonlAuditSink`), `AnchorSink`
   (`JsonlAnchorSink`), `AuditLog.anchor()` / `check()`; a broken stored chain is never
   extended.
3. Prose intake: `BriefDrafter` protocol, `draft_brief` (provenance + grounding of quotes
   and numbers), `frame_from_draft` (gaps), `CallableBriefDrafter` for any LLM client.
4. Evidence-quality checks in `assess_sufficiency`: independence via derivation roots,
   judgement-only facts, tainted derivations (blocking), cycles, overconfidence, mixed
   observation versions per source, staleness with `as_of`; custom checks pluggable.

## Decisions waiting on the owner
1. Naming: owner chose to keep OrgX for now (ADR-0007); revisit before first PyPI release.
2. Pydantic as the single mandatory dependency (ADR-0002) - accepted provisionally.
3. Repository hosting: public GitHub repository `advait27/orgx` (owner decision 2026-12-18).
4. Licences for `AI-Research` code, `finautoml` placeholder, ESGProfiler (asset review section 4).

## Next steps
1. Owner review and merge of the 0.2.0 completion PR; then tag `0.2.0` (naming decision
   ADR-0007 should be revisited before any PyPI release).
2. 0.3.0 management-science engine (see `ROADMAP.md`): DMAIC/SPC on process-version-aware
   evidence, CP-SAT and forecasting extras, remove the deprecated 0.1.0 API.
3. Guard observation versions as well as process versions; model capability delegation.
4. Label real reviewer cases for risk tiers and method selection and run the calibration
   functions; ship a production `AnchorSink` (for example a WORM bucket or git) as an
   optional adapter.

## Known limitations
- Method selection rules and risk-tier thresholds are configurable and can be calibrated,
  but the shipped defaults are still not empirically validated.
- Audit anchoring is only as strong as the anchor store; only a JSON Lines anchor sink
  ships. Audit and JSON stores assume a single writer.
- JSON file store assumes one writer per decision (no locking).
- Process-version matching is exact string equality; capability delegation is not modelled.
- Technology-to-business is minimal: impact claims and options are authored by an analyst
  or agent; OrgX does not estimate business impact itself.
- OrgX does not read prose itself; intake needs a pluggable drafter, and grounding checks
  are lexical (quotes and numbers must appear in the text), not semantic.
- Evidence-quality checks use provenance metadata; they cannot judge whether evidence is
  true or whether a claim follows from it.
- Example uses synthetic data only.
