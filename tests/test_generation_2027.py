"""Formula generation 2027: excess rounded down to 0.1 g instead of 0.01 g.

Legal basis: CO2-Verordnung, amendment of 25.11.2026 (AS 2026 760), in force
1.1.2027 — Art. 30 Abs. 2 Bst. a (fleets), applied to single vehicles of small
importers by Art. 35 Abs. 2. Parameter values: Anhang 4a Ziff. 2.1/2.2, Anhang 5
Ziff. 1 and Art. 26c.

The fleet expectations reuse the vehicles of BFE's 2026 worked examples with the
2027 parameters and were computed independently of the engine with exact
fractions. They are not official BFE 2027 figures.
"""

from dataclasses import replace
from decimal import Decimal

import pytest

from co2_engine import (
    Bfe2025PoolCalculator,
    Bfe2025VehicleCalculator,
    BfeCalculationService,
    FleetAccumulator,
    VehicleInput,
    WeightedVehicleGroup,
    YearParams,
    build_registry,
)
from co2_engine.math import floor_excess

PW_2027 = YearParams(
    vehicle_type="PW", year=2027,
    base_target=Decimal("93.6"), mt2=Decimal("1819"),
    z_below=Decimal("-0.0144"), z_above=Decimal("-0.0144"),
    zlev_threshold=Decimal("0.25"), zlev_weight_factor=Decimal("0.7"),
    zlev_max_reduction=Decimal("0.05"), sanction_rate=Decimal("95"),
    formula_generation="2027",
)
LNF_2027 = YearParams(
    vehicle_type="LNF", year=2027,
    base_target=Decimal("153.9"), mt2=Decimal("2116"),
    z_below=Decimal("0.0848"), z_above=Decimal("0.1064"),
    zlev_threshold=Decimal("0.10"), zlev_weight_factor=Decimal("1.0"),
    zlev_max_reduction=Decimal("0.05"), sanction_rate=Decimal("95"),
    formula_generation="2027",
)

# (co2, weight, eco-innovation, count) — BFE worked examples 12404 / 12405
PW_FLEET = [
    (61, 1900, 0, 6), (220, 1300, 1, 20), (130, 1500, 2, 60),
    (0, 1850, 0, 26), (20, 2200, 0, 10),
]
LNF_FLEET = [(40, 2100, 0, 5), (170, 1800, 2, 15), (230, 2200, 1, 45), (0, 2300, 0, 10)]
RED_ST = Decimal("151.8")


def _vehicle(co2: int, weight: int, ei: int = 0) -> VehicleInput:
    return VehicleInput(Decimal(co2), weight, Decimal(ei))


def _fleet(entries: list[tuple[int, int, int, int]]) -> list[VehicleInput]:
    return [_vehicle(co2, w, ei) for co2, w, ei, n in entries for _ in range(n)]


@pytest.mark.parametrize(
    ("generation", "expected"),
    [("2025", "2.39"), ("2026", "2.39"), ("2027", "2.3")],
)
def test_floor_excess_step_per_generation(generation: str, expected: str) -> None:
    params = replace(PW_2027, formula_generation=generation)
    assert floor_excess(Decimal("2.399"), params) == Decimal(expected)


def test_floor_excess_unknown_generation_fails_loud() -> None:
    params = replace(PW_2027, formula_generation="2030")
    with pytest.raises(ValueError, match="2030"):
        floor_excess(Decimal("1"), params)


def test_vehicle_pw_2027() -> None:
    # target = 93.6 - 0.0144 * (1600 - 1819) = 96.7536 → excess 53.2464 → 53.2
    result = Bfe2025VehicleCalculator(PW_2027).calculate(_vehicle(150, 1600))
    assert result.target_emission == Decimal("96.7536")
    assert result.excess_emission == Decimal("53.2")
    assert result.bfe_sanction == Decimal("5054.0")


def test_vehicle_same_numbers_generation_2026_keeps_hundredths() -> None:
    params = replace(PW_2027, formula_generation="2026")
    result = Bfe2025VehicleCalculator(params).calculate(_vehicle(150, 1600))
    assert result.excess_emission == Decimal("53.24")
    assert result.bfe_sanction == Decimal("5057.80")


def test_vehicle_lnf_2027_above_reference_mass() -> None:
    # target = 153.9 + 0.1064 * (2300 - 2116) = 173.4776 → excess 26.5224 → 26.5
    result = Bfe2025VehicleCalculator(LNF_2027).calculate(_vehicle(200, 2300))
    assert result.target_emission == Decimal("173.4776")
    assert result.excess_emission == Decimal("26.5")


def test_vehicle_below_a_tenth_gram_is_not_sanctioned() -> None:
    # target = 93.6 - 0.0144 * (1815 - 1819) = 93.6576; 93.75 → 0.0924 g → 0.0
    vehicle = VehicleInput(Decimal("93.75"), 1815, Decimal(0))
    result = Bfe2025VehicleCalculator(PW_2027).calculate(vehicle)
    assert result.has_excess is False
    assert result.bfe_sanction == Decimal(0)


@pytest.mark.parametrize(
    ("params", "entries", "target", "mco2", "excess", "total"),
    [
        (PW_2027, PW_FLEET, "96.482", "99.214", "2.7", "31293"),
        (LNF_2027, LNF_FLEET, "155.035", "163.538", "8.5", "60562.5"),
    ],
    ids=["PW", "LNF"],
)
def test_fleet_2027_both_paths(
    params: YearParams,
    entries: list[tuple[int, int, int, int]],
    target: str,
    mco2: str,
    excess: str,
    total: str,
) -> None:
    result = Bfe2025PoolCalculator(params).calculate(_fleet(entries), RED_ST)
    assert result.target == Decimal(target)
    assert result.mco2 == Decimal(mco2)
    assert result.excess == Decimal(excess)
    assert result.total_sanction == Decimal(total)

    acc = FleetAccumulator(params)
    acc.add(
        WeightedVehicleGroup(Decimal(co2), w, n, Decimal(ei)) for co2, w, ei, n in entries
    )
    assert acc.bfe_result(RED_ST) == result


def test_registry_dispatches_2026_and_2027_side_by_side() -> None:
    pw_2026 = replace(PW_2027, year=2026, mt2=Decimal("1777"), formula_generation="2026")
    service = BfeCalculationService(build_registry([pw_2026, PW_2027]))
    args = {"co2_emission": Decimal(150), "tatsaechliche_masse": 1600}
    assert service.calculate_vehicle("PW", 2026, **args).excess_emission == Decimal("53.85")
    assert service.calculate_vehicle("PW", 2027, **args).excess_emission == Decimal("53.2")
