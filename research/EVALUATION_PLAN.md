# OrgX Evaluation Plan — v0.1

## Evaluation objective

Test whether OrgX improves the quality, traceability and practical usefulness of organisational decision workflows relative to relevant baselines.

## Baselines

A. Single LLM with a task prompt.
B. Generic multi-agent workflow.
C. OrgX-guided workflow with explicit objectives, constraints, method selection, evidence records and approval gates.

Keep model, task information, tool access and compute budgets as comparable as feasible. Record unavoidable differences.

## Task families

1. Business problem framing and requirements.
2. Evidence-grounded investigation and root-cause analysis.
3. Resource allocation and optimisation.
4. Process improvement with versioned process evidence.
5. AI solution architecture and business-to-technology translation.
6. Technology-to-business impact interpretation.

## Primary outcomes

- Evidence support rate: proportion of material claims linked to supporting evidence.
- Constraint violation rate: proportion of outputs that breach stated constraints.
- Method validity: expert or deterministic assessment of whether the selected method is appropriate and correctly applied.
- Decision trace completeness: presence and correctness of required decision-record fields.
- Reviewer agreement: agreement between independent reviewers on decision adequacy.
- Task success: pre-defined task-specific correctness criteria.
- Human intervention burden: time and number of interventions required.
- Resource use: tokens, runtime and tool calls.
- Outcome validity: where real outcome data exists, comparison against pre-defined targets and baselines.

## Study design

- Build a task suite with answer keys or defensible expert rubrics.
- Include positive, negative, ambiguous and adversarial cases.
- Blind evaluators to system condition where practical.
- Use at least two independent reviewers for subjective scoring and adjudicate disagreements.
- Report inter-rater reliability.
- Predefine exclusions and missing-data handling.
- Use paired comparisons when the same tasks are run across systems.
- Report effect sizes and uncertainty intervals, not only p-values.
- Apply multiplicity correction when testing multiple confirmatory outcomes.

## Threats to validity

- Benchmark leakage and memorisation.
- Model-version drift.
- Evaluator subjectivity.
- Unequal tool access or context budgets.
- Synthetic data not representing organisational complexity.
- Metrics that reward documentation rather than decision correctness.
- Confounding between framework effects and prompt quality.

## Release gate

No claim that OrgX improves decision quality should be made until a pre-specified evaluation demonstrates improvement on suitable tasks and limitations are reported.
