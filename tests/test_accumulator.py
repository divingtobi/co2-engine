"""Parity tests: FleetAccumulator / calculate_weighted vs expanded-list calculators.

Every assertion is exact equality on full result dataclasses — the weighted
path must be indistinguishable from expanding each group into ``count``
individual ``VehicleInput`` objects.
"""

import random
from decimal import Decimal

import pytest

from co2_engine.accumulator import FleetAccumulator
from co2_engine.params import YearParams
from co2_engine.pool_calculator import Bfe2025PoolCalculator
from co2_engine.simple_calculator import SimpleFleetCalculator
from co2_engine.types import VehicleInput, WeightedVehicleGroup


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


def _groups(entries: list[tuple]) -> list[WeightedVehicleGroup]:
    """Build WeightedVehicleGroup objects from the same (co2, weight, ei, count) tuples."""
    return [
        WeightedVehicleGroup(
            co2_emission=Decimal(str(co2)),
            tatsaechliche_masse=weight,
            count=count,
            einsparungen_wltp=Decimal(str(ei)),
        )
        for co2, weight, ei, count in entries
    ]


# BFE PW 2026 PDF example — exercises ZLEV (active, unclamped), einsparungen, red_st
PDF_PW = [
    (61,  1900, 0, 6),
    (220, 1300, 1, 20),
    (130, 1500, 2, 60),
    (0,   1850, 0, 26),
    (20,  2200, 0, 10),
]
RED_ST = Decimal("151.8")


class TestSimpleParity:
    def test_positive_excess(self, pw_2026):
        entries = [(150, 1600, 0, 40), (95.5, 1800, 0, 25), (0, 2000, 0, 12)]
        expected = SimpleFleetCalculator(pw_2026).calculate(_expand(entries))
        assert SimpleFleetCalculator(pw_2026).calculate_weighted(_groups(entries)) == expected
        assert expected.excess > 0

    def test_negative_excess_truncates_toward_zero(self, pw_2026):
        # All weights == mt2 → target 93.600; avg_co2 90.33 → raw −3.27 → −3.2
        entries = [(90, 1777, 0, 1), (90.66, 1777, 0, 1)]
        expected = SimpleFleetCalculator(pw_2026).calculate(_expand(entries))
        result = SimpleFleetCalculator(pw_2026).calculate_weighted(_groups(entries))
        assert result == expected
        assert result.excess == Decimal("-3.2")  # int() truncation, not floor to −3.3


class TestBfeParity:
    def test_pdf_example_with_einsparungen_and_red_st(self, pw_2026):
        expected = Bfe2025PoolCalculator(pw_2026).calculate(_expand(PDF_PW), red_st=RED_ST)
        result = Bfe2025PoolCalculator(pw_2026).calculate_weighted(_groups(PDF_PW), red_st=RED_ST)
        assert result == expected
        assert result.total_sanction == Decimal("26657.00")  # official BFE value

    def test_zlev_active(self, pw_2026):
        # ZLEV share ≈ 0.268 → zlev ≈ 0.028, strictly between 0 and the 0.06 cap
        entries = [(0, 1850, 0, 20), (45.5, 1600, 0, 10), (49, 1700, 0, 10), (130, 1500, 0, 60)]
        expected = Bfe2025PoolCalculator(pw_2026).calculate(_expand(entries))
        result = Bfe2025PoolCalculator(pw_2026).calculate_weighted(_groups(entries))
        assert result == expected
        assert Decimal(0) < result.zlev_reduction < pw_2026.zlev_max_reduction

    def test_zlev_clamped_at_max(self, pw_2026):
        entries = [(0, 1900, 0, 80), (130, 1500, 0, 20)]
        expected = Bfe2025PoolCalculator(pw_2026).calculate(_expand(entries))
        result = Bfe2025PoolCalculator(pw_2026).calculate_weighted(_groups(entries))
        assert result == expected
        assert result.zlev_reduction == pw_2026.zlev_max_reduction

    def test_zlev_below_threshold(self, pw_2026):
        entries = [(130, 1500, 0, 50), (180, 1900, 0, 50)]
        expected = Bfe2025PoolCalculator(pw_2026).calculate(_expand(entries))
        result = Bfe2025PoolCalculator(pw_2026).calculate_weighted(_groups(entries))
        assert result == expected
        assert result.zlev_reduction == Decimal(0)

    def test_excess_clamped_to_zero(self, pw_2026):
        entries = [(50, 1600, 0, 10)]
        expected = Bfe2025PoolCalculator(pw_2026).calculate(_expand(entries))
        result = Bfe2025PoolCalculator(pw_2026).calculate_weighted(_groups(entries))
        assert result == expected
        assert result.excess == Decimal("0.00")

    def test_lnf_z_above_branch(self, lnf_2026):
        # avg_weight > mt2 (2130) → z_above slope
        entries = [(230, 2200, 1, 45), (0, 2300, 0, 10), (170, 2250, 2, 15)]
        expected_bfe = Bfe2025PoolCalculator(lnf_2026).calculate(_expand(entries))
        assert Bfe2025PoolCalculator(lnf_2026).calculate_weighted(_groups(entries)) == expected_bfe
        assert expected_bfe.avg_weight > lnf_2026.mt2
        expected_simple = SimpleFleetCalculator(lnf_2026).calculate(_expand(entries))
        assert SimpleFleetCalculator(lnf_2026).calculate_weighted(_groups(entries)) == expected_simple


