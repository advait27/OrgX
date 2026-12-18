"""Decision intelligence engine: lifecycle and decision-record utilities."""

from orgx.decision.lifecycle import TRANSITIONS, TransitionError, transition

__all__ = ["TRANSITIONS", "TransitionError", "transition"]
