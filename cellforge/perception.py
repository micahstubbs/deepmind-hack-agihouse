"""Perception + physical-safety grounding layer for the humanoid (layer 5).

Design doc section 8: the humanoid requires a *fifth* grounding layer beyond
the four used for fixed instruments (catalog · solver · simulation · human
gates).  That fifth layer has two responsibilities:

1. **Vision-based verification** — after each humanoid action the orchestrator
   calls :func:`verify_action` with an expected outcome and an observed outcome
   (from a vision model, force sensor, or barcode scan).  A mismatch returns a
   machine-readable :class:`~cellforge.diagnostics.Diagnostic` the agent can
   route and repair, rather than silently propagating an error downstream.

2. **Physical-safety interlocks** — before any humanoid motion the orchestrator
   calls :func:`safety_check`.  This implements Tier-3 mandatory interlocks:
   - **STOP if a human is detected in the workspace** (ISO 10218 / TS 15066
     collaborative-robot safety requirement).
   - **WARN (or BLOCK) if simulation has not been confirmed** — probabilistic
     execution must be validated in simulation before physical motion.

The orchestrator can call :func:`mandatory_simulation_check` to produce a
blocking error when simulation is required but hasn't passed; this is a
short-circuit check for humanoid instruments before any motion is scheduled.

All errors and warnings are returned as :class:`~cellforge.diagnostics.Diagnostic`
objects so the agent's repair loop can consume them via the standard diagnostic
API rather than raising exceptions.
"""

from __future__ import annotations

from cellforge.diagnostics import Diagnostic, FailureClass
from cellforge.model import Instrument, InstrumentKind


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def verify_action(
    expected: dict,
    observed: dict,
) -> Diagnostic | None:
    """Vision-based verification of a humanoid action outcome.

    Compares the *expected* action record with the *observed* one (e.g. from a
    vision model, barcode scanner, or force-feedback sensor).  Returns a
    ``PERCEPTION_MISMATCH`` error :class:`Diagnostic` if any key in *expected*
    does not match the corresponding value in *observed*.  Returns ``None``
    when the observed outcome is consistent with the expectation.

    Args:
        expected: A dict describing what *should* have happened, e.g.
            ``{"action": "pickup", "labware_id": "plate_B7"}``.
        observed: A dict describing what *was* observed, e.g.
            ``{"action": "pickup", "labware_id": "plate_C3"}``.

    Returns:
        A :class:`Diagnostic` with ``code="PERCEPTION_MISMATCH"`` if any
        expected field differs from the observed value; ``None`` if they are
        consistent.

    Example::

        # Correct pickup — no diagnostic
        verify_action(
            expected={"action": "pickup", "labware_id": "plate_B7"},
            observed={"action": "pickup", "labware_id": "plate_B7"},
        )  # → None

        # Wrong labware grabbed — raises a PERCEPTION_MISMATCH
        verify_action(
            expected={"action": "pickup", "labware_id": "plate_B7"},
            observed={"action": "pickup", "labware_id": "plate_C3"},
        )  # → Diagnostic(code="PERCEPTION_MISMATCH", …)
    """
    mismatches: dict[str, dict] = {}

    for key, exp_val in expected.items():
        obs_val = observed.get(key)
        if obs_val != exp_val:
            mismatches[key] = {"expected": exp_val, "observed": obs_val}

    if not mismatches:
        return None

    mismatch_summary = "; ".join(
        f"{k}: expected {v['expected']!r}, observed {v['observed']!r}"
        for k, v in mismatches.items()
    )

    return Diagnostic(
        code="PERCEPTION_MISMATCH",
        message=(
            f"Humanoid action verification failed — {mismatch_summary}. "
            "Vision-based grounding detected a discrepancy between the "
            "expected and observed outcome (design doc section 8)."
        ),
        severity="error",
        # Perception mismatches from a probabilistic actor are science-level
        # failures: the physics happened but the probabilistic outcome differed
        # from the prediction.  Route via SCIENCE so the repair loop can
        # decide whether to retry (transient) or escalate (SCIENCE).
        failure_class=FailureClass.SCIENCE,
        detail={
            "expected": expected,
            "observed": observed,
            "mismatches": mismatches,
        },
    )


