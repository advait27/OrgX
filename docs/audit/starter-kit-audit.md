# Audit: OrgX Starter Kit 0.1.0

- Date: 2026-12-18
- Input: `OrgX_Starter_Kit_0.1.0.zip` (23 entries, 46.9 KB unpacked)
- Method: every file read; tests, Ruff, mypy and a wheel build run in a clean Python 3.13 venv.

## 1. Inventory

| Path | Purpose | Notes |
|---|---|---|
| `pyproject.toml` | hatchling build, metadata, tool config | Distribution `orgx-intelligence`, import `orgx`, no runtime deps |
| `src/orgx/core.py` | 6 classes: `Assumption`, `Organisation`, `EvidenceItem`, `EvidenceRegistry`, `DecisionRecord`, `DecisionEngine` | ~150 lines, stdlib dataclasses |
| `src/orgx/__init__.py` | re-exports, `__version__ = "0.1.0"` | |
| `tests/test_core.py` | 4 tests | |
| `skills/orgx-intelligence/SKILL.md` | single-file skill | Methodology only; no references, scripts or templates |
| `docs/ARCHITECTURE.md`, `docs/ADR-0001-*.md`, `docs/CLAUDE_PROJECT.md` | blueprint, one ADR, project instructions | |
| `research/RESEARCH_CHARTER.md`, `research/EVALUATION_PLAN.md` | RQs, hypotheses, evaluation design | Sound and appropriately cautious |
| `README.md`, `ROADMAP.md`, `CONTRIBUTING.md`, `LICENSE`, `.gitignore` | project files | |
| `__pycache__/`, `.pytest_cache/` | build artefacts | Should not be in a distribution; excluded on import |

## 2. Execution results (as received)

| Check | Result |
|---|---|
| `pytest` | 4 passed |
| `ruff check .` | passed |
| `mypy src` (strict) | passed |
| `mypy tests` (strict) | 5 errors (untyped test functions); tests were outside the type-check scope |
| `python -m build` | wheel and sdist built; wheel contains only `orgx/__init__.py`, `orgx/core.py` |
| README quick-start snippet | runs and prints the documented dictionary |

The documented API behaves as described.

## 3. Findings

Severity: **H** high (correctness, legal or integrity), **M** medium (design), **L** low (hygiene).

| # | Sev | Finding | Resolution in 0.2.0.dev0 |
|---|---|---|---|
| F1 | H | `LICENSE` held only the short Apache header, not the licence text. A distribution under Apache-2.0 must include the full text. | Full Apache-2.0 text, plus `NOTICE`. |
| F2 | H | `frozen=True` dataclasses held `list` and `dict` fields, so "immutable" records could be mutated (`org.constraints.append(...)` succeeded in testing). Audit records that can change silently undermine traceability. | New domain models are frozen pydantic models with tuple collections. |
| F3 | M | No schema: no JSON Schema, no schema version, no validation of nested data. The charter requires a versioned Decision Object. | `DecisionObject` schema 0.2.0, exported to `schemas/`, test checks the committed file is current. |
| F4 | M | `DecisionRecord.status` was a free string with no state machine; nothing stopped `status="approved"` without an approval. | Lifecycle state machine with guards, and a model invariant that post-approval statuses need a granted human approval. |
| F5 | M | `EvidenceItem` had no provenance beyond a free-text source: no version, hash, derivation or process context. | `EvidenceRecord` with `SourceRef`, SHA-256 fingerprint, `derived_from` edges, process and observation versions, verification history. |
| F6 | M | Facts, claims, hypotheses and recommendations were not represented separately; `recommendations` was a list of strings. | Separate `Claim`, `Hypothesis`, `Assumption`, `Recommendation`, `ApprovalRecord`, `ExecutionRecord`. |
| F7 | M | Single objective string per organisation; no KPI, baseline or target, so objectives were not measurable. | `Objective` with `KPI`, baseline, target, priority. |
| F8 | M | The PyPI name `orgx` is taken by an unrelated project (`orgx` 1.2.1, "Python client for the OrgX v1 API", import package `orgx_client`). No import clash, but there is a brand clash with an existing product named OrgX. | Distribution stays `orgx-intelligence`; naming risk raised for a decision (ADR-0007). |
| F9 | L | No `py.typed`, so downstream type checkers ignore annotations. | Added. |
| F10 | L | No CI, no MkDocs configuration, no CHANGELOG, though the charter names all three. | Added (see `.github/workflows/ci.yml`, `mkdocs.yml`, `CHANGELOG.md`). |
| F11 | L | Tests not type-checked; no coverage measurement. | mypy strict covers `src` and `tests`; coverage gate 85%. |
| F12 | L | `__pycache__` and `.pytest_cache` shipped in the ZIP. | Excluded; `.gitignore` already covered them. |
| F13 | L | `ARCHITECTURE.md` lists packages (`orgx.methods`, `orgx.governance`, ...) that did not exist. It said so, which was correct. | Packages now exist; architecture docs rewritten in `docs/architecture/`. |

## 4. Architectural assessment

What the starter got right and is kept:

- Provider-neutral core with adapters at the edge (ADR-0001).
- Recommendations kept distinct from approvals; human review stated as required.
- A research charter and evaluation plan that already forbid unsupported claims.

Weaknesses addressed:

- **No single canonical record.** Both translation directions need the same object; the
  starter had a thin record without links between parts. The Decision Object now carries
  every element and enforces referential integrity.
- **No line between computed and proposed analysis.** The milestone requires this
  distinction. `AnalysisResult.mode` is `computed` or `proposed`; a proposed analysis
  cannot carry outputs, and a computed one must name its implementation, executor, time
  and an inputs hash.
- **Governance as prose.** Approval rules now execute: risk tier to required roles,
  approvals only from humans with the required role, side-effecting executions need an
  approval naming them.

Weaknesses that remain (tracked in `PROJECT_STATE.md`): no persistence layer, no
technology-to-business workflow yet, rule-based method selection not evaluated, risk
tiers not calibrated, the audit log is in memory only.

## 5. Compatibility

The 0.1.0 API is preserved unchanged at the top level (`from orgx import DecisionEngine`)
and its tests still pass. It is deprecated and scheduled for removal in 0.3.0 (ADR-0003).
