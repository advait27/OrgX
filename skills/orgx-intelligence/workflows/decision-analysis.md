# Workflow: decision analysis

1. Build a `ProblemProfile` (problem types, available inputs) and call `choose_method`.
2. Compute what can be computed: queueing, LP, Monte Carlo; attach results so scores can
   cite `analysis_id` (`attach_queueing`, or build an `AnalysisResult`).
3. Give every option a score per criterion with an honest basis.
4. Run MCDA and sensitivity: `run_mcda(decision, actor)` or
   `python scripts/decision_score.py scores.json`.
5. Record catalogued-only methods with `propose_analysis` (no results).
6. Draft a recommendation with `recommend`; state which scores are assumed and what
   would change the ranking.
