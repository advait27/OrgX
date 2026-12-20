# OrgX Roadmap

No dates are committed. Effort ranges are rough estimates for one engineer working with
AI assistance, made after the 2026-12-18 audit; they will be revised as each milestone
closes.

## 0.2.0 - Decision schema and evidence provenance (in progress, most work done)
- [x] Decision Object schema 0.2.0 with invariants and JSON Schema
- [x] Evidence provenance, hashing, lineage, sufficiency checks
- [x] Method catalogue and rule-based selection
- [x] Lifecycle state machine and governance core
- [x] Milestone 1 end-to-end example
- [ ] Owner decision on naming (ADR-0007)
- [x] Persistence interface (JSON files first) and schema migration hook
- [x] Process-version guard in sufficiency checks
- [x] Technology-to-business workflow (minimal)
- [x] Capability state (principal, scope, validity) on `ExecutionRecord`
- Remaining effort: about 1-2 weeks

## 0.3.0 - Management-science engine (about 3-5 weeks)
- [ ] Constraint programming (OR-Tools CP-SAT, optional extra)
- [ ] Forecasting baseline (statsmodels, optional) and causal-inference adapter (evaluate DoWhy)
- [ ] DMAIC/SPC module using process-version-aware evidence
- [ ] Monte Carlo over option models linked to criterion scores
- [ ] Remove deprecated 0.1.0 API

## 0.5.0 - Agentic workflows and benchmark (about 6-10 weeks, depends on research pace)
- [ ] Agent protocol interfaces (planner, executor, verifier) and optional LangGraph adapter
- [ ] MCP server exposing OrgX tools
- [ ] Veritas evidence adapter
- [ ] Benchmark tasks (4 families), baselines A/B, pilot study
- [ ] Skill tested in Claude Code and one other Agent Skills environment

## 1.0.0 - Stable, validated release
- [ ] Stable API, security review, documentation complete
- [ ] Pre-registered confirmatory study run and reported, including null results
- [ ] PyPI release and skill package

## Research track (parallel)
- [x] Protocol and seed matrix
- [ ] Execute SLR (about 3-4 weeks part-time)
- [ ] Construct definitions for decision quality (RQ4)
- [ ] Pre-registration of first study (RDR-0002)
