"""OrgX - Organisational Intelligence Engineering.

Subpackages:

* :mod:`orgx.domain` - typed, immutable domain models and the canonical Decision Object.
* :mod:`orgx.evidence` - evidence registry, provenance and sufficiency checks.
* :mod:`orgx.methods` - management-science method catalogue, selection and solvers.
* :mod:`orgx.decision` - decision lifecycle state machine.
* :mod:`orgx.governance` - risk tiers, approval policy, authorisation and audit log.
* :mod:`orgx.workflows` - end-to-end workflows and decision-record rendering.
* :mod:`orgx.schema` - JSON Schema export.

The top-level names below are the 0.1.0 prototype API, kept for compatibility and
deprecated; they will be removed in 0.3.0 (see ADR-0003).
"""

from orgx.core import (
    Assumption,
    DecisionEngine,
    DecisionRecord,
    EvidenceItem,
    EvidenceRegistry,
    Organisation,
)

__all__ = [
    "Assumption",
    "DecisionEngine",
    "DecisionRecord",
    "EvidenceItem",
    "EvidenceRegistry",
    "Organisation",
    "__version__",
]

__version__ = "0.2.0.dev0"
