"""Incremental weighted fleet aggregation — O(groups) add, O(1) result.

Aggregated registration data (pivot rows carrying a vehicle count) can be
fed directly into ``FleetAccumulator`` instead of being expanded into one
``VehicleInput`` per physical vehicle. Because every fleet formula is a sum
over vehicles and Decimal × int is exact, the results are bit-for-bit
identical to running ``SimpleFleetCalculator`` / ``Bfe2025PoolCalculator``
on the count-expanded list — enforced by the parity tests in
``tests/test_accumulator.py``.

The accumulator is stateful on purpose: cumulative time series (e.g. a
monthly chart over a growing year-to-date fleet) call ``add()`` per period
and read a result per period, turning O(periods × fleet) recomputation into
a single pass over the groups.
"""

from collections.abc import Iterable
from decimal import Decimal

from co2_engine.math import (
    calc_fleet_target,
    calc_mco2,
    calc_zlev_from_sum,
    calc_zlev_vehicle_weight,
    floor_excess,
)
from co2_engine.params import YearParams
from co2_engine.types import BfePoolResult, SimpleFleetResult, WeightedVehicleGroup


class FleetAccumulator:
    """Running weighted sums over vehicle groups with O(1) result reads.

    ``simple_result()`` / ``bfe_result()`` intentionally replicate the
    formula and rounding steps of ``SimpleFleetCalculator.calculate`` and
    ``Bfe2025PoolCalculator.calculate`` verbatim (including the
    truncation-toward-zero of the simple excess). If a future formula
    generation changes the calculators, both paths must be updated — the
    parity tests are the drift guard.
    """

    def __init__(self, params: YearParams) -> None:
        self._params = params
        self._n = 0
        self._weight_sum = Decimal(0)
        self._co2_sum = Decimal(0)
        self._corrected_co2_sum = Decimal(0)
        self._zlev_weighted_sum = Decimal(0)

    @property
    def n(self) -> int:
        """Total number of vehicles added so far."""
        return self._n

    def add(self, groups: Iterable[WeightedVehicleGroup]) -> None:
        """Fold vehicle groups into the running sums."""
        for g in groups:
            count_d = Decimal(g.count)
            self._n += g.count
            self._weight_sum += Decimal(g.tatsaechliche_masse) * count_d
            self._co2_sum += g.co2_emission * count_d
            self._corrected_co2_sum += (g.co2_emission - g.einsparungen_wltp) * count_d
            self._zlev_weighted_sum += count_d * calc_zlev_vehicle_weight(
                g.co2_emission, self._params
            )

    def simple_result(self) -> SimpleFleetResult:
        """Fleet-average result without ZLEV — mirrors ``SimpleFleetCalculator``.

        Pure read: does not mutate state, so it can be called once per
        period while continuing to ``add()``.
        """
        n = self._n
        if n == 0:
            raise ValueError("Fleet muss mindestens ein Fahrzeug enthalten.")

        n_d = Decimal(n)
        avg_weight = self._weight_sum / n_d
        target = calc_fleet_target(avg_weight, self._params)
        avg_co2 = self._co2_sum / n_d

        raw_excess = avg_co2 - target
        excess = Decimal(int(raw_excess * 10)) / Decimal(10)
        excess_total = excess * n_d

        return SimpleFleetResult(
            n=n,
            avg_weight=avg_weight.quantize(Decimal("0.001")),
            target=target,
            avg_co2=avg_co2.quantize(Decimal("0.001")),
            excess=excess,
            excess_total=excess_total,
        )

    def bfe_result(self, red_st: Decimal = Decimal(0)) -> BfePoolResult:
        """BFE Steps A/B/C result — mirrors ``Bfe2025PoolCalculator``.

        Pure read: does not mutate state, so it can be called once per
        period while continuing to ``add()``.
        """
        n = self._n
        if n == 0:
            raise ValueError("Pool muss mindestens ein Fahrzeug enthalten.")

        avg_weight = self._weight_sum / Decimal(n)
        target = calc_fleet_target(avg_weight, self._params)

        zlev = calc_zlev_from_sum(self._zlev_weighted_sum, self._params, n)
        mco2 = calc_mco2(self._corrected_co2_sum, zlev, red_st, n)

        excess = floor_excess(max(Decimal(0), mco2 - target), self._params)
        sanction_per_vehicle = excess * self._params.sanction_rate
        total_sanction = sanction_per_vehicle * Decimal(n)

        return BfePoolResult(
            n=n,
            avg_weight=avg_weight.quantize(Decimal("0.001")),
            target=target,
            mco2=mco2,
            excess=excess,
            sanction_per_vehicle=sanction_per_vehicle,
            total_sanction=total_sanction,
            zlev_reduction=zlev,
        )
