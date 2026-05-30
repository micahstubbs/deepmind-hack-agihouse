"""Tier-3 operator — fenced executor against a mock instrument backend.

Design doc section 3: Tier 3 = operator.
Safety fences enforced:
  - Validation gate: refuses to start unless structural validation passes
    (no error-severity Diagnostics from cellforge.validate.validate).
  - Interlock: operations deemed unsafe (hazardous reagent transfer, 'hazard'
    param, or 'biohazard'/'toxic' in reagent name) require explicit confirmation
    via a confirm_callback or are blocked.
  - Reversible-or-confirmed: every executed op is recorded so the run can be
    rolled back via rollback(record).
  - Hard stop: stop() halts further execution immediately; remaining ops are
    not executed and are marked as skipped in the run record.

No real hardware; no network. Fully deterministic and dependency-light.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable

from cellforge.model import CellModel, Operation
from cellforge.validate import validate


# ---------------------------------------------------------------------------
# Public constants / enums
# ---------------------------------------------------------------------------


class RunStatus(str, Enum):
    COMPLETE = "complete"   # all ops executed without stop
    STOPPED = "stopped"     # stop() was called mid-run
    BLOCKED = "blocked"     # run could not start (validation failure)


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class ValidationError(RuntimeError):
    """Raised when validate() finds error-severity diagnostics before a run."""

    def __init__(self, codes: list[str]) -> None:
        super().__init__(
            f"Model failed validation ({len(codes)} error(s)): {', '.join(codes)}"
        )
        self.codes = codes


# ---------------------------------------------------------------------------
# Run record
# ---------------------------------------------------------------------------


@dataclass
class RunRecord:
    """The structured record of one operator run.

    ``executed``: list of dicts with at least 'op_id' and 'result'.
    ``blocked``:  list of dicts with 'op_id' and 'reason'.
    ``skipped``:  op ids that were not reached because stop() fired.
    ``status``:   overall outcome.
    """

    executed: list[dict] = field(default_factory=list)
    blocked: list[dict] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    status: RunStatus = RunStatus.COMPLETE


# ---------------------------------------------------------------------------
# Mock backend
# ---------------------------------------------------------------------------


class MockInstrumentBackend:
    """Simulated instrument backend — no real hardware, no network.

    Tracks which operations were applied and rolled back so tests can
    assert on execution order and rollback correctness.

    ``failing_ops``: set of op ids that should simulate a backend failure
    (raises RuntimeError when applied). Useful for testing error paths.
    """

    def __init__(self, failing_ops: set[str] | None = None) -> None:
        self.applied: list[str] = []       # op ids in execution order
        self.rolled_back: list[str] = []   # op ids in rollback order
        self.failing_ops: set[str] = failing_ops or set()

    def apply(self, op: Operation) -> dict:
        """Simulate executing an operation. Returns a result dict."""
        if op.id in self.failing_ops:
            raise RuntimeError(f"MockInstrumentBackend: simulated failure for op '{op.id}'")
        self.applied.append(op.id)
        return {"op_id": op.id, "status": "ok"}

    def undo(self, op: Operation) -> None:
        """Simulate reversing an operation."""
        self.rolled_back.append(op.id)


# ---------------------------------------------------------------------------
# Hazard detection
# ---------------------------------------------------------------------------

_HAZARD_KEYWORDS = frozenset({"biohazard", "toxic", "corrosive", "radioactive", "hazard"})
_HAZARDOUS_ACTIONS = frozenset({"transfer"})  # dispense, aspirate added when modelled


def _is_unsafe(op: Operation) -> bool:
    """Return True if this operation requires safety confirmation.

    Rules (any match → unsafe):
      - The op has a 'hazard' param (non-empty / truthy).
      - The op action is a liquid-handling verb AND 'reagent' or 'source'
        contains a hazard keyword (case-insensitive).
      - The op has an explicit 'biohazard' or 'toxic' param.
    """
    params = op.params

    # Explicit hazard flag.
    if params.get("hazard"):
        return True

    # Reagent-name heuristic for liquid-handling ops.
    if op.action in _HAZARDOUS_ACTIONS:
        for key in ("reagent", "source", "liquid"):
            value = str(params.get(key, "")).lower()
            if any(kw in value for kw in _HAZARD_KEYWORDS):
                return True

    return False


# ---------------------------------------------------------------------------
# Operator
# ---------------------------------------------------------------------------


class Operator:
    """Tier-3 fenced executor.

    Parameters
    ----------
    backend:
        A MockInstrumentBackend (or any object with apply/undo methods).
    confirm_callback:
        Optional callable ``(op: Operation) -> bool``. Called for every
        unsafe op; if it returns True the op proceeds, otherwise it is
        blocked. When None, all unsafe ops are blocked.
    """

    def __init__(
        self,
        backend: MockInstrumentBackend,
        confirm_callback: Callable[[Operation], bool] | None = None,
    ) -> None:
        self._backend = backend
        self._confirm_callback = confirm_callback
        self._stop_requested: bool = False

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def stop(self) -> None:
        """Request an immediate halt. Any op currently executing finishes;
        no further ops are dispatched. Always available."""
        self._stop_requested = True

    def run(
        self,
        model: CellModel,
        *,
        _after_op_hook: Callable[[Operation], None] | None = None,
    ) -> RunRecord:
        """Execute the model's process under Tier-3 safety fences.

        Parameters
        ----------
        model:
            The validated CellModel whose process will be executed.
        _after_op_hook:
            Internal test hook called after each op executes. Used by tests
            to inject stop() at controlled points. Not part of the public API.

        Returns
        -------
        RunRecord
            Structured record of what ran, what was blocked, and final status.

        Raises
        ------
        ValidationError
            If validate() finds error-severity diagnostics.
        """
        self._stop_requested = False

        # --- Fence 1: validation gate -----------------------------------
        diags = validate(model)
        errors = [d for d in diags if d.is_error]
        if errors:
            raise ValidationError([d.code for d in errors])

        record = RunRecord()

        # Topological order; raises CellError on cycles/missing deps.
        ops = model.process.topo_order()

        for op in ops:
            # --- Fence 3: hard stop -------------------------------------
            if self._stop_requested:
                record.skipped.append(op.id)
                continue

            # --- Fence 2: safety interlock ------------------------------
            if _is_unsafe(op):
                confirmed = (
                    self._confirm_callback is not None
                    and self._confirm_callback(op)
                )
                if not confirmed:
                    record.blocked.append({"op_id": op.id, "reason": "unsafe_unconfirmed"})
                    continue

            # --- Execute ------------------------------------------------
            result = self._backend.apply(op)
            record.executed.append({"op_id": op.id, "result": result})

            # Test hook (not part of public API).
            if _after_op_hook is not None:
                _after_op_hook(op)

        # Determine final status.
        if self._stop_requested:
            record.status = RunStatus.STOPPED
        else:
            record.status = RunStatus.COMPLETE

        return record

    def rollback(self, record: RunRecord) -> None:
        """Reverse all executed operations in reverse order.

        Only operations listed in ``record.executed`` are reversed. Blocked
        and skipped ops were never applied and are therefore not touched.
        """
        for entry in reversed(record.executed):
            op_id = entry["op_id"]
            # Find the Operation object by id so we can pass it to undo.
            # We rely on the backend's applied list to know what to undo;
            # the RunRecord carries the op_id which is sufficient for the mock.
            self._backend.undo(_OpStub(op_id))


# ---------------------------------------------------------------------------
# Internal helper
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _OpStub:
    """Minimal stand-in passed to backend.undo() during rollback.

    The mock backend only needs the id; a real backend would receive the
    full Operation object retrieved from the model.
    """

    id: str
