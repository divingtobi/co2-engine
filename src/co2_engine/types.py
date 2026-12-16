"""Data transfer objects for BFE CO2 calculation results."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class VehicleInput:
    """Minimal inputs needed for a BFE per-vehicle or pool calculation."""

    co2_emission: Decimal       # g/km (COC 49)
    tatsaechliche_masse: int    # kg (COC 13.2)
    einsparungen_wltp: Decimal  # eco-innovation reduction (0 if none)


@dataclass(frozen=True)
class WeightedVehicleGroup:
    """A group of ``count`` identical vehicles — e.g. one pivot row of
    aggregated registration statistics.

    Feeding groups into ``FleetAccumulator`` (or ``calculate_weighted``)
    yields results bit-for-bit identical to expanding the group into
    ``count`` copies of a ``VehicleInput`` — Decimal × int is exact.
    """

    co2_emission: Decimal        # g/km
    tatsaechliche_masse: int     # kg
    count: int                   # number of identical vehicles (>= 0)
    einsparungen_wltp: Decimal = Decimal(0)

    def __post_init__(self) -> None:
        if self.count < 0:
            raise ValueError("count darf nicht negativ sein.")


@dataclass(frozen=True)
class BfeVehicleResult:
    """Per-vehicle BFE compliance result.

    Commercial pricing (CHF dealer price) is NOT included — the consuming
    application owns that logic.
    """

    target_emission: Decimal    # individual CO2 target g/km
    excess_emission: Decimal    # max(0, corrected_co2 - target), rounded down per generation
    has_excess: bool
    bfe_sanction: Decimal       # excess * sanction_rate CHF


@dataclass(frozen=True)
class BfePoolResult:
    """Pool-level BFE compliance result (Steps A/B/C)."""

    n: int                          # number of vehicles
    avg_weight: Decimal             # Step A intermediate
    target: Decimal                 # Step A — fleet CO2 target g/km
    mco2: Decimal                   # Step B — fleet average CO2 g/km
    excess: Decimal                 # Step C — floored excess g/km
    sanction_per_vehicle: Decimal   # CHF per vehicle
    total_sanction: Decimal         # CHF total
    zlev_reduction: Decimal         # informational — ZLEV correction applied


@dataclass(frozen=True)
class SimpleFleetResult:
    """Simple fleet-average CO2 result (no ZLEV correction).

    Matches co2lib's ``sanctions()`` approach: fleet-average weight → target,
    fleet-average CO2 → excess. Excess is floored to 1 decimal place.
    """

    n: int                  # number of vehicles
    avg_weight: Decimal     # fleet-average weight in kg
    target: Decimal         # fleet CO2 target g/km (rounded to 3dp)
    avg_co2: Decimal        # fleet-average CO2 g/km
    excess: Decimal         # excess per car g/km (floored to 1dp)
    excess_total: Decimal   # excess * n (total fleet excess in g/km·vehicles)
