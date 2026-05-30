"""Tests for typed per-instrument capability schemas (grounding layer 1 enrichment).

These tests cover:
- ParamSpec and CapabilitySchema construction
- Capability.validate_params returning empty list for valid params
- Out-of-range numeric params yield a violation naming the param
- Missing required params are flagged
- Capabilities with no schema always validate OK (backward compat)
- Catalog-enriched capabilities validate real transfers / thermocycles
"""

from cellforge.model import Capability, ParamSpec, CapabilitySchema
from cellforge.catalog import (
    opentrons_ot2,
    opentrons_flex,
    hamilton_star,
    biorad_cfx,
    microfluidic_subcell,
    transport_arm,
)


# ---------------------------------------------------------------------------
# ParamSpec / CapabilitySchema construction
# ---------------------------------------------------------------------------

class TestParamSpecConstruction:
    def test_required_float_param(self):
        p = ParamSpec(type="float", unit="ul", min=1.0, max=300.0, required=True)
        assert p.type == "float"
        assert p.min == 1.0
        assert p.max == 300.0
        assert p.required is True

    def test_optional_int_param_defaults(self):
        p = ParamSpec(type="int")
        assert p.required is False   # default: not required
        assert p.min is None
        assert p.max is None
        assert p.unit is None

    def test_capability_schema_stores_params(self):
        schema = CapabilitySchema(
            params={
                "volume_ul": ParamSpec(type="float", unit="ul", min=1, max=300, required=True)
            }
        )
        assert "volume_ul" in schema.params


# ---------------------------------------------------------------------------
# Capability.validate_params
# ---------------------------------------------------------------------------

