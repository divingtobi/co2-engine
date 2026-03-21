"""Calculator protocol interfaces for the BFE CO2 engine."""

from decimal import Decimal
from typing import Protocol, runtime_checkable

from co2_engine.types import BfePoolResult, BfeVehicleResult, VehicleInput


@runtime_checkable
class BfeVehicleCalculator(Protocol):
    """Strategy for per-vehicle BFE target and sanction calculation."""

    def calculate(self, vehicle: VehicleInput) -> BfeVehicleResult: ...


@runtime_checkable
class BfePoolCalculator(Protocol):
    """Strategy for pool-level BFE fleet formula (Steps A/B/C)."""

    def calculate(
        self,
        vehicles: list[VehicleInput],
        red_st: Decimal = Decimal(0),
    ) -> BfePoolResult: ...
