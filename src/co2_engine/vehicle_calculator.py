"""BFE per-vehicle CO2 calculator for formula generations 2026 and 2027."""

from decimal import Decimal

from co2_engine.math import calc_individual_target, floor_excess
from co2_engine.params import YearParams
from co2_engine.types import BfeVehicleResult, VehicleInput


class Bfe2025VehicleCalculator:
    """BFE per-vehicle compliance calculator for formula generations 2026 and 2027.

    The generations differ only in the excess rounding step (``floor_excess``).

    Works for both PW and LNF — the YearParams row distinguishes them.
    Same class handles future years as long as the formula structure is unchanged;
    only the params values differ.

    Register as ("PW", year) and ("LNF", year) in the CalculatorRegistry.
    """

    def __init__(self, params: YearParams) -> None:
        self._params = params

    def calculate(self, vehicle: VehicleInput) -> BfeVehicleResult:
        target = calc_individual_target(vehicle.tatsaechliche_masse, self._params)
        corrected = vehicle.co2_emission - vehicle.einsparungen_wltp
        excess_raw = max(Decimal(0), corrected - target)
        excess = floor_excess(excess_raw, self._params)
        sanction = excess * self._params.sanction_rate
        return BfeVehicleResult(
            target_emission=target,
            excess_emission=excess,
            has_excess=excess > Decimal(0),
            bfe_sanction=sanction,
        )
