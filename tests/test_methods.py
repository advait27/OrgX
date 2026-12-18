from __future__ import annotations

import math

import pytest

from orgx.domain import Criterion, Direction
from orgx.methods import (
    CATALOGUE,
    ProblemProfile,
    ProblemType,
    Triangular,
    get_method,
    mmc,
    monte_carlo,
    select_methods,
    weight_sensitivity,
    weighted_sum,
)
from orgx.methods.optimisation import LinearConstraint, LinearProgram, linear_program

CRIT = (
    Criterion(criterion_id="cost", name="Cost", direction=Direction.MINIMISE, weight=3),
    Criterion(criterion_id="quality", name="Quality", direction=Direction.MAXIMISE, weight=1),
)
MATRIX = {
    "a": {"cost": 10.0, "quality": 1.0},
    "b": {"cost": 20.0, "quality": 9.0},
    "c": {"cost": 15.0, "quality": 5.0},
}


def test_weighted_sum_hand_computed() -> None:
    r = weighted_sum(CRIT, MATRIX)
    # weights 0.75/0.25; a: cost 1, quality 0 -> 0.75; b: 0 + 0.25; c: 0.5*0.75 + 0.5*0.25
    assert r.totals == {"a": 0.75, "b": 0.25, "c": 0.5}
    assert r.ranking == ("a", "c", "b")
    assert r.normalised_weights == {"cost": 0.75, "quality": 0.25}


def test_weighted_sum_weight_override_exclusion_and_ties() -> None:
    r = weighted_sum(CRIT, MATRIX, weights={"cost": 1, "quality": 3})
    assert r.ranking[0] == "b"
    r2 = weighted_sum(CRIT, MATRIX, excluded={"a": "violates safety"})
    assert "a" not in r2.ranking and r2.excluded_options == {"a": "violates safety"}
    flat = weighted_sum(CRIT, {"x": {"cost": 1, "quality": 1}, "y": {"cost": 1, "quality": 1}})
    assert flat.ranking == ("x", "y") and flat.totals == {"x": 0.0, "y": 0.0}


@pytest.mark.parametrize(
    ("kwargs", "msg"),
    [
        ({"matrix": {"a": {"cost": 1}}}, "missing scores"),
        ({"matrix": MATRIX, "excluded": {"a": "", "b": "", "c": ""}}, "No eligible"),
        ({"matrix": MATRIX, "weights": {"cost": 0, "quality": 0}}, "positive"),
        ({"matrix": MATRIX, "weights": {"cost": -1, "quality": 1}}, "non-negative"),
    ],
)
def test_weighted_sum_errors(kwargs: dict[str, object], msg: str) -> None:
    with pytest.raises(ValueError, match=msg):
        weighted_sum(CRIT, **kwargs)  # type: ignore[arg-type]


def test_weighted_sum_requires_criteria() -> None:
    with pytest.raises(ValueError, match="criterion"):
        weighted_sum((), MATRIX)


def test_weight_sensitivity() -> None:
    s = weight_sensitivity(CRIT, MATRIX, steps=100)
    assert s.base_leader == "a"
    cost = next(c for c in s.criteria if c.criterion_id == "cost")
    assert cost.base_weight == 0.75
    # a leads while cost weight > 0.5 (a and c and b tie at exactly 0.5 -> 'a' by id)
    assert cost.stable_min == pytest.approx(0.5)
    assert cost.stable_max == 1.0
    assert cost.alternative_leaders == ("b",)
    assert not s.robust
    dominant = {"x": {"cost": 1, "quality": 9}, "y": {"cost": 5, "quality": 1}}
    assert weight_sensitivity(CRIT, dominant).robust
    with pytest.raises(ValueError):
        weight_sensitivity(CRIT, MATRIX, steps=1)


