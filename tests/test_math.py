"""Unit tests for CO2 engine pure math functions.

All values verified against the official BFE PDFs:
  - 12404-2025.12.03_Berechnungsbeispiel_PW_GI_2026_de.pdf
  - 12405-2025.12.03_Berechnungsbeispiel_LNF_GI_2026_de.pdf
"""

from decimal import Decimal

import pytest

from co2_engine.math import (
    calc_fleet_target,
    calc_individual_target,
    calc_mco2,
    calc_zlev,
    calc_zlev_from_sum,
    calc_zlev_vehicle_weight,
    floor_2dp,
)
from co2_engine.params import YearParams


@pytest.fixture
def pw_2026() -> YearParams:
    return YearParams(
        vehicle_type="PW",
        year=2026,
        base_target=Decimal("93.6"),
        mt2=Decimal("1777"),
        z_below=Decimal("-0.0144"),
        z_above=Decimal("-0.0144"),
        zlev_threshold=Decimal("0.24"),
        zlev_weight_factor=Decimal("0.7"),
        zlev_max_reduction=Decimal("0.06"),
        sanction_rate=Decimal("95"),
    )


@pytest.fixture
def lnf_2026() -> YearParams:
    return YearParams(
        vehicle_type="LNF",
        year=2026,
        base_target=Decimal("153.9"),
        mt2=Decimal("2130"),
        z_below=Decimal("0.0848"),
        z_above=Decimal("0.1064"),
        zlev_threshold=Decimal("0.09"),
        zlev_weight_factor=Decimal("1.0"),
        zlev_max_reduction=Decimal("0.06"),
        sanction_rate=Decimal("95"),
    )


# ── floor_2dp ────────────────────────────────────────────────────────────────

def test_floor_2dp_truncates_not_rounds():
    assert floor_2dp(Decimal("2.309")) == Decimal("2.30")


def test_floor_2dp_exact():
    assert floor_2dp(Decimal("2.30")) == Decimal("2.30")


def test_floor_2dp_zero():
    assert floor_2dp(Decimal("0.001")) == Decimal("0.00")


def test_floor_2dp_negative():
    assert floor_2dp(Decimal("-1.5")) == Decimal("-1.50")


# ── calc_individual_target ────────────────────────────────────────────────────

def test_individual_target_pw_above_mt2(pw_2026):
    # weight=1900 → target = 93.6 + (-0.0144) * (1900 - 1777) = 91.8288
    result = calc_individual_target(1900, pw_2026)
    assert result == Decimal("91.8288")


def test_individual_target_pw_at_mt2(pw_2026):
    result = calc_individual_target(1777, pw_2026)
    assert result == Decimal("93.6")


def test_individual_target_pw_below_mt2(pw_2026):
    # weight=1300 → target = 93.6 + (-0.0144) * (1300 - 1777) = 100.4688
    result = calc_individual_target(1300, pw_2026)
    assert result == Decimal("100.4688")


def test_individual_target_lnf_above_mt2_uses_z_above(lnf_2026):
    # weight=2300 > mt2 → target = 153.9 + 0.1064 * (2300 - 2130) = 171.988
    result = calc_individual_target(2300, lnf_2026)
    assert result == Decimal("171.9880")


def test_individual_target_lnf_at_mt2(lnf_2026):
    result = calc_individual_target(2130, lnf_2026)
    assert result == Decimal("153.9")


def test_individual_target_lnf_below_mt2_uses_z_below(lnf_2026):
    # weight=2000 ≤ mt2 → target = 153.9 + 0.0848 * (2000 - 2130) = 142.876
    result = calc_individual_target(2000, lnf_2026)
    assert result == Decimal("142.8760")


# ── calc_fleet_target — PW ────────────────────────────────────────────────────

def test_fleet_target_pw_pdf_example(pw_2026):
    """BFE PDF example: avg_weight=1618.852 → target=95.877"""
    avg = Decimal("1618.852")
    result = calc_fleet_target(avg, pw_2026)
    assert result == Decimal("95.877")


