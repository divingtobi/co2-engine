"""BFE pool-level CO2 calculator — Steps A/B/C — for formula generations 2026 and 2027."""

from collections.abc import Iterable
from decimal import Decimal

from co2_engine.accumulator import FleetAccumulator
from co2_engine.math import (
    calc_fleet_target,
    calc_mco2,
    calc_zlev,
    floor_excess,
)
from co2_engine.params import YearParams
from co2_engine.types import BfePoolResult, VehicleInput, WeightedVehicleGroup


class Bfe2025PoolCalculator:
    """BFE fleet formula (Steps A/B/C) for formula generations 2026 and 2027.

    The generations differ only in the excess rounding step (``floor_excess``).

    Works for both PW and LNF pools — the YearParams row distinguishes them.
    RedST (synthetic fuel credit) defaults to 0, which is correct for almost
    all pools. Pass a non-zero value only when a pool holds certified RedST credits.
    """

    def __init__(self, params: YearParams) -> None:
        self._params = params

    def calculate(
        self,
        vehicles: list[VehicleInput],
        red_st: Decimal = Decimal(0),
    ) -> BfePoolResult:
        n = len(vehicles)
        if n == 0:
            raise ValueError("Pool muss mindestens ein Fahrzeug enthalten.")

        # ── Step A: fleet CO2 target ──────────────────────────────────────
        avg_weight = sum(Decimal(v.tatsaechliche_masse) for v in vehicles) / Decimal(n)
        target = calc_fleet_target(avg_weight, self._params)

        # ── Step B: fleet average CO2 (MCO2) ─────────────────────────────
        corrected_co2_sum = sum(v.co2_emission - v.einsparungen_wltp for v in vehicles)

        zlev_inputs = [(v.co2_emission, 1) for v in vehicles]
        zlev = calc_zlev(zlev_inputs, self._params, n)

        mco2 = calc_mco2(corrected_co2_sum, zlev, red_st, n)

        # ── Step C: sanction ──────────────────────────────────────────────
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

    def calculate_weighted(
        self,
        groups: Iterable[WeightedVehicleGroup],
        red_st: Decimal = Decimal(0),
    ) -> BfePoolResult:
        """Weighted variant of :meth:`calculate` — identical results.

        Accepts vehicle groups (e.g. pivot rows with counts) instead of one
        ``VehicleInput`` per physical vehicle.
        """
        acc = FleetAccumulator(self._params)
        acc.add(groups)
        return acc.bfe_result(red_st)