def test_mmc_matches_erlang_c_reference() -> None:
    r = mmc(arrival_rate=10, service_rate=4, servers=3)  # offered load 2.5 Erlangs
    assert r.utilisation == pytest.approx(2.5 / 3)
    assert r.prob_wait == pytest.approx(0.702247, abs=1e-6)
    assert r.mean_queue_length == pytest.approx(3.511236, abs=1e-6)
    assert r.mean_time_in_system == pytest.approx(r.mean_wait + 0.25)
    single = mmc(1, 2, 1)  # M/M/1: Wq = rho / (mu - lambda) = 0.5
    assert single.mean_wait == pytest.approx(0.5)
    with pytest.raises(ValueError, match="Unstable"):
        mmc(10, 2, 5)
    with pytest.raises(ValueError):
        mmc(0, 1, 1)


def test_monte_carlo_is_seeded_and_correct() -> None:
    inputs = {"x": Triangular(low=0, mode=1, high=2)}
    a = monte_carlo(lambda d: d["x"] - 1, inputs, runs=20_000, seed=7)
    b = monte_carlo(lambda d: d["x"] - 1, inputs, runs=20_000, seed=7)
    assert a == b
    assert a.mean == pytest.approx(0.0, abs=0.02)
    assert a.prob_below_zero == pytest.approx(0.5, abs=0.02)
    assert a.p05 < a.p50 < a.p95
    with pytest.raises(ValueError):
        Triangular(low=1, mode=0, high=2)
    with pytest.raises(ValueError):
        monte_carlo(lambda d: 0.0, inputs, runs=10)


def test_linear_program_known_optimum() -> None:
    # maximise 3x + 2y s.t. x + y <= 4, x + 3y <= 6, x <= 3 -> x=3, y=1, objective 11
    lp = LinearProgram(
        variables=("x", "y"),
        objective={"x": 3, "y": 2},
        sense="maximise",
        constraints=(
            LinearConstraint(name="c1", coefficients={"x": 1, "y": 1}, sense="<=", rhs=4),
            LinearConstraint(name="c2", coefficients={"x": 1, "y": 3}, sense="<=", rhs=6),
        ),
        upper_bounds={"x": 3},
    )
    sol = linear_program(lp)
    assert sol.status == "optimal"
    assert sol.objective_value == pytest.approx(11)
    assert sol.values == pytest.approx({"x": 3, "y": 1})
    assert "HiGHS" in sol.solver


def test_linear_program_integer_infeasible_and_validation() -> None:
    ip = LinearProgram(
        variables=("x",),
        objective={"x": 1},
        sense="maximise",
        constraints=(LinearConstraint(name="c", coefficients={"x": 2}, sense="<=", rhs=5),),
        integer_variables=("x",),
    )
    assert linear_program(ip).values == {"x": 2.0}
    infeasible = LinearProgram(
        variables=("x",),
        objective={"x": 1},
        constraints=(
            LinearConstraint(name="lo", coefficients={"x": 1}, sense=">=", rhs=5),
            LinearConstraint(name="eq", coefficients={"x": 1}, sense="==", rhs=1),
        ),
    )
    assert linear_program(infeasible).status == "infeasible"
    with pytest.raises(ValueError, match="Undeclared"):
        linear_program(LinearProgram(variables=("x",), objective={"z": 1}))


def test_catalogue_integrity() -> None:
    ids = [m.method_id for m in CATALOGUE]
    assert len(ids) == len(set(ids))
    for m in CATALOGUE:
        assert bool(m.implementation) == m.implemented, m.method_id
    with pytest.raises(KeyError):
        get_method("nope")


def test_implemented_methods_are_importable() -> None:
    import importlib

    for m in CATALOGUE:
        if m.implemented:
            module, _, attr = m.implementation.rpartition(".")
            assert callable(getattr(importlib.import_module(module), attr))


def test_select_methods_is_deterministic_and_ranked() -> None:
    profile = ProblemProfile(
        problem_types=(ProblemType.CAPACITY_WAITING, ProblemType.DISCRETE_CHOICE),
        available_inputs=("arrival rate",),
    )
    first = select_methods(profile)
    assert first == select_methods(profile)
    assert first[0].method.method_id == "queueing.mmc"
    assert "service rate per server" in first[0].missing_inputs
    root = select_methods(ProblemProfile(problem_types=(ProblemType.ROOT_CAUSE,)))
    assert all(not c.method.implemented for c in root)
    assert all("catalogued only" in c.rationale for c in root)
    assert math.isfinite(first[0].score)
