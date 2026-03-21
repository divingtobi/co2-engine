"""YearParams — immutable BFE formula parameters for one vehicle type + year."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class YearParams:
    """All BFE formula parameters for one (vehicle_type, year) combination.

    Loaded from a database at startup by the consuming application, then
    passed to calculators as a value object — no ORM dependency.

    LNF has two slopes: z_below (avg_weight <= mt2) and z_above (avg_weight > mt2).
    PW has a single slope: store the same value in both z_below and z_above.
    """

    vehicle_type: str       # "PW" | "LNF"
    year: int
    base_target: Decimal    # g/km — 93.6 PW / 153.9 LNF for 2026
    mt2: Decimal            # reference mass kg — 1777 PW / 2130 LNF for 2026
    z_below: Decimal        # slope when avg_weight <= mt2
    z_above: Decimal        # slope when avg_weight > mt2
    zlev_threshold: Decimal  # 0.24 PW / 0.09 LNF
    zlev_weight_factor: Decimal  # 0.7 PW / 1.0 LNF
    zlev_max_reduction: Decimal  # 0.06 both
    sanction_rate: Decimal  # CHF per g/km per vehicle
    formula_generation: str = "2026"  # Calculator class family — dispatched in service.py
