# Founder's prior work mapped to OrgX

Sources: papers and code in `advait27/AI-Research` and the Veritas, EADIP and HalluciMap
repositories (see `docs/audit/existing-assets-review.md`). CVs were not available to this
review, so professional background is taken from the project brief only.

| Prior work | Reported contribution (as stated by the work) | OrgX component | What OrgX may NOT claim from it |
|---|---|---|---|
| Oversight-ready telemetry (preprint) | Six attribute groups suffice for checkable adequacy on its benchmark; 7.6% size overhead over OTel spans | `Actor.kind`, `EvidenceRecord.kind/derived_from`, `ExecutionRecord.effect/capability/authorised_by_approval_id` | That OrgX records are adequate: untested on OrgX |
| AdequacyBench (preprint + code) | Weak records fail silently; ground-truth-by-construction benchmark | Benchmark methodology (RQ2) | Any result about OrgX |
| Process-version evidence recovery (preprint + code) | Executable distinction between benefit, admissibility and claim identity | `process_version`, `observation_version`; planned Six Sigma module | Industrial effectiveness (the paper itself disclaims it) |
| FDE systems engineering (preprint) | Requirements discoverable only through operation; verification gap across firm boundary | Technology-to-business direction; RQ1 framing | Empirical validation of OrgX lifecycle |
| Veritas | Receipts-or-it-didn't-happen numeric verification; FDR-controlled discovery | Evidence verification adapter; `investigation.hypothesis_tree` | That OrgX core performs these checks (it does not yet) |
| EADIP | Recompute-to-verify; approval before side effects; hash-chained audit | Governance and verification vocabulary | That OrgX has EADIP's production controls (RLS, OIDC, etc.) |
| HalluciMap | Domain-level hallucination risk atlas | Future evaluation input | Anything about decision quality |
