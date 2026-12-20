"""Management-science engine: method catalogue, selection and deterministic methods."""

from orgx.methods.catalogue import CATALOGUE, MethodSpec, ProblemType, get_method
from orgx.methods.mcda import MCDAResult, score_matrix, weighted_sum
from orgx.methods.queueing import MMCResult, mmc
from orgx.methods.selection import (
    DEFAULT_SELECTION_WEIGHTS,
    MethodCandidate,
    ProblemProfile,
    SelectionWeights,
    select_methods,
)
from orgx.methods.sensitivity import CriterionSensitivity, SensitivityResult, weight_sensitivity
from orgx.methods.simulation import SimulationResult, Triangular, monte_carlo

__all__ = [
    "CATALOGUE",
    "DEFAULT_SELECTION_WEIGHTS",
    "CriterionSensitivity",
    "MCDAResult",
    "MMCResult",
    "MethodCandidate",
    "MethodSpec",
    "ProblemProfile",
    "ProblemType",
    "SelectionWeights",
    "SensitivityResult",
    "SimulationResult",
    "Triangular",
    "get_method",
    "mmc",
    "monte_carlo",
    "score_matrix",
    "select_methods",
    "weight_sensitivity",
    "weighted_sum",
]
