"""Actors: who or what performed an act recorded in OrgX.

Distinguishing humans from agents and systems ("reviewer typing") is required to answer
oversight questions such as *was this action approved by a person?* without inferring it
from indirect signals.
"""

from __future__ import annotations

from enum import Enum

from orgx.domain.base import Identifier, OrgXModel, Text


class ActorKind(str, Enum):
    """The kind of actor. Only ``human`` actors may approve consequential decisions."""

    HUMAN = "human"
    AGENT = "agent"
    SYSTEM = "system"


class Actor(OrgXModel):
    """A person, AI agent or deterministic system that performs an act."""

    actor_id: Identifier
    kind: ActorKind
    role: Text
    display_name: str = ""

    @property
    def is_human(self) -> bool:
        """Return ``True`` when the actor is a person."""
        return self.kind is ActorKind.HUMAN
