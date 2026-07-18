"""ib-co2-engine — BFE CO2 sanction calculation engine.

Pure Python, zero dependencies. Provides per-vehicle and pool-level
BFE compliance calculations following the Swiss CO2 ordinance.

Usage::

    from co2_engine import (
        BfeCalculationService, build_registry,
        VehicleInput, BfeVehicleResult, BfePoolResult,
        YearParams,
    )

    registry = build_registry(params_list)
    bfe = BfeCalculationService(registry)
    result = bfe.calculate_vehicle("PW", 2026, co2_emission=..., ...)
"""

from co2_engine.accumulator import FleetAccumulator
from co2_engine.params import YearParams
from co2_engine.pool_calculator import Bfe2025PoolCalculator
from co2_engine.registry import CalculatorPair, CalculatorRegistry
from co2_engine.service import (
    FORMULA_CLASSES,
    BfeCalculationService,
    build_registry,
)
from co2_engine.simple_calculator import SimpleFleetCalculator
from co2_engine.types import (
    BfePoolResult,
    BfeVehicleResult,
    SimpleFleetResult,
    VehicleInput,
    WeightedVehicleGroup,
)
from co2_engine.vehicle_calculator import Bfe2025VehicleCalculator

__all__ = [
    "BfeCalculationService",
    "BfePoolResult",
    "BfeVehicleResult",
    "Bfe2025PoolCalculator",
    "Bfe2025VehicleCalculator",
    "CalculatorPair",
    "CalculatorRegistry",
    "FORMULA_CLASSES",
    "FleetAccumulator",
    "SimpleFleetCalculator",
    "SimpleFleetResult",
    "VehicleInput",
    "WeightedVehicleGroup",
    "YearParams",
    "build_registry",
]
