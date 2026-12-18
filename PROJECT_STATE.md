# OrgX project state

Read this first in every new session. Update it at the end of every session.

- Last updated: 2026-12-18
- Version: `0.2.0.dev0` (unreleased)
- Default branch: `main`; remote `https://github.com/advait27/orgx` (public)

## Where things are
- Code: `src/orgx/`; tests: `tests/`; schema: `schemas/decision-object-0.2.0.schema.json`
- Architecture: `docs/architecture/`; decisions: `docs/adr/` (0001-0008)
- Audits: `docs/audit/starter-kit-audit.md`, `docs/audit/existing-assets-review.md`
- Skill: `skills/orgx-intelligence/`
- Research: `research/` (start with `research/README.md` and `CLAIMS_REGISTER.md`)

## Verified status (2026-12-18)
- `pytest`: 71 passed on Python 3.13; 70 passed + 1 skipped on Python 3.10
- Coverage 95.9% (gate 85%); `ruff check`, `ruff format --check`, `mypy --strict` (src and
  tests) clean; `mkdocs build --strict` clean; wheel builds
- CI workflow defined in `.github/workflows/ci.yml`

## Decisions waiting on the owner
1. Naming: owner chose to keep OrgX for now (ADR-0007); revisit before first PyPI release.
2. Pydantic as the single mandatory dependency (ADR-0002) - accepted provisionally.
3. Repository hosting: public GitHub repository `advait27/orgx` (owner decision 2026-12-18).
4. Licences for `AI-Research` code, `finautoml` placeholder, ESGProfiler (asset review section 4).

## Next milestone (0.2.0 completion)
1. Persistence interface (`DecisionStore` protocol + JSON file store) and migration hook.
2. Process-version guard: flag evidence whose `process_version` differs from the claim's.
3. Minimal technology-to-business workflow: technical finding -> claims -> options -> same
   governance.
4. Capability state on `ExecutionRecord` (scope, principal, validity) per the
   oversight-telemetry mapping.
5. Check the first GitHub Actions CI run and fix any environment differences.

## Known limitations
- Method selection rules and risk-tier thresholds are unvalidated defaults.
- Audit log is in memory and not externally anchored.
- `frame` cannot read prose; an agent or analyst must produce the `DecisionBrief`.
- Sufficiency checks are structural only.
- Example uses synthetic data only.
