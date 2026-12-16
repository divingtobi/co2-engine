"""Pure BFE formula functions — no I/O, no ORM.

All values are Decimal for exact decimal arithmetic.
Rounding rules follow the BFE PDF specification:
  - fleet target and MCO2: round to 3 decimal places
  - excess: round down (ROUND_DOWN) to the step of the formula generation —
    0.01 g up to reference year 2026, 0.1 g from 2027

Source: CO2-Verordnung Anhang 4a / BFE Berechnungsbeispiele 2026;
AS 2026 760 (Art. 30 Abs. 2 Bst. a) for generation 2027.
"""

from decimal import Decimal, ROUND_DOWN

from co2_engine.params import YearParams


# Excess rounding step per formula generation (Art. 30 Abs. 2 Bst. a; Art. 35
# Abs. 2 applies it to single vehicles of small importers as well).
EXCESS_STEPS: dict[str, Decimal] = {
    "2025": Decimal("0.01"),
    "2026": Decimal("0.01"),
    "2027": Decimal("0.1"),
}


def floor_excess(value: Decimal, params: YearParams) -> Decimal:
    """Round an excess down to the step of the params' formula generation.

    Raises:
        ValueError: if the generation has no known rounding step — a silent
            default would produce a wrong sanction.
    """
    step = EXCESS_STEPS.get(params.formula_generation)
    if step is None:
        raise ValueError(
            f"No excess rounding step for formula_generation "
            f"{params.formula_generation!r}. Known: {sorted(EXCESS_STEPS)}"
        )
    return value.quantize(step, rounding=ROUND_DOWN)


def floor_2dp(value: Decimal) -> Decimal:
    """Floor to 2 decimal places (BFE sanction rounding rule: abrunden)."""
    return value.quantize(Decimal("0.01"), rounding=ROUND_DOWN)


def calc_individual_target(weight: int, params: YearParams) -> Decimal:
    """BFE per-vehicle CO2 target.

    z = z_above if weight > mt2 else z_below
    target = base_target + z * (weight - mt2)

    Same slope selection as ``calc_fleet_target``, applied to the vehicle's
    own mass. Only LNF has distinct slopes; PW stores the same value in both.
    Result is not rounded — callers may round if needed, but for excess
    calculation unrounded is correct.
    """
    z = params.z_above if weight > params.mt2 else params.z_below
    return params.base_target + z * (Decimal(weight) - params.mt2)


def calc_fleet_target(avg_weight: Decimal, params: YearParams) -> Decimal:
    """Step A — fleet CO2 target, rounded to 3 decimal places.

    z = z_above if avg_weight > mt2 else z_below
    target = round(base_target + z * (avg_weight - mt2), 3)
    """
    z = params.z_above if avg_weight > params.mt2 else params.z_below
    raw = params.base_target + z * (avg_weight - params.mt2)
    return raw.quantize(Decimal("0.001"))


def calc_zlev_vehicle_weight(co2: Decimal, params: YearParams) -> Decimal:
    """Per-vehicle ZLEV weight: max(0, 1 - co2 * zlev_weight_factor / 50)."""
    return max(
        Decimal(0),
        Decimal(1) - co2 * params.zlev_weight_factor / Decimal(50),
    )


def calc_zlev_from_sum(weighted_sum: Decimal, params: YearParams, n: int) -> Decimal:
    """ZLEV correction factor from a precomputed weighted sum.

    Args:
        weighted_sum: sum of count_i * calc_zlev_vehicle_weight(co2_i)
        params: year parameters with zlev_threshold, zlev_max_reduction
        n: total number of vehicles

    Returns:
        ZLEV as a fraction (e.g. 0.0393 for 3.93%)
    """
    zlev_share = weighted_sum / Decimal(n)
    raw = zlev_share - params.zlev_threshold
    return max(Decimal(0), min(params.zlev_max_reduction, raw))


def calc_zlev(
    vehicles: list[tuple[Decimal, int]],
    params: YearParams,
    n: int,
) -> Decimal:
    """Step B partial — ZLEV correction factor.

    Args:
        vehicles: list of (co2_emission, count) pairs
        params: year parameters with zlev_threshold, zlev_weight_factor, zlev_max_reduction
        n: total number of vehicles

    Returns:
        ZLEV as a fraction (e.g. 0.0393 for 3.93%)

    Formula:
        zlev_weight_i = max(0, 1 - co2_i * zlev_weight_factor / 50)
        zlev_share = sum(count_i * zlev_weight_i) / n
        zlev = max(0, min(zlev_max_reduction, zlev_share - zlev_threshold))
    """
    weighted_sum = sum(
        Decimal(count) * calc_zlev_vehicle_weight(co2, params) for co2, count in vehicles
    )
    return calc_zlev_from_sum(weighted_sum, params, n)


def calc_mco2(
    corrected_co2_sum: Decimal,
    zlev: Decimal,
    red_st: Decimal,
    n: int,
) -> Decimal:
    """Step B — fleet average CO2 (MCO2), rounded to 3 decimal places.

    MCO2 = round((1 - zlev) * sum(corrected_co2_i) / n - RedST / n, 3)

    Args:
        corrected_co2_sum: sum of (co2_i - ei_reduction_i) for all vehicles
        zlev: ZLEV correction factor from calc_zlev()
        red_st: RedST synthetic fuel credit in g CO2/km (pool-level total)
        n: number of vehicles
    """
    n_d = Decimal(n)
    raw = (Decimal(1) - zlev) * corrected_co2_sum / n_d - red_st / n_d
    return raw.quantize(Decimal("0.001"))
