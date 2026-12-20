# Review of existing research and engineering assets

- Date: 2026-12-18
- Sources: public GitHub repositories under `advait27` (shallow clones of the default
  branch on this date), the local copy of Veritas (same commit, `b880bdf`), and the papers
  in `advait27/AI-Research`.
- MLOpter, FinFeatures and FraudGuard were not publicly available at review time and are
  listed as **not reviewed**.

## 1. Summary recommendation

| Asset | Licence | Tests run here | Recommendation | Boundary |
|---|---|---|---|---|
| Veritas | Apache-2.0 | 241 passed with locked deps; 35 fail and 2 collection errors with latest `mcp` 2.x and `duckdb` 2.x | **Integrate via adapter** (MCP / optional extra), do not copy | OrgX consumes Veritas findings as `EvidenceRecord(kind=query_result)` with verification history |
| EADIP | MIT | 400 unit tests passed | **Reference architecture**; adapt patterns, no code dependency | OrgX governance and verification vocabulary aligned (verified / conflicting / unverified; read vs side-effecting effects; approval before action) |
| HalluciMap | MIT | not run (needs LLM API keys) | **Reference**; later optional evaluation adapter | LLM reliability is an input to evaluation, not a core concern |
| Process-version evidence recovery (paper + code) | No licence file in repo | not run | **Adapt concepts** now (process and observation versions on evidence); code reuse needs a licence | `EvidenceRecord.process_version`, `observation_version`; future Six Sigma module |
| Oversight-ready telemetry (paper + `ortel`) | No licence file in repo | not run | **Adapt concepts**: the six attribute groups map onto OrgX records | See section 3 |
| AdequacyBench (paper + `adqbench`) | Code released "to support replication"; no licence file | not run | **Reference** for benchmark methodology (ground truth by construction) | Informs RQ2 and the benchmark design |
| FDE systems-engineering paper | Preprint (Zenodo DOI) | n/a | **Reference** for the lifecycle and verification-gap framing | Informs RQ1 and the technology-to-business direction |
| Finance AutoML (`finautoml`) | MIT with placeholder copyright ("YYYY Your Name") | not run | **Leave independent** | Fix licence placeholder before any reuse |
| ESGProfiler | none | not run | **Leave independent** | Commits include `build/`, `dist/`, `__pycache__/` |
| FinFeatures, FraudGuard, MLOpter | unknown | not reviewed | Review when available | |

Reasons for not merging repositories into OrgX: each has its own identity, licence,
dependency stack (EADIP: FastAPI, LiteLLM, Postgres; Veritas: DuckDB, MCP, statsmodels;
HalluciMap: torch, transformers), and research contribution. Merging would make the OrgX
core heavy and provider-dependent, against ADR-0001, and would blur provenance.

## 2. Per-asset notes

### Veritas (Apache-2.0, `0.1.0` alpha)
- MCP server with nine tools; DuckDB analysis; sandboxed Python; findings registry;
  deterministic claim verification that re-reads each numeric claim from a persisted
  artifact and rejects prose numbers with no backing claim; discovery with
  Benjamini-Hochberg FDR control and effect-size floors; seeded eval suite with planted
  causes.
- Strong decision log (`DECISIONS.md`), strict mypy, coverage gate, `uv.lock`.
- **Issue found:** runtime dependencies are unbounded (`mcp>=1.2`, `duckdb>=1.1`). A plain
  `pip install` today resolves `mcp` 2.x (FastMCP renamed) and `duckdb` 2.x (stricter
  result handling); 35 tests fail and the server module does not import. With the
  versions in `uv.lock` (`mcp 1.27.2`, `duckdb 1.5.3`) all 241 tests pass. The documented
  `uvx --from git+...` quick start may resolve unlocked versions; worth adding upper bounds.
- OrgX relationship: Veritas is the natural *evidence producer* for root-cause problems.
  OrgX's catalogue lists `investigation.hypothesis_tree` as catalogued-only and points to
  Veritas. A future `orgx.adapters.veritas` would map a verified Veritas `Finding` to an
  OrgX `Claim` plus `EvidenceRecord` with a `Verification(method="veritas.verify_finding")`.

### EADIP (MIT)
- Governed multi-agent investigation platform: planner, retrieval (incl. GraphRAG), NL→SQL
  behind a `sqlglot` safety gate, recomputation-based verification of numbers, evidence
  bundles with row hashes, RBAC deny-by-default, Postgres RLS, hash-chained audit log,
  MCP tool registry with per-tool permission descriptors, human approval for
  side-effecting tools. 14 ADRs.
- OrgX relationship: the reference for the *agentic and governance engines*. Concepts
  adopted: effect typing (`read` vs side-effecting), approval before action,
  verified/conflicting/unverified statuses, hash-chained audit with the same documented
  limitation (an actor who can rewrite the whole chain is not detected without an
  external anchor). Not adopted: the service stack itself; OrgX core stays a library.

### HalluciMap (MIT)
- Probes a model across domains, scores self-consistency, builds a persistent risk atlas.
- Heavy dependencies (torch, transformers, provider SDKs) and live API calls.
- OrgX relationship: an optional evaluation input (LLM reliability per domain) for the
  benchmark's single-LLM and multi-agent baselines. Never a core dependency.

### Process-version-aware evidence recovery (paper, DOI 10.5281/zenodo.23834103)
- Contribution: an executable distinction between *benefit*, *evidence admissibility* and
  *claim identity*; evidence bound to process and observation versions; a monitor that
  refuses endorsement when versions differ.
- OrgX adoption: `EvidenceRecord.process_version` and `observation_version` exist, and
  `Claim.process_version` with a version guard in `assess_sufficiency` refuses (blocks)
  supporting evidence from another process version (2026-12-20). Observation versions
  are recorded but not yet guarded. Next step: a Six Sigma DMAIC module.

### Oversight-ready telemetry (paper, DOI 10.5281/zenodo.25154966) and AdequacyBench
- Reported result: six attribute groups (reviewer typing, source typing, derivation edges,
  capability state, effect signature, authorisation binding) suffice for full, checkable
  adequacy on the authors' benchmark of six oversight determinations.
- OrgX adoption (design, not a validated claim for OrgX): see section 3.

## 3. Mapping: oversight attribute groups to OrgX records

| Attribute group (paper) | OrgX field |
|---|---|
| Reviewer typing | `Actor.kind` on `ApprovalRecord.approver` (human-only invariant) |
| Source typing | `EvidenceRecord.kind`, `sensitivity`, `synthetic` |
| Derivation edges | `EvidenceRecord.derived_from`; `CriterionScore.analysis_id` / `evidence_ids` |
| Capability state | `ExecutionRecord.capability` and `capability_state` (`CapabilityState`: principal, scope, validity window, revocation); checked by `check_capabilities` and `authorise_execution` |
| Effect signature | `ExecutionRecord.effect` (`read`, `write`, `external`, `irreversible`) |
| Authorisation binding | `ExecutionRecord.authorised_by_approval_id` and invariant that it names a granted approval of that execution |

Capability state was modelled on 2026-12-20; delegation chains are not. Whether OrgX
decision records are adequate for the paper's determinations is an open research question
(RQ2), not a claim.

## 4. Licensing actions recommended to the owner

1. Add a licence to `AI-Research` (or per artifact) if code reuse in OrgX is intended.
2. Replace the placeholder copyright in `finautoml/LICENSE`.
3. Add a licence to ESGProfiler if it is meant to be open source.
4. Bound `mcp` and `duckdb` in Veritas's `pyproject.toml`.
