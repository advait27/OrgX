# OrgX Research Charter

## Working research programme

**Umbrella topic:** Organisational Intelligence Engineering: integrating organisational objectives, management science, evidence provenance, agentic AI and technology execution.

**Research status:** Proposed programme. Novelty and empirical validity remain to be established through systematic review and experiments.

## Core research problem

Organisations increasingly deploy AI systems that can analyse information and execute workflows, but the relationship between organisational objectives, analytical validity, evidence, agent actions, human authority and realised outcomes is often fragmented. OrgX investigates whether a unified, inspectable engineering framework can improve that relationship.

## Provisional research questions

- RQ1: How can organisational objectives and constraints be represented so they can be translated into analytical and technical workflows?
- RQ2: What evidence and process-context information are necessary to make agent-assisted organisational decisions independently reviewable?
- RQ3: Under what conditions can agents select appropriate management-science methods rather than defaulting to language-model reasoning?
- RQ4: How should decision quality be measured beyond answer accuracy and task completion?
- RQ5: Which human-oversight controls are appropriate for decisions with different levels of consequence and reversibility?
- RQ6: Can outcome feedback improve subsequent recommendations without causing uncontrolled policy drift?

## Provisional contributions to investigate

1. A formal organisational decision representation linking objectives, constraints, evidence, assumptions, methods, options, approvals and outcomes.
2. A method-selection protocol that maps problem characteristics to statistical, optimisation, simulation, process or qualitative methods.
3. An evidence and process provenance model for agent-assisted decisions.
4. A decision-quality evaluation framework with explicit construct definitions and validation.
5. Reproducible benchmarks comparing baseline LLM, generic agent and OrgX-guided approaches.

## Hypotheses (to refine after literature review)

- H1: Explicitly representing constraints and assumptions reduces constraint violations in agent-assisted decision tasks.
- H2: Structured evidence provenance improves independent reviewer agreement and auditability.
- H3: Method selection that routes suitable tasks to deterministic analytical tools improves analytical validity on tasks with objectively checkable results.
- H4: Outcome-linked evaluation identifies failure modes not captured by answer-quality metrics alone.

## Research discipline

- Pre-register confirmatory hypotheses and analysis plans where appropriate.
- Separate exploratory from confirmatory analysis.
- Publish datasets, schemas, code and limitations when legally and ethically possible.
- Use synthetic or public data for initial benchmarks.
- Apply appropriate statistical tests, effect sizes and multiplicity correction.
- Avoid claiming causal impact from observational comparisons.
- Report negative and null results.
- Document benchmark contamination and model/version changes.

## Existing research assets to integrate

- EADIP: governed multi-agent decision workflows, verification, metric lineage and human approval.
- Veritas: hypothesis-driven data investigation, executed-query receipts and false-discovery control.
- HalluciMap: hallucination-risk triage and evaluation.
- Agent oversight research: evidence adequacy and minimal oversight-ready telemetry.
- Six Sigma evidence recovery: process-version-aware evidence and prerequisite checking.
- FDE systems engineering research: lifecycle alignment for enterprise AI deployment.

Integration must preserve original authorship, licences, provenance and each project's scope. Reuse should occur only after reviewing source repositories and licences.