def test_fleet_target_pw_rounds_3dp(pw_2026):
    result = calc_fleet_target(Decimal("1800"), pw_2026)
    assert result == Decimal("93.269")


# ── calc_fleet_target — LNF ────────────────────────────────────────────────────

def test_fleet_target_lnf_pdf_example(lnf_2026):
    """BFE LNF PDF: avg_weight=2126.667 ≤ mt2=2130 → z=0.0848, target=153.617"""
    avg = Decimal("159500") / Decimal("75")
    result = calc_fleet_target(avg, lnf_2026)
    assert result == Decimal("153.617")


def test_fleet_target_lnf_above_mt2(lnf_2026):
    result = calc_fleet_target(Decimal("2200"), lnf_2026)
    assert result == Decimal("161.348")


def test_fleet_target_lnf_below_mt2_uses_z_below(lnf_2026):
    result = calc_fleet_target(Decimal("2000"), lnf_2026)
    assert result == Decimal("142.876")


# ── calc_zlev ────────────────────────────────────────────────────────────────

def test_zlev_pw_pdf_example(pw_2026):
    """BFE PW PDF: ZLEV = 27.93% - 24% = 3.93% = 0.0393"""
    vehicles = [
        (Decimal("61"), 6),
        (Decimal("220"), 20),
        (Decimal("130"), 60),
        (Decimal("0"), 26),
        (Decimal("20"), 10),
    ]
    result = calc_zlev(vehicles, pw_2026, 122)
    assert abs(result - Decimal("0.0393")) < Decimal("0.0001")


def test_zlev_below_threshold_returns_zero(pw_2026):
    vehicles = [(Decimal("200"), 10), (Decimal("180"), 5)]
    result = calc_zlev(vehicles, pw_2026, 15)
    assert result == Decimal("0")


def test_zlev_capped_at_max_reduction(pw_2026):
    vehicles = [(Decimal("0"), 100)]
    result = calc_zlev(vehicles, pw_2026, 100)
    assert result == Decimal("0.06")


def test_calc_zlev_from_sum_matches_calc_zlev(pw_2026):
    """The split helpers must reproduce calc_zlev exactly."""
    vehicles = [
        (Decimal("61"), 6),
        (Decimal("220"), 20),
        (Decimal("130"), 60),
        (Decimal("0"), 26),
        (Decimal("20"), 10),
    ]
    weighted_sum = sum(
        Decimal(count) * calc_zlev_vehicle_weight(co2, pw_2026) for co2, count in vehicles
    )
    assert calc_zlev_from_sum(weighted_sum, pw_2026, 122) == calc_zlev(vehicles, pw_2026, 122)


def test_zlev_lnf_pdf_example(lnf_2026):
    """BFE LNF PDF: ZLEV = 14.67% - 9% = 5.67% = 0.0567"""
    vehicles = [
        (Decimal("40"), 5),
        (Decimal("170"), 15),
        (Decimal("230"), 45),
        (Decimal("0"), 10),
    ]
    result = calc_zlev(vehicles, lnf_2026, 75)
    assert abs(result - Decimal("0.0567")) < Decimal("0.0001")


# ── calc_mco2 ────────────────────────────────────────────────────────────────

def test_mco2_pw_pdf_example():
    result = calc_mco2(
        corrected_co2_sum=Decimal("12626"),
        zlev=Decimal("0.0393"),
        red_st=Decimal("151.8"),
        n=122,
    )
    assert result == Decimal("98.180")


def test_mco2_lnf_pdf_example():
    result = calc_mco2(
        corrected_co2_sum=Decimal("13025"),
        zlev=Decimal("0.0567"),
        red_st=Decimal("151.8"),
        n=75,
    )
    assert result == Decimal("161.796")


def test_mco2_no_corrections():
    result = calc_mco2(
        corrected_co2_sum=Decimal("1000"),
        zlev=Decimal("0"),
        red_st=Decimal("0"),
        n=10,
    )
    assert result == Decimal("100.000")
