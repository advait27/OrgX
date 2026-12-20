# Domain model and Decision Object (schema 0.2.0)

Machine-readable schema: `schemas/decision-object-0.2.0.schema.json` in the repository root (regenerate with `python -m orgx schema`).
Source of truth: `src/orgx/domain/`.

## 1. Formal definitions

Let a decision **D** be a tuple

D = (O, P, Obj, S, C, A, E, Cl, H, M, K, X, An, R, Rk, τ, Q, Ap, Ex, SC, Out, Ev, TR, G, Hist)

| Symbol | Element | Definition |
|---|---|---|
| O | Organisation | Context: identity, sector, priorities, processes (versioned), capabilities |
| P | Problem | Statement, decision question, owner, horizon |
| Obj | Objectives | Each optionally measurable: (KPI, baseline, target). Measurable iff all three set |
| S | Stakeholders | RACI role, interests, influence |
| C | Constraints | Hard (must hold) or soft (tradable); categorised |
| A | Assumptions | Propositions accepted without proof; status open/validated/invalidated |
| E | Evidence | Registered references with provenance (below) |
| Cl | Claims | Propositions typed *fact* or *interpretation*, with supporting and contradicting evidence and an optional process version |
| H | Hypotheses | Testable propositions forming a forest via `parent_id` |
| M | Method selection | Chosen method, rationale, alternatives, missing inputs |
| K | Criteria | Weighted, directed decision criteria |
| X | Options | Alternatives; each with a score per criterion carrying a **basis** |
| An | Analyses | Method applications, each `computed` or `proposed` |
| R | Recommendations | Advice to choose an option, authored by an actor |
| Rk, τ | Risks, risk tier | Risk register; governance tier |
| Q, Ap | Approval requirements, approvals | Required human roles; human verdicts |
| Ex | Executions | Actions with effect signature, authorisation binding and optional capability state (principal, scope, validity) |
| SC, Out, Ev | Success criteria, outcomes, evaluations | Measurement plan and results |
| TR, G | Technical requirements, information gaps | Implementation needs; known unknowns |
| Hist | History | Status transitions with actor and time |

## 2. Epistemic separation

| Category | Type | Can become |
|---|---|---|
| Observation reference | `EvidenceRecord` | supports or contradicts claims |
| Fact claim | `Claim(kind=fact)` | `verified` only via a named check |
| Interpretation | `Claim(kind=interpretation)` | never "verified" as fact; can be supported |
| Assumption | `Assumption` | validated or invalidated by evidence |
| Hypothesis | `Hypothesis` | supported, refuted or inconclusive |
| Recommendation | `Recommendation` | **never** an approval |
| Approval | `ApprovalRecord` | only from a human actor |
| Execution | `ExecutionRecord` | side effects only with a granted approval |

Score basis (`CriterionScore.basis`): `computed` (must cite an analysis), `evidence` (must
cite evidence), `expert_judgement`, `assumed`. The sufficiency report measures the share
of scores that are computed or evidence-based.

## 3. Invariants enforced on every `DecisionObject`

1. Identifiers are unique within each collection.
2. Every reference (evidence, objective, criterion, option, analysis, recommendation,
   risk, approval, requirement, execution, success criterion, hypothesis parent) resolves.
3. `ApprovalRecord.approver.kind == human`.
4. An `ExecutionRecord` whose effect is not `read` and whose status is not `planned` must
   cite an approval with outcome `granted`.
5. Status in {approved, executing, executed, evaluated} requires at least one granted
   approval of a recommendation.
6. `AnalysisResult(mode=proposed)` has empty outputs; `mode=computed` records
   implementation, executor and time.
7. All models are immutable; changes produce a new object with `revision + 1`.

Lifecycle guards (in `orgx.decision.lifecycle`) add: framed needs objectives; analysed
needs a method and an analysis; recommended needs a recommendation; approved needs every
approval requirement on a recommendation met by a human holding the role; rejected needs
a denial.

## 4. Evidence provenance model

```mermaid
classDiagram
  class EvidenceRecord {
    evidence_id
    kind (source typing)
    source: SourceRef(system, locator, version, retrieved_at)
    content_sha256
    observed_from / observed_to
    process_version
    observation_version
    derived_from[]  (derivation edges)
    sensitivity, synthetic, limitations[]
    verifications[]
  }
  class Verification { status; method; checked_at; checked_by: Actor; detail }
  EvidenceRecord "1" --> "*" Verification
  EvidenceRecord "*" --> "*" EvidenceRecord : derived_from
  Claim "*" --> "*" EvidenceRecord : supports / contradicts
  CriterionScore "*" --> "*" EvidenceRecord
  AnalysisResult "*" --> "*" EvidenceRecord
```

- Registration is not verification. `verified` means a named deterministic check passed
  (content hash today; recomputation via adapters later), never that the source is true.
- The registry requires parents to be registered first, so derivation graphs are acyclic.
- Process and observation versions follow the process-version evidence-recovery work: a
  change of process or of measurement must be visible rather than mixed.
- **Process-version guard** (`orgx.evidence.check_process_versions`, run inside
  `assess_sufficiency`): when a claim names a `process_version`, supporting evidence with
  a different version is *blocking* (`process-version-mismatch`), contradicting evidence
  with a different version is a warning, and evidence with no version is a warning
  (`process-version-unknown`). A claim with no version whose supporting evidence spans
  several versions gets `mixed-process-versions`. Matching is exact; OrgX does not decide
  which versions are equivalent.

## 5. Governance model

```mermaid
flowchart LR
  F[RiskFactors] --> T[classify_risk_tier]
  T --> P[ApprovalPolicy: tier -> roles]
  P --> Q[ApprovalRequirements per recommendation and per planned side effect]
  Q --> A[record_approval: human, role match]
  A --> L[transition to approved]
  A --> X[authorise_execution per action]
  L & X --> AU[AuditLog hash chain]
```

**Capability state.** An `ExecutionRecord` may carry a `CapabilityState`: the capability's
`principal` (the actor it was issued to), its `scope` (resource patterns, matched against
`ExecutionRecord.resource` with `fnmatch`) and a timezone-aware validity window with an
optional revocation time. The record is descriptive, so misuse can still be recorded and
seen. `orgx.governance.check_capabilities` reports principal mismatch, out-of-scope
resources and use outside the window as blocking, and `authorise_execution` refuses an
action with any blocking capability finding before it runs. Delegation is not modelled.

Default policy: low and medium tiers need the decision owner; high adds a risk officer;
critical adds an executive sponsor; every planned side effect needs the system owner.
There is no tier in which a recommendation is approved automatically. Thresholds are
defaults to be replaced by each organisation; they are not calibrated.

## 6. Versioning

`schema_version` is a literal (`"0.2.0"`). Breaking changes bump it and register a
migration in an `orgx.persistence.MigrationRegistry`; stores apply migrations on load
(ADR-0009). Optional fields with defaults (`translation`, `Claim.process_version`,
`ExecutionRecord.resource` and `capability_state`) were added within 0.2.0 before its
release and need no migration. The committed JSON Schema is regenerated and checked by a
test.
