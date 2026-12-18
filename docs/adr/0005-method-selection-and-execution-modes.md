# ADR-0005: Rule-based method selection; computed vs proposed analyses

- Status: Accepted (2026-12-18)
- Context: The charter forbids using an LLM in place of a solver and requires a clear
  line between computation and proposed analysis.
- Decision:
  1. A catalogue lists methods with `implemented` true or false. Selection is a transparent
     scoring rule over problem types and available inputs (`orgx.methods.selection`).
  2. `AnalysisResult.mode` is `computed` (deterministic OrgX code ran; implementation,
     executor, time and inputs hash recorded) or `proposed` (no outputs allowed).
- Alternatives: LLM-based selection (not reproducible; would make RQ3 circular); a learned
  selector (no training data yet).
- Consequences: The rules are a baseline for RQ3, to be evaluated against expert labels;
  they are not claimed to be good. Catalogued-only methods can be recommended but never
  reported as run.
