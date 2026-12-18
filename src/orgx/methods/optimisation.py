"""Linear programming adapter (optional SciPy/HiGHS dependency).

Install with ``pip install "orgx-intelligence[optimisation]"``. The adapter is a thin,
typed wrapper: OrgX never substitutes language-model reasoning for a solver.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal, cast

from pydantic import Field

from orgx.domain.base import OrgXModel


class LinearConstraint(OrgXModel):
    """``sum(coefficients[v] * x[v]) <sense> rhs``."""

    name: str
    coefficients: dict[str, float]
    sense: Literal["<=", ">=", "=="]
    rhs: float


class LinearProgram(OrgXModel):
    """A linear (or mixed-integer) program over named variables."""

    variables: tuple[str, ...] = Field(min_length=1)
    objective: dict[str, float]
    sense: Literal["minimise", "maximise"] = "minimise"
    constraints: tuple[LinearConstraint, ...] = ()
    lower_bounds: dict[str, float] = Field(default_factory=dict)
    upper_bounds: dict[str, float] = Field(default_factory=dict)
    integer_variables: tuple[str, ...] = ()


class LPSolution(OrgXModel):
    """Solver output."""

    status: Literal["optimal", "infeasible", "unbounded", "error"]
    message: str
    objective_value: float | None
    values: dict[str, float]
    solver: str


def linear_program(problem: LinearProgram) -> LPSolution:
    """Solve ``problem`` with SciPy's ``milp`` (HiGHS).

    Raises:
        ImportError: if SciPy is not installed.
        ValueError: if the problem references undeclared variables.
    """
    try:
        import numpy as np
        import scipy
        from scipy.optimize import Bounds, milp
        from scipy.optimize import LinearConstraint as SciPyConstraint
    except ImportError as exc:  # pragma: no cover - exercised only without scipy
        raise ImportError(
            "Linear programming needs SciPy: pip install 'orgx-intelligence[optimisation]'"
        ) from exc

    index = {v: i for i, v in enumerate(problem.variables)}
    referenced: set[str] = set(problem.objective)
    for con in problem.constraints:
        referenced |= set(con.coefficients)
    referenced |= set(problem.lower_bounds) | set(problem.upper_bounds)
    referenced |= set(problem.integer_variables)
    unknown = referenced - set(index)
    if unknown:
        raise ValueError(f"Undeclared variables: {sorted(unknown)}")

    n = len(index)
    sign = -1.0 if problem.sense == "maximise" else 1.0
    c = np.zeros(n)
    for v, coef in problem.objective.items():
        c[index[v]] = sign * coef
    constraints: Sequence[SciPyConstraint] = []
    if problem.constraints:
        a = np.zeros((len(problem.constraints), n))
        lb = np.full(len(problem.constraints), -np.inf)
        ub = np.full(len(problem.constraints), np.inf)
        for r, con in enumerate(problem.constraints):
            for v, coef in con.coefficients.items():
                a[r, index[v]] = coef
            if con.sense in ("<=", "=="):
                ub[r] = con.rhs
            if con.sense in (">=", "=="):
                lb[r] = con.rhs
        constraints = [SciPyConstraint(a, lb, ub)]
    lower = np.array([problem.lower_bounds.get(v, 0.0) for v in problem.variables])
    upper = np.array([problem.upper_bounds.get(v, np.inf) for v in problem.variables])
    integrality = np.array([1 if v in problem.integer_variables else 0 for v in problem.variables])
    res = milp(c, constraints=constraints, bounds=Bounds(lower, upper), integrality=integrality)
    status_map = {0: "optimal", 2: "infeasible", 3: "unbounded"}
    status = status_map.get(int(res.status), "error")
    values: dict[str, float] = {}
    objective_value: float | None = None
    if status == "optimal" and res.x is not None:
        values = {v: float(res.x[i]) for v, i in index.items()}
        objective_value = float(sign * res.fun)
    return LPSolution(
        status=cast(Literal["optimal", "infeasible", "unbounded", "error"], status),
        message=str(res.message),
        objective_value=objective_value,
        values=values,
        solver=f"scipy.optimize.milp (HiGHS), scipy {scipy.__version__}",
    )
