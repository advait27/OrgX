# Systematic multivocal literature review: protocol (draft v0.1)

Not yet executed. Follows PRISMA 2020 for reporting, Kitchenham and Charters (2007) for
SLR conduct in software engineering, and Garousi, Felderer and Mäntylä (2019) for grey
literature, because much agentic-AI practice is documented outside peer review.

## Review questions
- **SQ1** Which frameworks connect organisational objectives to analytical or AI-based
  decision workflows, and which elements of the OrgX Decision Object do they represent?
- **SQ2** Which systems route decision problems to management-science methods
  automatically (including LLM-for-optimisation work), and how were they evaluated?
- **SQ3** What evidence-provenance and oversight records have been proposed for
  agent-assisted decisions?
- **SQ4** How has decision quality been operationalised beyond accuracy?
- **SQ5** How are outcome feedback and policy drift controlled in deployed decision systems?

## Sources
- Academic: Scopus, Web of Science, IEEE Xplore, ACM DL, INFORMS PubsOnline, arXiv (cs.AI,
  cs.SE, cs.MA, math.OC), SSRN.
- Grey (tiered per Garousi et al.): standards bodies (OMG, W3C, ISO, NIST), framework
  documentation (LangGraph, AutoGen, CrewAI, MCP), vendor engineering blogs, open-source
  repositories (GitHub search, PyPI).

## Search strings (initial; to be piloted and refined)
- S1 `("decision intelligence" OR "decision analysis" OR "prescriptive analytics") AND
  ("large language model" OR "LLM" OR "agent*")`
- S2 `("operations research" OR "optimization model*" OR "management science") AND ("LLM"
  OR "language model") AND ("formulat*" OR "method selection" OR "solver")`
- S3 `("provenance" OR "audit trail" OR "traceab*") AND ("agent*" OR "LLM") AND ("decision"
  OR "oversight")`
- S4 `"decision quality" AND (measur* OR metric* OR evaluat*)`
- S5 `("human oversight" OR "human-in-the-loop" OR "approval") AND ("multi-agent" OR
  "agentic")`
- Time window: 2015 to search date for S1-S3 and S5; no limit for S4 (decision-quality
  foundations are older).

## Inclusion / exclusion
- Include: proposes, implements or evaluates a framework, method, schema or metric
  relevant to an SQ; English; full text available.
- Exclude: pure model-capability papers with no decision or organisational component;
  marketing material with no technical content; duplicates (keep the most complete).

## Process
1. Pilot strings on 50 records; measure recall against a known-relevant seed set (the
   related-work matrix).
2. Title/abstract screening by two screeners on a 20% sample; report Cohen's kappa; one
   screener for the remainder if kappa >= 0.7, otherwise double-screen all.
3. Full-text screening with recorded exclusion reasons.
4. Backward and forward snowballing (one round) from included studies.
5. Extraction form: dimensions covered (context, objectives, constraints, evidence
   provenance, method selection, computation vs proposal, governance/approval, execution,
   outcome measurement, feedback), evaluation type, data, availability of code.
6. Quality appraisal: academic sources with an SE-adapted checklist; grey sources with the
   Garousi et al. authority/methodology/objectivity checklist.
7. Synthesis: coverage matrix over the Decision Object elements; narrative synthesis per SQ.

## Outputs
- PRISMA flow diagram; screened matrix (CSV) under `research/literature/`; gap analysis.

## Note on tool assistance
LLM assistance may be used to draft search strings or summaries; every included source is
read by a human, and no citation enters the matrix without being checked against the
source itself.
