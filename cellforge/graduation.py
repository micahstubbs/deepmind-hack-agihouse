"""Tier-graduation mechanism (design doc section 3: the trust gradient).

An agent earns a higher autonomy tier for a given (cell_id, capability) key only
after a track record of agreement between what the simulator/validator PREDICTED
and what the Diagnostician observed in REALITY.

Disagreement (predicted OK but reality failed, or vice versa) demotes by one tier
and resets the consecutive-agreement streak. Trust is per-key — per cell and per
capability — never global.

Tiers (ordered, lowest → highest autonomy):
  ADVISORY  < CONFIG < OPERATOR

Promotion policy (see PROMOTION_STREAK):
  After PROMOTION_STREAK consecutive agreements at the current tier, the key
  advances to the next tier and the streak resets.  The streak only counts
  *consecutive* agreements; a single disagreement breaks it, demotes by one tier
  (floor: ADVISORY), and forces the agent to re-earn its way back up.

Agreement definition:
  prediction said OK  AND reality confirmed OK   → agree
  prediction said FAIL AND reality confirmed FAIL → agree
  prediction said OK  AND reality failed          → disagree  (most dangerous)
  prediction said FAIL AND reality was fine       → disagree  (model over-cautious)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any

from cellforge.diagnostician import DiagnosisReport
from cellforge.diagnostics import Diagnostic

# ---------------------------------------------------------------------------
# Public constants — explicit so callers can reason about the policy
# ---------------------------------------------------------------------------

#: Number of consecutive prediction-reality agreements required to earn the
#: *next* tier.  Five is deliberately conservative for a safety-critical domain.
PROMOTION_STREAK: int = 5

# A key is a (cell_id, capability) tuple.
_Key = tuple[str, str]


# ---------------------------------------------------------------------------
# Tier enum
# ---------------------------------------------------------------------------

class Tier(IntEnum):
    """Autonomy tiers, ordered from lowest to highest write-access.

    The IntEnum ordering lets callers use comparison operators naturally:
    ``Tier.ADVISORY < Tier.CONFIG < Tier.OPERATOR``.
    """

    ADVISORY = 0   # produces human-facing artifacts; blast radius: zero
    CONFIG = 1     # compiles machine-consumable config; blast radius: contained
    OPERATOR = 2   # connects to live instruments; requires heaviest gate


_TIER_LIST: list[Tier] = [Tier.ADVISORY, Tier.CONFIG, Tier.OPERATOR]


# ---------------------------------------------------------------------------
# Per-key state
# ---------------------------------------------------------------------------

@dataclass
class _KeyState:
    """Mutable state for one (cell_id, capability) key."""

    tier: Tier = Tier.ADVISORY
    streak: int = 0          # consecutive agreements since last disagreement/promotion

    def record(self, agreement: bool) -> None:
        """Update state for one prediction-vs-reality outcome."""
        if agreement:
            self.streak += 1
            if self.streak >= PROMOTION_STREAK:
                # Promote if not already at the top.
                tier_idx = _TIER_LIST.index(self.tier)
                if tier_idx < len(_TIER_LIST) - 1:
                    self.tier = _TIER_LIST[tier_idx + 1]
                self.streak = 0  # reset after promotion (or at ceiling)
        else:
            # Demote by one tier (floor: ADVISORY) and reset streak.
            tier_idx = _TIER_LIST.index(self.tier)
            if tier_idx > 0:
                self.tier = _TIER_LIST[tier_idx - 1]
            self.streak = 0


# ---------------------------------------------------------------------------
# TierLedger
# ---------------------------------------------------------------------------

class TierLedger:
    """Tracks rolling prediction-vs-reality outcomes per (cell_id, capability) key.

    Usage::

        ledger = TierLedger()
        key = ("cell-A", "transfer")

        # After a run, supply what the validator predicted and what the
        # Diagnostician observed.
        ledger.record(key, predicted_ok=True, observed_ok=True)   # agreement
        ledger.tier_for(key)   # → Tier.ADVISORY (need more agreements)

        # Or use the object-level helper:
        record_from_objects(ledger, key, validation_diags, diagnosis_report)
    """

    def __init__(self) -> None:
        self._states: dict[_Key, _KeyState] = {}

    def _state(self, key: _Key) -> _KeyState:
        if key not in self._states:
            self._states[key] = _KeyState()
        return self._states[key]

    def record(self, key: _Key, *, predicted_ok: bool, observed_ok: bool) -> None:
        """Record one prediction-vs-reality outcome for *key*.

        Agreement: prediction matches reality (both OK or both FAIL).
        Disagreement: prediction and reality diverge (promotes/demotes accordingly).
        """
        agreement = predicted_ok == observed_ok
        self._state(key).record(agreement)

    def tier_for(self, key: _Key) -> Tier:
        """Return the current autonomy tier for *key*.

        Unknown keys start at ADVISORY — the safest default.
        """
        return self._state(key).tier

    def streak_for(self, key: _Key) -> int:
        """Return the current consecutive-agreement streak for *key* (0-based)."""
        return self._state(key).streak


# ---------------------------------------------------------------------------
# Convenience helper: derive (predicted_ok, observed_ok) from real objects
# ---------------------------------------------------------------------------

def record_from_objects(
    ledger: TierLedger,
    key: _Key,
    validation_diagnostics: list[Diagnostic],
    diagnosis_report: DiagnosisReport,
) -> None:
    """Derive predicted_ok / observed_ok from real objects and record the outcome.

    ``predicted_ok``
        True when the validation result contains **no error-severity** Diagnostics
        (i.e. the validator/simulator believed the design would work).

    ``observed_ok``
        True when the DiagnosisReport is healthy — ``report.healthy`` is True,
        meaning none of its findings carry error severity.

    This is the primary integration point: call it after each (validate, run,
    diagnose) cycle to accumulate the trust track record.
    """
    predicted_ok = not any(d.is_error for d in validation_diagnostics)
    observed_ok = diagnosis_report.healthy
    ledger.record(key, predicted_ok=predicted_ok, observed_ok=observed_ok)
