"""Unit tests for BfeVehicleCalculator."""

from decimal import Decimal

import pytest

from co2_engine.params import YearParams
from co2_engine.types import VehicleInput
from co2_engine.vehicle_calculator import Bfe2025VehicleCalculator


@pytest.fixture
def pw_2026() -> YearParams:
    return YearParams(
        vehicle_type="PW", year=2026,
        base_target=Decimal("93.6"), mt2=Decimal("1777"),
        z_below=Decimal("-0.0144"), z_above=Decimal("-0.0144"),
        zlev_threshold=Decimal("0.24"), zlev_weight_factor=Decimal("0.7"),
        zlev_max_reduction=Decimal("0.06"), sanction_rate=Decimal("95"),
    )


def test_vehicle_with_excess(pw_2026):
    calc = Bfe2025VehicleCalculator(pw_2026)
    result = calc.calculate(VehicleInput(
        co2_emission=Decimal("130"),
        tatsaechliche_masse=1618,
        einsparungen_wltp=Decimal("0"),
    ))
    assert result.has_excess is True
    assert result.excess_emission > Decimal("0")
    assert result.bfe_sanction > Decimal("0")


def test_vehicle_below_target_no_excess(pw_2026):
    calc = Bfe2025VehicleCalculator(pw_2026)
    result = calc.calculate(VehicleInput(
        co2_emission=Decimal("80"),
        tatsaechliche_masse=1777,
        einsparungen_wltp=Decimal("0"),
    ))
    assert result.has_excess is False
    assert result.excess_emission == Decimal("0.00")
    assert result.bfe_sanction == Decimal("0.00")


def test_zero_emission_vehicle(pw_2026):
    calc = Bfe2025VehicleCalculator(pw_2026)
    result = calc.calculate(VehicleInput(
        co2_emission=Decimal("0"),
        tatsaechliche_masse=2000,
        einsparungen_wltp=Decimal("0"),
    ))
    assert result.has_excess is False
    assert result.excess_emission == Decimal("0.00")


def test_ei_reduction_reduces_excess(pw_2026):
    calc = Bfe2025VehicleCalculator(pw_2026)
    inp = VehicleInput(
        co2_emission=Decimal("130"),
        tatsaechliche_masse=1777,
        einsparungen_wltp=Decimal("0"),
    )
    inp_ei = VehicleInput(
        co2_emission=Decimal("130"),
        tatsaechliche_masse=1777,
        einsparungen_wltp=Decimal("5"),
    )
    result = calc.calculate(inp)
    result_ei = calc.calculate(inp_ei)
    assert result_ei.excess_emission < result.excess_emission


def test_sanction_calculation(pw_2026):
    # weight=1777 → target=93.6, co2=100 → excess=6.4 → sanction=608
    calc = Bfe2025VehicleCalculator(pw_2026)
    result = calc.calculate(VehicleInput(
        co2_emission=Decimal("100"),
        tatsaechliche_masse=1777,
        einsparungen_wltp=Decimal("0"),
    ))
    assert result.excess_emission == Decimal("6.40")
    assert result.bfe_sanction == Decimal("608.00")


def test_lnf_above_mt2_sanction_uses_z_above():
    # weight=2300 > mt2=2130 → z_above: target = 153.9 + 0.1064 * 170 = 171.988
    # co2=200 → excess = 28.012 → floor 28.01 → sanction = 28.01 * 95 = 2660.95
    lnf_2026 = YearParams(
        vehicle_type="LNF", year=2026,
        base_target=Decimal("153.9"), mt2=Decimal("2130"),
        z_below=Decimal("0.0848"), z_above=Decimal("0.1064"),
        zlev_threshold=Decimal("0.09"), zlev_weight_factor=Decimal("1.0"),
        zlev_max_reduction=Decimal("0.06"), sanction_rate=Decimal("95"),
    )
    calc = Bfe2025VehicleCalculator(lnf_2026)
    result = calc.calculate(VehicleInput(
        co2_emission=Decimal("200"),
        tatsaechliche_masse=2300,
        einsparungen_wltp=Decimal("0"),
    ))
    assert result.target_emission == Decimal("171.9880")
    assert result.excess_emission == Decimal("28.01")
    assert result.bfe_sanction == Decimal("2660.95")
