"""CalculatorRegistry — maps (vehicle_type, year) to calculator instances."""

from dataclasses import dataclass

from co2_engine.protocols import BfePoolCalculator, BfeVehicleCalculator


@dataclass(frozen=True)
class CalculatorPair:
    """Holds a matched vehicle + pool calculator for one (vehicle_type, year)."""

    vehicle: BfeVehicleCalculator
    pool: BfePoolCalculator


class CalculatorRegistry:
    """Registry mapping (vehicle_type, year) -> CalculatorPair.

    New year = register() call in build_registry().
    New formula generation = new calculator class, new register() call.
    """

    def __init__(self) -> None:
        self._registry: dict[tuple[str, int], CalculatorPair] = {}

    def register(
        self,
        vehicle_type: str,
        year: int,
        vehicle_calculator: BfeVehicleCalculator,
        pool_calculator: BfePoolCalculator,
    ) -> None:
        """Register a calculator pair for a vehicle type + year."""
        key = (vehicle_type.upper(), year)
        self._registry[key] = CalculatorPair(
            vehicle=vehicle_calculator,
            pool=pool_calculator,
        )

    def get(self, vehicle_type: str, year: int) -> CalculatorPair:
        """Return the CalculatorPair for (vehicle_type, year).

        Raises:
            KeyError: if no calculator is registered for the given combination.
        """
        key = (vehicle_type.upper(), year)
        try:
            return self._registry[key]
        except KeyError:
            available = sorted(self._registry.keys())
            raise KeyError(
                f"No BFE calculator registered for vehicle_type={vehicle_type!r}, "
                f"year={year}. Available: {available}"
            ) from None

    def registered_keys(self) -> list[tuple[str, int]]:
        """Return a sorted list of all registered (vehicle_type, year) keys."""
        return sorted(self._registry.keys())
