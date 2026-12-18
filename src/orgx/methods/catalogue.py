"""Catalogue of management-science and analytical methods known to OrgX.

Each entry states whether OrgX *implements* the method (deterministic code in this
package) or only *catalogues* it (OrgX can recommend and specify it, but an analysis using
it must be marked ``proposed`` until it is run elsewhere and its results registered as
evidence). Agents must not report a catalogued-only method as executed.
"""

from __future__ import annotations

from enum import Enum

from orgx.domain.base import Identifier, OrgXModel, Text


class ProblemType(str, Enum):
    """Coarse problem profiles used for method selection."""

    DISCRETE_CHOICE = "discrete_choice"
    RESOURCE_ALLOCATION = "resource_allocation"
    CAPACITY_WAITING = "capacity_waiting"
    UNCERTAIN_OUTCOME = "uncertain_outcome"
    FORECASTING = "forecasting"
    CAUSAL_EFFECT = "causal_effect"
    PROCESS_VARIATION = "process_variation"
    STRATEGIC_INTERACTION = "strategic_interaction"
    FEEDBACK_DYNAMICS = "feedback_dynamics"
    ROOT_CAUSE = "root_cause"


class MethodSpec(OrgXModel):
    """Description of an analytical method."""

    method_id: Identifier
    name: Text
    family: Text
    problem_types: tuple[ProblemType, ...]
    required_inputs: tuple[str, ...]
    outputs: tuple[str, ...]
    key_assumptions: tuple[str, ...]
    implemented: bool
    implementation: str = ""
    optional_dependency: str = ""
    foundation: str = ""


