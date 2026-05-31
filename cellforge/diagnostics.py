"""Structured diagnostics — the common currency of the grounding layers.

Failures never surface as stack traces. They surface as machine-readable
Diagnostics the agent can read and repair, and that the Diagnostician can route
by failure class (design doc sections 2, 4, 5).
"""

from __future__ import annotations

from dataclasses import dataclass, field


class FailureClass:
    """How an error routes (design doc section 5)."""

    CONFIG = "config"            # -> fix the Tier-2 compiler/mapping
    DESIGN_FLAW = "design_flaw"  # -> new constraint in the cell model
    TRANSIENT = "transient"      # -> retry policy; rising rate -> catalog fix
    SCIENCE = "science"          # -> a reagent/timing problem
    AGENT_SELF = "agent_self"    # -> a guardrail on the agent's own loop


@dataclass
class Diagnostic:
    code: str                          # e.g. "VOLUME_EXCEEDS_CAPABILITY"
    message: str                       # human-readable
    severity: str = "error"            # error | warning | info
    failure_class: str = FailureClass.DESIGN_FLAW
    op_id: str | None = None
    instrument_id: str | None = None
    detail: dict = field(default_factory=dict)

    @property
    def is_error(self) -> bool:
        return self.severity == "error"

    def __str__(self) -> str:
        loc = ""
        if self.op_id:
            loc += f" op={self.op_id}"
        if self.instrument_id:
            loc += f" instrument={self.instrument_id}"
        return f"[{self.severity.upper()}/{self.code}]{loc}: {self.message}"
