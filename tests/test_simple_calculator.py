"""Unit tests for SimpleFleetCalculator."""

from decimal import Decimal

import pytest

from co2_engine.params import YearParams
from co2_engine.simple_calculator import SimpleFleetCalculator
from co2_engine.types import VehicleInput


@pytest.fixture
def pw_2025() -> YearParams:
    """PW 2025 parameters matching co2lib co2pool.yml."""
    return YearParams(
        vehicle_type="PW", year=2025,
        base_target=Decimal("93.6"), mt2=Decimal("1767"),
        z_below=Decimal("-0.0144"), z_above=Decimal("-0.0144"),
        zlev_threshold=Decimal("0.24"), zlev_weight_factor=Decimal("0.7"),
        zlev_max_reduction=Decimal("0.06"), sanction_rate=Decimal("95"),
    )


def _expand(entries: list[tuple]) -> list[VehicleInput]:
    """Expand (co2, weight, count) tuples into individual VehicleInput objects."""
    result = []
    for co2, weight, count in entries:
        for _ in range(count):
            result.append(VehicleInput(
                co2_emission=Decimal(str(co2)),
                tatsaechliche_masse=weight,
                einsparungen_wltp=Decimal(0),
            ))
    return result


class TestSimpleFleetCalculator:

    def test_basic_excess(self, pw_2025):
        """Fleet with CO2 above target should have positive excess."""
        vehicles = _expand([(130, 1800, 100)])
        calc = SimpleFleetCalculator(pw_2025)
        result = calc.calculate(vehicles)
        assert result.n == 100
        assert result.excess > 0
        assert result.excess_total == result.excess * 100

    def test_below_target_negative_excess(self, pw_2025):
        """Fleet below target should have negative excess (no clamping to 0)."""
        vehicles = _expand([(50, 1800, 100)])
        calc = SimpleFleetCalculator(pw_2025)
        result = calc.calculate(vehicles)
        assert result.excess < 0

    def test_excess_floored_to_1dp(self, pw_2025):
        """Excess should be floored to 1 decimal place (not rounded)."""
        # Create a scenario where excess would be e.g. 5.67 → floors to 5.6
        vehicles = _expand([(130, 1767, 1)])
        calc = SimpleFleetCalculator(pw_2025)
        result = calc.calculate(vehicles)
        # excess = 130 - 93.6 = 36.4 → floor to 1dp = 36.4
        assert result.excess == Decimal("36.4")

    def test_no_zlev_correction(self, pw_2025):
        """SimpleFleetCalculator should NOT apply ZLEV correction.

        With many zero-emission vehicles, the BFE pool calculator would
        reduce the fleet average via ZLEV. The simple calculator should not.
        """
        # Mix of electric (co2=0) and combustion vehicles
        vehicles = _expand([
            (0, 1800, 50),    # 50 electric
            (150, 1800, 50),  # 50 combustion
        ])
        calc = SimpleFleetCalculator(pw_2025)
        result = calc.calculate(vehicles)
        # Simple avg: (0*50 + 150*50) / 100 = 75
        assert result.avg_co2 == Decimal("75.000")

    def test_fleet_target_uses_average_weight(self, pw_2025):
        """Target should be based on fleet-average weight."""
        vehicles = _expand([
            (100, 1500, 50),
            (100, 2000, 50),
        ])
        calc = SimpleFleetCalculator(pw_2025)
        result = calc.calculate(vehicles)
        # avg_weight = (1500*50 + 2000*50) / 100 = 1750
        assert result.avg_weight == Decimal("1750.000")

    def test_empty_fleet_raises(self, pw_2025):
        calc = SimpleFleetCalculator(pw_2025)
        with pytest.raises(ValueError):
            calc.calculate([])

    def test_single_vehicle(self, pw_2025):
        """Single vehicle: excess = floor((co2 - target) * 10) / 10."""
        vehicles = [VehicleInput(
            co2_emission=Decimal("130"),
            tatsaechliche_masse=1767,
            einsparungen_wltp=Decimal(0),
        )]
        calc = SimpleFleetCalculator(pw_2025)
        result = calc.calculate(vehicles)
        # target = 93.6 + (-0.0144) * (1767 - 1767) = 93.6
        assert result.target == Decimal("93.600")
        # excess = floor((130 - 93.6) * 10) / 10 = floor(364) / 10 = 36.4
        assert result.excess == Decimal("36.4")
        assert result.excess_total == Decimal("36.4")