CATALOGUE: tuple[MethodSpec, ...] = (
    MethodSpec(
        method_id="mcda.weighted_sum",
        name="Weighted-sum multi-criteria decision analysis",
        family="Decision analysis",
        problem_types=(ProblemType.DISCRETE_CHOICE,),
        required_inputs=("options", "criteria with weights and direction", "score matrix"),
        outputs=("ranking", "normalised scores", "per-criterion contributions"),
        key_assumptions=(
            "Criteria are preferentially independent",
            "Trade-offs are linear and compensatory",
            "Weights reflect stakeholder trade-offs on the normalised scale",
        ),
        implemented=True,
        implementation="orgx.methods.mcda.weighted_sum",
        foundation="Multi-attribute value theory (Keeney and Raiffa, 1976)",
    ),
    MethodSpec(
        method_id="sensitivity.weights",
        name="One-at-a-time weight sensitivity analysis",
        family="Decision analysis",
        problem_types=(ProblemType.DISCRETE_CHOICE,),
        required_inputs=("weighted-sum model",),
        outputs=("weight ranges over which the top option is unchanged",),
        key_assumptions=("Other weights rescale proportionally when one weight changes",),
        implemented=True,
        implementation="orgx.methods.sensitivity.weight_sensitivity",
        foundation="Sensitivity analysis in decision analysis",
    ),
    MethodSpec(
        method_id="queueing.mmc",
        name="M/M/c queueing model (Erlang C)",
        family="Queueing theory",
        problem_types=(ProblemType.CAPACITY_WAITING,),
        required_inputs=("arrival rate", "service rate per server", "number of servers"),
        outputs=("utilisation", "probability of waiting", "mean wait", "mean time in system"),
        key_assumptions=(
            "Poisson arrivals",
            "Exponential service times",
            "Identical parallel servers, first-come first-served, infinite queue",
            "Steady state (utilisation < 1)",
        ),
        implemented=True,
        implementation="orgx.methods.queueing.mmc",
        foundation="Erlang C formula",
    ),
    MethodSpec(
        method_id="simulation.monte_carlo",
        name="Monte Carlo simulation with triangular input distributions",
        family="Simulation",
        problem_types=(ProblemType.UNCERTAIN_OUTCOME,),
        required_inputs=("outcome model", "min/mode/max for uncertain inputs", "seed"),
        outputs=("mean", "standard deviation", "percentiles"),
        key_assumptions=("Inputs independent", "Triangular distributions are adequate"),
        implemented=True,
        implementation="orgx.methods.simulation.monte_carlo",
        foundation="Monte Carlo methods",
    ),
    MethodSpec(
        method_id="optimisation.linear_programming",
        name="Linear programming (HiGHS via SciPy)",
        family="Mathematical optimisation",
        problem_types=(ProblemType.RESOURCE_ALLOCATION,),
        required_inputs=("decision variables", "linear objective", "linear constraints"),
        outputs=("optimal allocation", "objective value", "solver status"),
        key_assumptions=("Linearity", "Divisibility unless integrality is declared", "Certainty"),
        implemented=True,
        implementation="orgx.methods.optimisation.linear_program",
        optional_dependency="scipy (install orgx-intelligence[optimisation])",
        foundation="Linear programming; HiGHS solver (Huangfu and Hall, 2018)",
    ),
    MethodSpec(
        method_id="forecasting.time_series",
        name="Time-series forecasting",
        family="Forecasting",
        problem_types=(ProblemType.FORECASTING,),
        required_inputs=("historical series", "horizon"),
        outputs=("point forecasts", "prediction intervals"),
        key_assumptions=("Past patterns are informative about the horizon",),
        implemented=False,
    ),
    MethodSpec(
        method_id="causal.inference",
        name="Causal effect estimation (experimental or quasi-experimental)",
        family="Causal inference",
        problem_types=(ProblemType.CAUSAL_EFFECT,),
        required_inputs=("treatment definition", "outcome", "identification strategy", "data"),
        outputs=("effect estimate", "uncertainty interval"),
        key_assumptions=("Identification assumptions hold (e.g. no unmeasured confounding)",),
        implemented=False,
    ),
    MethodSpec(
        method_id="six_sigma.dmaic",
        name="DMAIC process improvement with statistical process control",
        family="Six Sigma",
        problem_types=(ProblemType.PROCESS_VARIATION, ProblemType.ROOT_CAUSE),
        required_inputs=("process definition and version", "measurement system", "process data"),
        outputs=("capability indices", "control charts", "verified improvement claims"),
        key_assumptions=("Measurement system is adequate", "Process version is stable"),
        implemented=False,
    ),
    MethodSpec(
        method_id="investigation.hypothesis_tree",
        name="Hypothesis-tree root-cause investigation with FDR control",
        family="Evidence-based investigation",
        problem_types=(ProblemType.ROOT_CAUSE,),
        required_inputs=("dataset", "outcome metric", "candidate drivers"),
        outputs=("tested hypotheses", "verified findings"),
        key_assumptions=("Multiple tests corrected (Benjamini-Hochberg)",),
        implemented=False,
        foundation="Implemented in the separate Veritas project; not in OrgX core",
    ),
    MethodSpec(
        method_id="game_theory.normal_form",
        name="Normal-form game analysis",
        family="Game theory",
        problem_types=(ProblemType.STRATEGIC_INTERACTION,),
        required_inputs=("players", "strategies", "payoffs"),
        outputs=("equilibria", "dominated strategies"),
        key_assumptions=("Payoffs known", "Rational players"),
        implemented=False,
    ),
    MethodSpec(
        method_id="system_dynamics.stock_flow",
        name="System dynamics stock-and-flow modelling",
        family="System dynamics",
        problem_types=(ProblemType.FEEDBACK_DYNAMICS,),
        required_inputs=("stocks", "flows", "feedback structure", "parameters"),
        outputs=("simulated trajectories", "policy comparisons"),
        key_assumptions=("Model structure captures dominant feedback loops",),
        implemented=False,
    ),
)


def get_method(method_id: str) -> MethodSpec:
    """Return the catalogue entry for ``method_id`` (``KeyError`` if unknown)."""
    for spec in CATALOGUE:
        if spec.method_id == method_id:
            return spec
    raise KeyError(method_id)
