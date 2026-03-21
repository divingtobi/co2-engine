"""Unit tests for BfePoolCalculator against official BFE PDF examples."""

from decimal import Decimal

import pytest

from co2_engine.params import YearParams
from co2_engine.pool_calculator import Bfe2025PoolCalculator
from co2_engine.types import VehicleInput


@pytest.fixture
def pw_2026() -> YearParams:
    return YearParams(
        vehicle_type="PW", year=2026,
        base_target=Decimal("93.6"), mt2=Decimal("1777"),
        z_below=Decimal("-0.0144"), z_above=Decimal("-0.0144"),
        zlev_threshold=Decimal("0.24"), zlev_weight_factor=Decimal("0.7"),
        zlev_max_reduction=Decimal("0.06"), sanction_rate=Decimal("95"),
    )


@pytest.fixture
def lnf_2026() -> YearParams:
    return YearParams(
        vehicle_type="LNF", year=2026,
        base_target=Decimal("153.9"), mt2=Decimal("2130"),
        z_below=Decimal("0.0848"), z_above=Decimal("0.1064"),
        zlev_threshold=Decimal("0.09"), zlev_weight_factor=Decimal("1.0"),
        zlev_max_reduction=Decimal("0.06"), sanction_rate=Decimal("95"),
    )


def _expand(entries: list[tuple]) -> list[VehicleInput]:
    """Expand (co2, weight, ei, count) tuples into individual VehicleInput objects."""
    result = []
    for co2, weight, ei, count in entries:
        for _ in range(count):
            result.append(VehicleInput(
                co2_emission=Decimal(str(co2)),
                tatsaechliche_masse=weight,
                einsparungen_wltp=Decimal(str(ei)),
            ))
    return result


class TestPwPdfExample:
    """Full BFE PW 2026 example: 122 vehicles → CHF 26,657.00"""

    VEHICLES = [
        # (co2, weight, ei_reduction, count)
        (61,  1900, 0, 6),
        (220, 1300, 1, 20),
        (130, 1500, 2, 60),
        (0,   1850, 0, 26),
        (20,  2200, 0, 10),
    ]
    RED_ST = Decimal("151.8")

    def test_total_vehicles(self, pw_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(pw_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.n == 122

    def test_fleet_target(self, pw_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(pw_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.target == Decimal("95.877")

    def test_mco2(self, pw_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(pw_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.mco2 == Decimal("98.179")

    def test_excess(self, pw_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(pw_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.excess == Decimal("2.30")

    def test_total_sanction(self, pw_2026):
        """Must exactly match BFE official result: CHF 26,657.00"""
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(pw_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.total_sanction == Decimal("26657.00")


class TestLnfPdfExample:
    """Full BFE LNF 2026 example: 75 vehicles → CHF 58,282.50"""

    VEHICLES = [
        (40,  2100, 0, 5),
        (170, 1800, 2, 15),
        (230, 2200, 1, 45),
        (0,   2300, 0, 10),
    ]
    RED_ST = Decimal("151.8")

    def test_fleet_target(self, lnf_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(lnf_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.target == Decimal("153.617")

    def test_mco2(self, lnf_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(lnf_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.mco2 == Decimal("161.802")

    def test_excess(self, lnf_2026):
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(lnf_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.excess == Decimal("8.18")

    def test_total_sanction(self, lnf_2026):
        """Must exactly match BFE official result: CHF 58,282.50"""
        vehicles = _expand(self.VEHICLES)
        calc = Bfe2025PoolCalculator(lnf_2026)
        result = calc.calculate(vehicles, red_st=self.RED_ST)
        assert result.total_sanction == Decimal("58282.50")


class TestEdgeCases:
    def test_all_below_target_no_sanction(self, pw_2026):
        vehicles = [VehicleInput(
            co2_emission=Decimal("50"),
            tatsaechliche_masse=1600,
            einsparungen_wltp=Decimal("0"),
        )] * 10
        calc = Bfe2025PoolCalculator(pw_2026)
        result = calc.calculate(vehicles)
        assert result.excess == Decimal("0.00")
        assert result.total_sanction == Decimal("0.00")

    def test_empty_pool_raises(self, pw_2026):
        calc = Bfe2025PoolCalculator(pw_2026)
        with pytest.raises(ValueError):
            calc.calculate([])
