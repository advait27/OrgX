# Claims register

Every claim OrgX or its papers might make, with its current evidence status. Update this
file before writing any claim into README, docs or manuscripts.

Status: **V** verified by tests in this repo, **D** design property (true by construction,
tested), **H** hypothesis (needs experiment), **X** must not be claimed.

| # | Claim | Status | Evidence / required study |
|---|---|---|---|
| C1 | A `DecisionObject` cannot reach `approved` without a granted approval from a human | D | `tests/test_domain.py`, `tests/test_governance.py` |
| C2 | A side-effecting execution cannot be recorded as run without a granted approval naming it | D | `tests/test_domain.py` |
| C3 | Proposed analyses cannot carry results | D | `tests/test_domain.py` |
| C4 | The milestone example is reproducible (identical inputs hash and outputs) | V | `tests/test_workflow_example.py` |
| C5 | M/M/c implementation matches the Erlang C reference values | V | `tests/test_methods.py` |
| C6 | OrgX-guided workflows reduce constraint violations (H1) | H | Benchmark study, conditions A/B/C |
| C7 | Structured provenance improves reviewer agreement (H2) | H | Reviewer study with inter-rater reliability |
| C8 | Routing to deterministic methods improves analytical validity (H3) | H | Benchmark tasks with checkable answers |
| C9 | Rule-based method selection picks appropriate methods | H | Expert-labelled task set; agreement and error analysis |
| C10 | OrgX is novel | X | Only after SLR (RDR-0001) |
| C11 | OrgX improves business outcomes | X | Requires real deployments and causal design |
| C12 | Risk tiers are calibrated | X | Defaults only |
