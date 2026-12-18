# ADR-0006: Solvers as optional extras; pure-Python where exact and simple

- Status: Accepted (2026-12-18)
- Context: Management science needs solvers, but the core should stay light.
- Evaluation: SciPy's `milp`/`linprog` wrap HiGHS (LP and MILP, permissive licence, no
  extra binaries); OR-Tools (broader: CP-SAT, routing, but large wheels); Pyomo (modelling
  layer, needs a separate solver); PuLP (bundles CBC).
- Decision: `orgx-intelligence[optimisation]` installs SciPy for LP/MILP via HiGHS.
  Closed-form or simple methods (weighted-sum MCDA, Erlang C, seeded triangular Monte
  Carlo) are pure Python in the core. OR-Tools CP-SAT is the candidate for constraint
  programming in 0.3.0, as a separate extra.
- Consequences: Without SciPy, `linear_program` raises an `ImportError` with install
  advice. Results record the solver and version.
