"""M/M/c queueing (Erlang C)."""

from __future__ import annotations

import math

from orgx.domain.base import OrgXModel


class MMCResult(OrgXModel):
    """Steady-state metrics of an M/M/c queue. Times are in the units of the rates."""

    arrival_rate: float
    service_rate: float
    servers: int
    utilisation: float
    prob_wait: float
    mean_queue_length: float
    mean_wait: float
    mean_time_in_system: float


def mmc(arrival_rate: float, service_rate: float, servers: int) -> MMCResult:
    """Compute M/M/c steady-state metrics using the Erlang C formula.

    Raises:
        ValueError: for non-positive inputs or an unstable system (utilisation >= 1).
    """
    if arrival_rate <= 0 or service_rate <= 0 or servers < 1:
        raise ValueError("Rates must be positive and servers >= 1.")
    a = arrival_rate / service_rate  # offered load in Erlangs
    rho = a / servers
    if rho >= 1:
        raise ValueError(f"Unstable queue: utilisation {rho:.3f} >= 1; add servers.")
    # Erlang B by stable recursion, then convert to Erlang C.
    erlang_b = 1.0
    for k in range(1, servers + 1):
        erlang_b = a * erlang_b / (k + a * erlang_b)
    prob_wait = erlang_b / (1 - rho + rho * erlang_b)
    lq = prob_wait * rho / (1 - rho)
    wq = lq / arrival_rate
    w = wq + 1 / service_rate
    for value in (prob_wait, lq, wq, w):
        if not math.isfinite(value):
            raise ValueError("Numerical failure in Erlang C computation.")
    return MMCResult(
        arrival_rate=arrival_rate,
        service_rate=service_rate,
        servers=servers,
        utilisation=rho,
        prob_wait=prob_wait,
        mean_queue_length=lq,
        mean_wait=wq,
        mean_time_in_system=w,
    )