class TestCapabilityValidateParams:
    """Core validation logic — no catalog involvement."""

    def _make_transfer_cap(self) -> Capability:
        schema = CapabilitySchema(
            params={
                "volume_ul": ParamSpec(type="float", unit="ul", min=1.0, max=300.0, required=True),
                "mix_cycles": ParamSpec(type="int", min=0, max=10, required=False),
            }
        )
        return Capability("transfer", limits={"max_volume_ul": 300, "min_volume_ul": 1},
                          schema=schema)

    # --- valid cases ---------------------------------------------------------

    def test_valid_params_returns_empty_violations(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 50.0})
        assert violations == []

    def test_valid_params_with_optional_included(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 100.0, "mix_cycles": 3})
        assert violations == []

    def test_valid_params_boundary_min(self):
        cap = self._make_transfer_cap()
        assert cap.validate_params({"volume_ul": 1.0}) == []

    def test_valid_params_boundary_max(self):
        cap = self._make_transfer_cap()
        assert cap.validate_params({"volume_ul": 300.0}) == []

    # --- out-of-range --------------------------------------------------------

    def test_volume_above_max_yields_violation(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 500.0})
        assert len(violations) == 1
        assert "volume_ul" in violations[0]

    def test_volume_below_min_yields_violation(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 0.0})
        assert len(violations) == 1
        assert "volume_ul" in violations[0]

    def test_optional_out_of_range_yields_violation(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 50.0, "mix_cycles": 99})
        assert len(violations) == 1
        assert "mix_cycles" in violations[0]

    def test_multiple_violations_all_reported(self):
        cap = self._make_transfer_cap()
        # Both params bad
        violations = cap.validate_params({"volume_ul": 9999.0, "mix_cycles": 99})
        params_mentioned = {v for v in violations if "volume_ul" in v or "mix_cycles" in v}
        assert len(params_mentioned) == 2

    # --- missing required params ---------------------------------------------

    def test_missing_required_param_is_flagged(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({})
        assert any("volume_ul" in v for v in violations)

    def test_missing_optional_param_not_flagged(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 50.0})
        # mix_cycles is optional — absence must not produce a violation
        assert not any("mix_cycles" in v for v in violations)

    # --- unknown extra params are not penalised ------------------------------

    def test_extra_unknown_param_ignored(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": 50.0, "undocumented": "x"})
        assert violations == []

    # --- type coercion guard -------------------------------------------------

    def test_int_value_accepted_for_float_param(self):
        """int 50 should be accepted where float is expected (Python numeric compat)."""
        cap = self._make_transfer_cap()
        assert cap.validate_params({"volume_ul": 50}) == []  # int literal

    def test_wrong_type_string_for_numeric_param_yields_violation(self):
        cap = self._make_transfer_cap()
        violations = cap.validate_params({"volume_ul": "lots"})
        assert any("volume_ul" in v for v in violations)

    # --- no schema → backward-compatible pass --------------------------------

    def test_capability_without_schema_validates_anything_ok(self):
        """Existing capabilities with no schema must not break."""
        cap = Capability("transfer", {"max_volume_ul": 1000})
        assert cap.validate_params({"volume_ul": 9999}) == []
        assert cap.validate_params({}) == []

    def test_capability_empty_limits_no_schema_ok(self):
        cap = Capability("move", {})
        assert cap.validate_params({"distance_mm": 500}) == []


# ---------------------------------------------------------------------------
# Catalog integration — enriched instruments
# ---------------------------------------------------------------------------

class TestCatalogSchemaIntegration:
    """Verify that catalog factories wire up schemas correctly."""

    # OT-2 transfer
    def test_ot2_valid_transfer_passes(self):
        cap = opentrons_ot2().supports("transfer")
        assert cap is not None
        violations = cap.validate_params({"volume_ul": 100.0})
        assert violations == []

    def test_ot2_transfer_above_300_yields_violation(self):
        cap = opentrons_ot2().supports("transfer")
        violations = cap.validate_params({"volume_ul": 301.0})
        assert any("volume_ul" in v for v in violations)

    def test_ot2_transfer_below_1_yields_violation(self):
        cap = opentrons_ot2().supports("transfer")
        violations = cap.validate_params({"volume_ul": 0.5})
        assert any("volume_ul" in v for v in violations)

    def test_ot2_transfer_missing_volume_yields_violation(self):
        cap = opentrons_ot2().supports("transfer")
        violations = cap.validate_params({})
        assert any("volume_ul" in v for v in violations)

    # Flex transfer
    def test_flex_valid_transfer_passes(self):
        cap = opentrons_flex().supports("transfer")
        assert cap.validate_params({"volume_ul": 800.0}) == []

    def test_flex_transfer_above_1000_yields_violation(self):
        cap = opentrons_flex().supports("transfer")
        violations = cap.validate_params({"volume_ul": 1001.0})
        assert any("volume_ul" in v for v in violations)

    # Hamilton STAR transfer
    def test_hamilton_valid_transfer_passes(self):
        cap = hamilton_star().supports("transfer")
        assert cap.validate_params({"volume_ul": 500.0}) == []

    def test_hamilton_transfer_out_of_range(self):
        cap = hamilton_star().supports("transfer")
        violations = cap.validate_params({"volume_ul": 0.0})
        assert any("volume_ul" in v for v in violations)

    # Bio-Rad CFX thermocycle
    def test_thermocycler_valid_thermocycle_passes(self):
        cap = biorad_cfx().supports("thermocycle")
        assert cap is not None
        violations = cap.validate_params({"cycles": 35, "temp_c": 72.0})
        assert violations == []

    def test_thermocycler_cycles_out_of_range(self):
        cap = biorad_cfx().supports("thermocycle")
        violations = cap.validate_params({"cycles": 0, "temp_c": 72.0})
        assert any("cycles" in v for v in violations)

    def test_thermocycler_cycles_above_max(self):
        cap = biorad_cfx().supports("thermocycle")
        violations = cap.validate_params({"cycles": 100, "temp_c": 72.0})
        assert any("cycles" in v for v in violations)

    def test_thermocycler_temp_above_max_yields_violation(self):
        cap = biorad_cfx().supports("thermocycle")
        violations = cap.validate_params({"cycles": 35, "temp_c": 101.0})
        assert any("temp_c" in v for v in violations)

    def test_thermocycler_temp_below_min_yields_violation(self):
        cap = biorad_cfx().supports("thermocycle")
        violations = cap.validate_params({"cycles": 35, "temp_c": 3.0})
        assert any("temp_c" in v for v in violations)

    def test_thermocycler_missing_required_cycles(self):
        cap = biorad_cfx().supports("thermocycle")
        violations = cap.validate_params({"temp_c": 72.0})
        assert any("cycles" in v for v in violations)

    # Microfluidic cleanup
    def test_microfluidic_valid_cleanup_passes(self):
        cap = microfluidic_subcell().supports("microfluidic_cleanup")
        assert cap is not None
        violations = cap.validate_params({"sample_count": 48})
        assert violations == []

    def test_microfluidic_cleanup_too_many_samples(self):
        cap = microfluidic_subcell().supports("microfluidic_cleanup")
        violations = cap.validate_params({"sample_count": 97})
        assert any("sample_count" in v for v in violations)

    # Transport arm move
    def test_transport_valid_move_passes(self):
        cap = transport_arm().supports("move")
        assert cap is not None
        violations = cap.validate_params({"payload_g": 500.0})
        assert violations == []

    def test_transport_payload_too_heavy(self):
        cap = transport_arm().supports("move")
        violations = cap.validate_params({"payload_g": 1201.0})
        assert any("payload_g" in v for v in violations)

    # Backward-compat: limits still work after schema enrichment
    def test_ot2_limits_unchanged(self):
        cap = opentrons_ot2().supports("transfer")
        assert cap.limits["max_volume_ul"] == 300
        assert cap.limits["min_volume_ul"] == 1

    def test_flex_limits_unchanged(self):
        cap = opentrons_flex().supports("transfer")
        assert cap.limits["max_volume_ul"] == 1000

    def test_thermocycler_limits_unchanged(self):
        cap = biorad_cfx().supports("thermocycle")
        assert cap.limits["max_cycles"] == 99
        assert cap.limits["min_temp_c"] == 4
        assert cap.limits["max_temp_c"] == 100