def safety_check(
    op_id: str,
    action: str,
    *,
    human_in_workspace: bool,
    sim_passed: bool = False,
) -> list[Diagnostic]:
    """Physical-safety interlocks for a humanoid motion operation.

    Implements mandatory Tier-3 safety checks before the orchestrator may issue
    any motion command to a humanoid (design doc section 8):

    1. **Human-in-workspace** — if *human_in_workspace* is ``True`` the
       operation is BLOCKED (error-level diagnostic, failure class CONFIG).
       This maps to ISO 10218-2 / ISO/TS 15066 Protective Stop requirements:
       a collaborative robot operating near humans requires a monitored zone.

    2. **Simulation gate** — if *sim_passed* is ``False`` a warning is emitted.
       Because humanoid capabilities are probabilistic, the design doc requires
       that simulation is mandatory (not optional) before physical execution.
       The orchestrator should treat this as a soft block and refuse to proceed
       until simulation confirms the intended motion sequence.

    Args:
        op_id: The operation identifier being checked (for diagnostic context).
        action: The action verb being performed (e.g. ``"move"``, ``"open_lid"``).
        human_in_workspace: ``True`` if a person has been detected in the
            humanoid's working envelope (hard stop).
        sim_passed: ``True`` if the simulation gate has already been passed for
            this operation sequence.  Defaults to ``False`` (most conservative).

    Returns:
        A list of :class:`Diagnostic` objects.  An empty list means the
        operation may proceed.  Any ``is_error`` diagnostic means the
        orchestrator MUST NOT issue the motion command.

    Example::

        diags = safety_check("op_open_lid", "open_lid", human_in_workspace=True)
        if any(d.is_error for d in diags):
            # STOP — do not send motion command
            ...
    """
    diags: list[Diagnostic] = []

    # --- Tier-3 interlock 1: human presence stop ----------------------------- #
    if human_in_workspace:
        diags.append(
            Diagnostic(
                code="HUMAN_IN_WORKSPACE",
                message=(
                    f"SAFETY STOP: human detected in humanoid workspace during "
                    f"'{action}' (op={op_id}). Motion is BLOCKED until the "
                    "workspace is confirmed clear (ISO 10218-2 / TS 15066 "
                    "Protective Stop — Tier-3 interlock, design doc section 8)."
                ),
                severity="error",
                failure_class=FailureClass.CONFIG,
                op_id=op_id,
                detail={
                    "action": action,
                    "human_in_workspace": True,
                    "interlock_level": "tier3",
                },
            )
        )

    # --- Tier-3 interlock 2: simulation gate --------------------------------- #
    if not sim_passed:
        diags.append(
            Diagnostic(
                code="HUMANOID_SIM_NOT_PASSED",
                message=(
                    f"Simulation has not been confirmed for humanoid '{action}' "
                    f"(op={op_id}).  Humanoid capabilities are probabilistic — "
                    "simulation is MANDATORY before physical motion "
                    "(design doc section 8, 5th grounding layer)."
                ),
                severity="warning",
                failure_class=FailureClass.CONFIG,
                op_id=op_id,
                detail={
                    "action": action,
                    "sim_passed": False,
                    "interlock_level": "tier3",
                },
            )
        )

    return diags


def mandatory_simulation_check(
    instrument: Instrument,
    *,
    sim_passed: bool,
) -> Diagnostic | None:
    """Check that simulation has been run for a probabilistic (humanoid) instrument.

    The design doc requires simulation to be *mandatory* (not optional) for
    humanoid instruments because their capabilities are probabilistic.  This
    function is the short-circuit check the orchestrator calls when it is about
    to schedule work for an instrument.

    For deterministic instruments (non-HUMANOID kinds) this function always
    returns ``None`` — simulation is optional and the structural validator is
    sufficient.

    Args:
        instrument: The :class:`~cellforge.model.Instrument` about to be used.
        sim_passed: ``True`` if the orchestrator has already run and passed a
            simulation for the current operation sequence.

    Returns:
        A ``SIM_MANDATORY_NOT_RUN`` error :class:`Diagnostic` if *instrument*
        is a humanoid and *sim_passed* is ``False``; ``None`` otherwise.

    Example::

        diag = mandatory_simulation_check(h, sim_passed=False)
        if diag is not None:
            # Must run simulation before issuing commands to the humanoid.
            ...
    """
    if instrument.kind is not InstrumentKind.HUMANOID:
        return None

    if sim_passed:
        return None

    return Diagnostic(
        code="SIM_MANDATORY_NOT_RUN",
        message=(
            f"Instrument '{instrument.id}' is a HUMANOID with probabilistic "
            "capabilities: simulation is MANDATORY before execution "
            "(design doc section 8, 5th grounding layer).  "
            "Run the simulation gate and pass sim_passed=True to proceed."
        ),
        severity="error",
        failure_class=FailureClass.CONFIG,
        instrument_id=instrument.id,
        detail={
            "instrument_kind": instrument.kind.value,
            "simulation_mandatory": instrument.metadata.get("simulation_mandatory", True),
            "tier3_interlock_required": instrument.metadata.get(
                "tier3_interlock_required", True
            ),
        },
    )
