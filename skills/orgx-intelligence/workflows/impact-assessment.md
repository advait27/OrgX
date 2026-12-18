# Workflow: impact assessment

1. Before implementation: define success criteria (metric, direction, baseline, target,
   measurement method, window) linked to objectives.
2. After implementation: register outcome observations as evidence and add
   `OutcomeObservation` records.
3. Run `python scripts/impact_analysis.py decision.json` for target attainment.
4. Do not attribute change to the decision without a causal design; say "observed", not
   "caused".
