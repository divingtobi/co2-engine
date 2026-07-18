"""Simple fleet-average CO2 calculator — no ZLEV correction.

Matches the co2lib ``sanctions()`` approach used in the Streamlit KPI dashboard:
fleet-average weight → fleet target, fleet-average CO2 → excess.

This is a simplified view useful for market-wide analysis where the full BFE
Steps A/B/C (with ZLEV correction) are not needed or desired.
"""

from collections.abc import Iterable
from decimal import Decimal

from co2_engine.accumulator import FleetAccumulator
from co2_engine.math import calc_fleet_target
from co2_engine.params import YearParams
from co2_engine.types import SimpleFleetResult, VehicleInput, WeightedVehicleGroup


class SimpleFleetCalculator:
    """Simple fleet-average CO2 calculator.

    Unlike ``Bfe2025PoolCalculator``, this calculator does NOT apply ZLEV
    correction. It computes a straightforward fleet average and compares
    it to the fleet target.

    Excess is floored to 1 decimal place (matching co2lib convention).
    """

    def __init__(self, params: YearParams) -> None:
        self._params = params

    def calculate(self, vehicles: list[VehicleInput]) -> SimpleFleetResult:
        n = len(vehicles)
        if n == 0:
            raise ValueError("Fleet muss mindestens ein Fahrzeug enthalten.")

        n_d = Decimal(n)

        # Fleet-average weight
        avg_weight = sum(Decimal(v.tatsaechliche_masse) for v in vehicles) / n_d

        # Fleet target (same Step A formula as BFE, rounded to 3dp)
        target = calc_fleet_target(avg_weight, self._params)

        # Fleet-average CO2 (no ZLEV correction, no gas correction)
        avg_co2 = sum(v.co2_emission for v in vehicles) / n_d

        # Excess per car — floored to 1 decimal place (co2lib convention)
        raw_excess = avg_co2 - target
        excess = Decimal(int(raw_excess * 10)) / Decimal(10)

        # Total excess
        excess_total = excess * n_d

        return SimpleFleetResult(
            n=n,
            avg_weight=avg_weight.quantize(Decimal("0.001")),
            target=target,
            avg_co2=avg_co2.quantize(Decimal("0.001")),
            excess=excess,
            excess_total=excess_total,
        )

    def calculate_weighted(self, groups: Iterable[WeightedVehicleGroup]) -> SimpleFleetResult:
        """Weighted variant of :meth:`calculate` — identical results.

        Accepts vehicle groups (e.g. pivot rows with counts) instead of one
        ``VehicleInput`` per physical vehicle.
        """
        acc = FleetAccumulator(self._params)
        acc.add(groups)
        return acc.simple_result()
