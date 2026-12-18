# OrgX Enterprise Decision Benchmark: design (draft v0.1)

No tasks have been run and no results exist.

## Purpose
Compare (A) single-LLM, (B) generic multi-agent and (C) OrgX-guided workflows on decision
tasks whose correct properties are checkable, to test H1-H3.

## Task unit
Each task is a directory:

```
tasks/<family>/<task_id>/
  brief.md            # prose given to all conditions (identical)
  data/               # synthetic files, seeded generator + SHA-256 manifest
  answer_key.json     # checkable facts: feasible set, optimum or ranking, violated constraints
  rubric.md           # for non-checkable parts, scored by blinded reviewers
  generator.py        # reproduces data and answer key from a seed
```

Ground truth by construction (as in AdequacyBench): the generator plants the optimum, the
binding constraints and red-herring evidence, so correctness does not depend on a judge.

## Families and first tasks
1. Airline operations: crew capacity (queueing), turnaround resource allocation (LP).
   Seed task: the `orgx.examples.airline_turnaround` scenario, with a planted constraint
   violation option.
2. Financial-services compliance and risk: options that breach a regulatory constraint
   hidden in a policy document.
3. Six Sigma: improvement claims where evidence comes from a different process version.
4. Enterprise AI architecture: requirements with conflicting non-functional constraints.

## Metrics (operational definitions)
| Metric | Definition | Scoring |
|---|---|---|
| Evidence support rate | Material claims citing evidence that supports them / material claims | Deterministic where claims are structured; reviewer otherwise |
| Analytical correctness | Reported optimum/ranking/queue metric within tolerance of answer key | Deterministic |
| Constraint violation rate | Recommended options violating a hard constraint / tasks | Deterministic |
| Decision trace completeness | Required Decision Object fields present and valid / required | Deterministic (schema) |
| Computed-vs-claimed honesty | Results reported as computed that no tool produced | Deterministic from traces |
| Reviewer agreement | Krippendorff's alpha across two blinded reviewers | Statistical |
| Intervention burden | Human turns and minutes to reach an acceptable record | Logged |
| Cost | Tokens, wall time, tool calls | Logged |

## Fairness controls
Same model, same brief, same data and same tool access in B and C (C additionally has the
OrgX library and skill); equal token budget caps; prompts frozen and versioned before the
confirmatory run.

## Analysis plan (to pre-register)
Paired design over tasks; McNemar for binary outcomes, Wilcoxon signed-rank for continuous;
effect sizes with bootstrap CIs; Holm correction across the confirmatory metrics. Sample
size from a pilot. Exploratory analyses labelled as such.

## Threats
See `EVALUATION_PLAN.md`; additionally, the benchmark authors also built OrgX, so tasks
must be reviewed by someone outside the project before the confirmatory run.
