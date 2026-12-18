# Related-work matrix (seed, unscreened)

These are well-known works and artefacts that the SLR must cover. They are a **seed set**
for piloting search recall, not the result of a review. Bibliographic details must be
checked against each source before citation. Coverage marks are an initial reading to be
confirmed during extraction (● central, ◐ partial, blank none known).

Columns: **Ctx** organisational context/objectives, **MS** management-science methods,
**Ev** evidence provenance, **Ag** agentic execution, **Gov** human oversight/governance,
**Out** outcome measurement.

| Work | Type | Ctx | MS | Ev | Ag | Gov | Out | Relevance to OrgX |
|---|---|---|---|---|---|---|---|---|
| Simon (1960), *The New Science of Management Decision* | Book | ● | ◐ | | | | | Decision-making phases; programmed vs non-programmed decisions |
| Howard (1968), "The foundations of decision analysis", IEEE Trans. SSC | Article | ◐ | ● | | | | | Decision analysis as an engineering discipline |
| Keeney and Raiffa (1976), *Decisions with Multiple Objectives* | Book | ◐ | ● | | | | | Theory behind weighted-sum MCDA (MAVT) |
| Saaty (1980), *The Analytic Hierarchy Process* | Book | | ● | | | | | Alternative weight elicitation |
| Spetzler, Winter and Meyer (2016), *Decision Quality* | Book | ● | ◐ | | | ◐ | ◐ | Decision quality as distinct from outcome (RQ4) |
| Pratt (2019), *Link: How Decision Intelligence Connects Data, Actions, and Outcomes* | Book | ● | ◐ | | | | ◐ | Decision intelligence framing; closest conceptual neighbour, must be compared |
| OMG Decision Model and Notation (DMN) | Standard | ◐ | ◐ | | | | | Decision requirements and logic modelling |
| W3C PROV-DM (2013) | Standard | | | ● | | | | Provenance vocabulary; candidate mapping for `EvidenceRecord` |
| Sterman (2000), *Business Dynamics* | Book | ◐ | ● | | | | ◐ | System dynamics; feedback and policy drift (RQ6) |
| Benjamini and Hochberg (1995), JRSS-B | Article | | ● | ◐ | | | | FDR control, used by Veritas |
| Sculley et al. (2015), "Hidden technical debt in ML systems", NeurIPS | Paper | | | ◐ | | ◐ | | System-level failure modes beyond the model |
| Amershi et al. (2019), "Software engineering for machine learning", ICSE-SEIP | Paper | ◐ | | ◐ | | | | SE lifecycle for ML (RQ1) |
| Mitchell et al. (2019), "Model cards", FAT* | Paper | | | ◐ | | ● | | Documentation for accountability |
| Gebru et al. (2021), "Datasheets for datasets", CACM | Article | | | ● | | ◐ | | Data provenance documentation |
| Parasuraman, Sheridan and Wickens (2000), IEEE SMC-A | Article | | | | ◐ | ● | | Levels of automation; oversight design (RQ5) |
| NIST AI RMF 1.0 (2023) | Framework | ◐ | | ◐ | | ● | ◐ | Risk governance vocabulary |
| ISO/IEC 42001:2023 | Standard | ◐ | | ◐ | | ● | ◐ | AI management systems |
| Regulation (EU) 2024/1689 (AI Act) | Law | | | ◐ | ◐ | ● | | Record-keeping and human-oversight obligations |
| Yao et al. (2023), "ReAct", ICLR | Paper | | | | ● | | | Reason-act agent pattern (baseline B) |
| Wu et al. (2023), "AutoGen", arXiv | Paper/software | | | | ● | ◐ | | Multi-agent conversation framework (baseline B) |
| Hong et al. (2024), "MetaGPT", ICLR | Paper/software | ◐ | | | ● | | | Role-based multi-agent SOPs; overlaps with specialist perspectives |
| LangGraph | Software | | | | ● | ◐ | | Optional orchestration adapter |
| Model Context Protocol | Specification | | | | ● | ◐ | | Tool interface standard |
| Ramamonjison et al., NL4Opt competition (NeurIPS 2022) | Benchmark | | ● | | ◐ | | | NL to optimisation formulation (RQ3 overlap) |
| AhmadiTeshnizi et al. (2024), "OptiMUS", ICML | Paper | | ● | | ● | | | LLM agent formulating MILPs for solvers (RQ3 overlap) |
| Xiao et al. (2024), "Chain-of-Experts", ICLR | Paper | | ● | | ● | | | Multi-agent OR modelling (RQ3 overlap) |
| Sharma and Kiciman (2020), "DoWhy", arXiv | Paper/software | | ● | ◐ | | | | Causal inference library candidate |
| Huangfu and Hall (2018), HiGHS, Math. Prog. Comp. | Paper/software | | ● | | | | | LP/MILP solver used via SciPy |
| Shavit et al. (2023), "Practices for governing agentic AI systems" | White paper | | | ◐ | ◐ | ● | | Agent governance practices |
| Chan et al. (2024), "Visibility into AI agents", FAccT | Paper | | | ● | ◐ | ● | | Agent identifiers and activity logging |
| Dharmadhikari, oversight-ready telemetry (Zenodo 10.5281/zenodo.25154966) | Preprint (founder) | | | ● | ◐ | ● | | Minimal record attributes (RQ2) |
| Dharmadhikari, process-version evidence recovery (Zenodo 10.5281/zenodo.23834103) | Preprint (founder) | | ◐ | ● | | ◐ | ◐ | Version-bound evidence (RQ2, Six Sigma) |
| Dharmadhikari, FDE systems engineering (Zenodo 10.5281/zenodo.22813634) | Preprint (founder) | ● | | ◐ | | | | Lifecycle and verification gap (RQ1) |

## Early observations (hypotheses for the review to test, not findings)

- Decision-analysis works cover Ctx and MS deeply but predate agentic execution.
- LLM-for-OR works (NL4Opt, OptiMUS, Chain-of-Experts) overlap RQ3 directly; OrgX must
  position method *selection across families* and governance, not formulation alone, or
  else acknowledge them as the state of the art.
- Agent governance works cover Gov and Ev but rarely MS or outcome measurement.
- The candidate gap is the *combination* in one schema with enforced invariants. Whether
  that is a research contribution or an engineering integration is itself a question the
  review must answer.
