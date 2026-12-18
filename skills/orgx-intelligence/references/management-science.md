# Management science: method selection guide

Use `orgx.methods.select_methods(ProblemProfile(...))` and report its rationale. The
rules are explicit and not yet validated; override with a reason when they are wrong.

| Problem signal | Method | OrgX status | Key assumptions to state |
|---|---|---|---|
| Choose among a few options on several criteria | Weighted-sum MCDA + sensitivity | Implemented | Preferential independence, compensatory trade-offs |
| Waiting, queues, staffing | M/M/c (Erlang C) | Implemented | Poisson arrivals, exponential service, steady state |
| Uncertain inputs, risk of loss | Monte Carlo (triangular) | Implemented | Independent inputs, distribution choice |
| Allocate limited resources | LP / MILP (HiGHS via SciPy) | Implemented (extra) | Linearity, certainty |
| Predict a series | Forecasting | Catalogued only | Stationarity or modelled structure |
| Estimate the effect of an intervention | Causal inference | Catalogued only | Identification assumptions |
| Reduce process variation | DMAIC / SPC | Catalogued only | Measurement-system adequacy, process version |
| Explain a change in a metric | Hypothesis tree + FDR (Veritas) | External tool | Multiple-testing control |
| Competitors or negotiators | Game theory | Catalogued only | Known payoffs |
| Feedback loops over time | System dynamics | Catalogued only | Model structure |

Never ask a language model to "estimate the optimum" when a solver applies.
