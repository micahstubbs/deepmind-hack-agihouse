"""Tests for the Tier-3 operator safety fences (design doc section 3).

Fences under test:
  1. Operator refuses to start when validation fails (error-severity diagnostics).
  2. Unsafe operations (hazardous reagent transfers) are blocked without
     explicit confirmation and allowed when the confirmation callback approves.
  3. stop() halts mid-run; remaining operations do not execute.
  4. A clean run executes all ops and records them in the run record.
  5. rollback() reverses applied operations in reverse order.
"""

from __future__ import annotations

import pytest

from cellforge.catalog import opentrons_ot2, transport_arm
from cellforge.model import (
    CellModel,
    Capability,
    Instrument,
    InstrumentKind,
    Labware,
    Operation,
    Process,
    Topology,
)
from cellforge.operator import (
    MockInstrumentBackend,
    Operator,
    RunRecord,
    RunStatus,
    ValidationError,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _minimal_valid_model() -> CellModel:
    """Three-op model that passes structural validation with no unsafe ops."""
    model = CellModel()

    ot2 = opentrons_ot2()
    model.topology.add(ot2)

    plate = Labware("p1", "plate")
    tips = Labware("t1", "tiprack")
    model.process.labware.extend([plate, tips])

    op1 = Operation("op_mix_1", "mix", params={"volume_ul": 50}, inputs=["p1"], outputs=["p1"])
    op2 = Operation(
        "op_mix_2",
        "mix",
        params={"volume_ul": 50},
        inputs=["p1"],
        outputs=["p1"],
        depends_on=["op_mix_1"],
    )
    op3 = Operation(
        "op_mix_3",
        "mix",
        params={"volume_ul": 50},
        inputs=["p1"],
        outputs=["p1"],
        depends_on=["op_mix_2"],
    )
    model.process.operations.extend([op1, op2, op3])
    model.assignments["op_mix_1"] = ot2.id
    model.assignments["op_mix_2"] = ot2.id
    model.assignments["op_mix_3"] = ot2.id
    model.deck_layout[ot2.id] = {1: "p1", 2: "t1"}
    return model


def _model_with_unsafe_op() -> CellModel:
    """Model containing one hazardous reagent-transfer operation."""
    model = _minimal_valid_model()

    ot2_id = list(model.topology.instruments.keys())[0]
    reagent = Labware("reagent_1", "reservoir")
    model.process.labware.append(reagent)
    model.deck_layout[ot2_id][3] = "reagent_1"

    # A transfer with a hazard flag is considered unsafe.
    unsafe_op = Operation(
        "op_hazard",
        "transfer",
        params={"volume_ul": 100, "hazard": "biohazard", "reagent": "EtBr"},
        inputs=["reagent_1"],
        outputs=["p1"],
        depends_on=["op_mix_1"],
    )
    model.process.operations.append(unsafe_op)
    model.assignments["op_hazard"] = ot2_id
    return model


def _invalid_model() -> CellModel:
    """Model with an unassigned operation — structural validation will fail."""
    model = CellModel()
    model.process.operations.append(Operation("orphan", "transfer"))
    return model


# ---------------------------------------------------------------------------
# Test 1 — Operator refuses to run when validation fails
# ---------------------------------------------------------------------------


def test_operator_refuses_invalid_model():
    """Operator raises ValidationError when the model has error-severity diagnostics."""
    backend = MockInstrumentBackend()
    operator = Operator(backend)
    model = _invalid_model()

    with pytest.raises(ValidationError) as exc_info:
        operator.run(model)

    assert "UNASSIGNED_OPERATION" in str(exc_info.value)
    # Nothing executed.
    assert backend.applied == []


# ---------------------------------------------------------------------------
# Test 2 — Unsafe ops blocked without confirmation; allowed with it
# ---------------------------------------------------------------------------


def test_unsafe_op_blocked_without_confirmation():
    """An operation flagged as hazardous is blocked when no confirmation is given."""
    backend = MockInstrumentBackend()
    operator = Operator(backend)
    model = _model_with_unsafe_op()

    record = operator.run(model)  # no confirm_callback -> unsafe ops blocked

    blocked_ids = [e["op_id"] for e in record.blocked]
    assert "op_hazard" in blocked_ids
    # Safe ops still executed.
    executed_ids = [e["op_id"] for e in record.executed]
    assert "op_mix_1" in executed_ids


def test_unsafe_op_allowed_with_confirmation():
    """An operation flagged as hazardous executes when the confirm callback approves it."""
    backend = MockInstrumentBackend()

    # Callback that always approves.
    def always_confirm(op: Operation) -> bool:
        return True

    operator = Operator(backend, confirm_callback=always_confirm)
    model = _model_with_unsafe_op()

    record = operator.run(model)

    executed_ids = [e["op_id"] for e in record.executed]
    assert "op_hazard" in executed_ids
    assert record.blocked == []


def test_unsafe_op_blocked_when_confirmation_denies():
    """An unsafe op is blocked when the confirm callback returns False."""
    backend = MockInstrumentBackend()

    def deny_all(op: Operation) -> bool:
        return False

    operator = Operator(backend, confirm_callback=deny_all)
    model = _model_with_unsafe_op()

    record = operator.run(model)

    blocked_ids = [e["op_id"] for e in record.blocked]
    assert "op_hazard" in blocked_ids


# ---------------------------------------------------------------------------
# Test 3 — stop() halts mid-run; remaining ops do not execute
# ---------------------------------------------------------------------------


def test_stop_halts_mid_run():
    """Calling stop() after the first op causes remaining ops to be skipped."""
    model = _minimal_valid_model()  # three ops: op_mix_1 -> op_mix_2 -> op_mix_3

    executed_log: list[str] = []

    class HookBackend(MockInstrumentBackend):
        def apply(self, op: Operation) -> dict:
            result = super().apply(op)
            executed_log.append(op.id)
            return result

    backend = HookBackend()
    operator = Operator(backend)

    # Inject stop after the second op by hooking the pre-execute callback.
    call_count = 0
    original_run = operator.run

    def patched_run(m: CellModel, **kw):  # type: ignore[override]
        return original_run(m, _after_op_hook=_stop_after_second(operator), **kw)

    record = patched_run(model)

    assert record.status == RunStatus.STOPPED
    # At most two ops ran.
    assert len(record.executed) <= 2
    # Third op never ran.
    assert "op_mix_3" not in [e["op_id"] for e in record.executed]


def _stop_after_second(operator: "Operator"):
    """Returns a hook that calls operator.stop() after the second invocation."""
    count = [0]

    def hook(op: Operation) -> None:
        count[0] += 1
        if count[0] >= 2:
            operator.stop()

    return hook


# ---------------------------------------------------------------------------
# Test 4 — Clean run executes all ops and records them
# ---------------------------------------------------------------------------


def test_clean_run_records_all_ops():
    """A valid model with no unsafe ops executes fully and records every op."""
    backend = MockInstrumentBackend()
    operator = Operator(backend)
    model = _minimal_valid_model()

    record = operator.run(model)

    assert record.status == RunStatus.COMPLETE
    assert record.blocked == []
    executed_ids = {e["op_id"] for e in record.executed}
    assert executed_ids == {"op_mix_1", "op_mix_2", "op_mix_3"}
    # Backend also tracked every applied op.
    assert set(backend.applied) == {"op_mix_1", "op_mix_2", "op_mix_3"}


# ---------------------------------------------------------------------------
# Test 5 — rollback() reverses applied ops
# ---------------------------------------------------------------------------


def test_rollback_reverses_applied_ops():
    """After a run, rollback() calls the backend's undo in reverse order."""
    backend = MockInstrumentBackend()
    operator = Operator(backend)
    model = _minimal_valid_model()

    record = operator.run(model)
    assert record.status == RunStatus.COMPLETE
    assert len(record.executed) == 3

    operator.rollback(record)

    # Rolled-back ops are logged in reverse execution order.
    executed_order = [e["op_id"] for e in record.executed]
    assert backend.rolled_back == list(reversed(executed_order))


def test_rollback_after_stop_only_reverses_executed_ops():
    """rollback() only reverses ops that actually ran, not skipped ones."""
    backend = MockInstrumentBackend()
    operator = Operator(backend)
    model = _minimal_valid_model()

    # Stop after first op.
    record = operator.run(model, _after_op_hook=_stop_after_nth(operator, 1))
    assert record.status == RunStatus.STOPPED

    executed_count = len(record.executed)
    operator.rollback(record)

    assert len(backend.rolled_back) == executed_count


def _stop_after_nth(operator: "Operator", n: int):
    count = [0]

    def hook(op: Operation) -> None:
        count[0] += 1
        if count[0] >= n:
            operator.stop()

    return hook
