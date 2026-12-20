# ADR-0010: Configurable rules, anchored audit log, prose intake and evidence-quality checks

- Status: Accepted (2026-12-20)
- Context: After the 0.2.0 completion work, four known limitations remained: method
  selection rules and risk-tier thresholds were hard-coded, unvalidated defaults; the
  audit log lived only in memory and could not be anchored outside it; `frame` could not
  start from prose; and sufficiency checks were structural only. Pydantic remains the
  only mandatory dependency (ADR-0002) and the core must stay provider-neutral
  (ADR-0001).
- Decision:
  - **Configurable, validated rules.** `orgx.governance.RiskPolicy` holds the exposure
    thresholds (with an optional critical threshold) and the tier each factor raises a
    decision to. `orgx.methods.SelectionWeights` holds the selection score weights.
    Both are pydantic models that reject inconsistent configurations (for example a high
    threshold below the medium one, an irreversible decision ranked below a costly one,
    safety below `high`, or convenience bonuses that could outweigh problem fit), and
    both load from JSON. `classify_risk_tier`, `apply_governance`, `select_methods` and
    `choose_method` accept them; the defaults reproduce the previous behaviour exactly.
    `TierAssessment.policy_id` records which policy produced a tier.
  - **Calibration, not claimed validation.** `orgx.evaluation.evaluate_risk_policy` and
    `evaluate_selection` compare a configuration with reviewer-labelled cases. Risk
    results separate *under-classified* cases (fewer approvals than reviewers want) from
    over-classified ones. The shipped `REFERENCE_*_CASES` encode the documented intent of
    the defaults; they are regression checks, not empirical validation, and say so.
  - **Pluggable, anchorable audit log.** `AuditLog` takes an `AuditSink`
    (`InMemoryAuditSink`, default; `JsonlAuditSink`, one JSON entry per line, fsynced) and
    an optional `AnchorSink` (`JsonlAnchorSink` provided). Opening a log re-verifies the
    stored chain and refuses to extend a broken one. `AuditLog.anchor()` publishes an
    `AuditAnchor` (log id, last sequence, head hash); `AuditLog.check()` re-reads the sink
    and verifies the chain plus every anchor, detecting rewrites and deletions up to the
    latest anchor. Payloads are normalised to JSON-compatible values on append so that
    hashes survive a file round trip. Hash rule (unchanged): SHA-256 of the canonical JSON
    (sorted keys, no whitespace) of `sequence`, `at` (ISO 8601), `actor`, `event`,
    `subject_id`, `payload` and `previous_hash`; the genesis hash is 64 zeros.
  - **Prose intake behind a protocol.** `orgx.workflows.BriefDrafter` is a protocol
    (`name`, `draft(text) -> DrafterOutput`). `draft_brief` records provenance (drafter,
    SHA-256 of the source text, time) and checks grounding: each cited quote must occur in
    the text and each numeric baseline or target must be written in it.
    `frame_from_draft` turns unresolved questions, ungrounded citations and ungrounded
    numbers into information gaps, plus a high-priority gap until a human reviewer is
    named. `CallableBriefDrafter` adapts any `prompt -> JSON` function (such as an LLM
    client the caller already has) and `drafter_prompt` builds a provider-neutral prompt.
    No language-model package is a dependency.
  - **Evidence-quality checks.** `check_evidence_quality`, run by `assess_sufficiency`,
    uses provenance to flag non-independent corroboration (shared derivation roots),
    facts supported only by interviews or expert judgement, evidence derived from refuted
    evidence (blocking), derivation cycles, confidence that outruns support, mixed
    observation versions within one source system, and (only with an `as_of` time) stale
    evidence. Thresholds live in `SufficiencyPolicy`; organisations add their own checks
    through `assess_sufficiency(..., checks=[...])`.
- Alternatives: shipping an LLM client for intake (rejected: adds a mandatory or
  provider-specific dependency); signing audit entries (deferred: needs key management,
  and anchoring already detects whole-log rewrites when the anchor store is out of the
  writer's reach); NLP-based claim/evidence entailment checks (rejected for the core: not
  deterministic, and would need a model dependency).
- Consequences: No Decision Object schema change and no new dependency. All new checks
  are warnings except `tainted-derivation`, so existing decisions only gain blocking
  findings when evidence really derives from refuted evidence. Anchoring is only as
  strong as the anchor store: `JsonlAnchorSink` on the same disk as the log only guards
  against accidents. The default thresholds are still unvalidated; organisations should
  label their own cases and run the calibration functions.