class TestIncremental:
    def test_incremental_equals_from_scratch(self, pw_2026):
        """After each monthly add(), results match a from-scratch calculation
        over the cumulative expanded list — licenses cumulative time series."""
        rng = random.Random(42)
        months = [
            [
                (rng.choice([0, 20, 45.5, 95, 130.7, 180, 220]),
                 rng.randint(900, 2600), 0, rng.randint(1, 400))
                for _ in range(rng.randint(1, 6))
            ]
            for _ in range(12)
        ]
        acc = FleetAccumulator(pw_2026)
        cumulative: list[tuple] = []
        for month_entries in months:
            acc.add(_groups(month_entries))
            cumulative.extend(month_entries)
            expanded = _expand(cumulative)
            assert acc.simple_result() == SimpleFleetCalculator(pw_2026).calculate(expanded)
            assert acc.bfe_result() == Bfe2025PoolCalculator(pw_2026).calculate(expanded)
            assert acc.n == len(expanded)

    def test_result_is_pure_read(self, pw_2026):
        acc = FleetAccumulator(pw_2026)
        acc.add(_groups([(130, 1500, 0, 10)]))
        first = acc.simple_result()
        assert acc.simple_result() == first
        assert acc.bfe_result() == acc.bfe_result()


class TestRandomizedParity:
    @pytest.mark.parametrize("seed", [1, 7, 99])
    def test_random_fleets(self, pw_2026, lnf_2026, seed):
        rng = random.Random(seed)
        entries = [
            (round(rng.uniform(0, 250), rng.choice([0, 1, 2])),
             rng.randint(800, 3500), rng.choice([0, 1, 2]), rng.randint(1, 500))
            for _ in range(50)
        ]
        for params in (pw_2026, lnf_2026):
            expanded = _expand(entries)
            groups = _groups(entries)
            assert (SimpleFleetCalculator(params).calculate_weighted(groups)
                    == SimpleFleetCalculator(params).calculate(expanded))
            assert (Bfe2025PoolCalculator(params).calculate_weighted(groups)
                    == Bfe2025PoolCalculator(params).calculate(expanded))


class TestPrecision:
    def test_float_noise_co2_times_large_count(self, pw_2026):
        """17-significant-digit co2 × count 5000 stays exact under the
        default 28-digit Decimal context — grouped == expanded."""
        noisy = 0.1 + 0.2  # 0.30000000000000004
        entries = [(noisy, 1777, 0, 5000), (130, 1500, 0, 100)]
        expected_simple = SimpleFleetCalculator(pw_2026).calculate(_expand(entries))
        assert SimpleFleetCalculator(pw_2026).calculate_weighted(_groups(entries)) == expected_simple
        expected_bfe = Bfe2025PoolCalculator(pw_2026).calculate(_expand(entries))
        assert Bfe2025PoolCalculator(pw_2026).calculate_weighted(_groups(entries)) == expected_bfe


class TestEdgeCases:
    def test_empty_accumulator_raises(self, pw_2026):
        acc = FleetAccumulator(pw_2026)
        with pytest.raises(ValueError):
            acc.simple_result()
        with pytest.raises(ValueError):
            acc.bfe_result()

    def test_zero_count_group_is_noop(self, pw_2026):
        entries = [(130, 1500, 0, 10)]
        acc = FleetAccumulator(pw_2026)
        acc.add(_groups(entries))
        acc.add([WeightedVehicleGroup(Decimal("99"), 2000, count=0)])
        assert acc.n == 10
        assert acc.simple_result() == SimpleFleetCalculator(pw_2026).calculate(_expand(entries))
        assert acc.bfe_result() == Bfe2025PoolCalculator(pw_2026).calculate(_expand(entries))

    def test_negative_count_raises(self):
        with pytest.raises(ValueError):
            WeightedVehicleGroup(Decimal("130"), 1500, count=-1)
