"""BfeCalculationService — facade over the calculator registry.

This module provides the pure calculation service and registry builder.
Database loading and singleton management are the responsibility of the
consuming application (CP2, BD2, etc.).

Usage::

    from co2_engine import BfeCalculationService, build_registry

    # Build registry from your application's params source:
    registry = build_registry(params_list)
    bfe = BfeCalculationService(registry)

    # Per-vehicle BFE calculation:
    result = bfe.calculate_vehicle("PW", 2026, co2_emission=Decimal("130"), ...)

    # Pool-level fleet compliance:
    pool_result = bfe.calculate_pool("PW", 2026, vehicles=[...])
"""

from __future__ import annotations

import logging
from decimal import Decimal

from co2_engine.params import YearParams
from co2_engine.pool_calculator import Bfe2025PoolCalculator
from co2_engine.registry import CalculatorRegistry
from co2_engine.types import BfePoolResult, BfeVehicleResult, VehicleInput
from co2_engine.vehicle_calculator import Bfe2025VehicleCalculator

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Service facade
# ---------------------------------------------------------------------------

class BfeCalculationService:
    """High-level facade: load calculator via registry, run BFE formula."""

    def __init__(self, registry: CalculatorRegistry) -> None:
        self._registry = registry

    def calculate_vehicle(
        self,
        vehicle_type: str,
        year: int,
        co2_emission: Decimal,
        tatsaechliche_masse: int,
        einsparungen_wltp: Decimal = Decimal(0),
    ) -> BfeVehicleResult:
        """Calculate BFE target, excess, and sanction for a single vehicle."""
        pair = self._registry.get(vehicle_type, year)
        vehicle = VehicleInput(
            co2_emission=co2_emission,
            tatsaechliche_masse=tatsaechliche_masse,
            einsparungen_wltp=einsparungen_wltp,
        )
        return pair.vehicle.calculate(vehicle)

    def calculate_pool(
        self,
        vehicle_type: str,
        year: int,
        vehicles: list[VehicleInput],
        red_st: Decimal = Decimal(0),
    ) -> BfePoolResult:
        """Calculate pool-level fleet CO2 compliance (Steps A/B/C)."""
        pair = self._registry.get(vehicle_type, year)
        return pair.pool.calculate(vehicles, red_st)


# ---------------------------------------------------------------------------
# Registry builder
# ---------------------------------------------------------------------------

# Maps formula_generation string -> (VehicleCalculator class, PoolCalculator class).
# Add new entries here when a new regulatory formula period is introduced.
FORMULA_CLASSES: dict[
    str,
    tuple[type[Bfe2025VehicleCalculator], type[Bfe2025PoolCalculator]],
] = {
    "2026": (Bfe2025VehicleCalculator, Bfe2025PoolCalculator),
    # Same formula as 2026; only the excess rounding step differs (math.EXCESS_STEPS).
    "2027": (Bfe2025VehicleCalculator, Bfe2025PoolCalculator),
}


def build_registry(params_list: list[YearParams]) -> CalculatorRegistry:
    """Build a CalculatorRegistry from a list of YearParams.

    Formula generation is read from params.formula_generation and dispatched
    via FORMULA_CLASSES. PW and LNF may use different formula generations
    independently (e.g. PW stays on 2026 while LNF gets a new 2030 formula).
    """
    registry = CalculatorRegistry()
    for params in params_list:
        classes = FORMULA_CLASSES.get(params.formula_generation)
        if classes is None:
            logger.error(
                "Unknown formula_generation %r for %s %s — skipping.",
                params.formula_generation,
                params.vehicle_type,
                params.year,
            )
            continue
        vehicle_cls, pool_cls = classes
        registry.register(
            vehicle_type=params.vehicle_type,
            year=params.year,
            vehicle_calculator=vehicle_cls(params),
            pool_calculator=pool_cls(params),
        )
    return registry
