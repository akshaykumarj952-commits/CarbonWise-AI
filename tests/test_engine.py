import math
import pandas as pd
import pytest
from carbonwise.engine import (MEASURES, calculate, demo_ledger, detect_anomalies, evaluate_measures,
                               make_row, optimise_portfolio, summarise, validate_import, normalise_period, quick_wins, share_summary)
from carbonwise.factors import FACTORS


def test_basic_calculation():
    c = calculate(pd.DataFrame([make_row("2026-01", "grid_electricity", 1000, "Metered / invoice")]))
    assert c.emissions_kg.iloc[0] == pytest.approx(675.0)
    # uncertainty = sqrt(10^2 + 5^2)
    assert c.uncertainty_pct.iloc[0] == pytest.approx(math.sqrt(125))


def test_scope_assignment_from_library():
    assert make_row("2026-01", "diesel_dg", 10)["scope"] == "Scope 1"
    assert make_row("2026-01", "grid_electricity", 10)["scope"] == "Scope 2"
    assert make_row("2026-01", "road_freight", 10)["scope"] == "Scope 3"


@pytest.mark.parametrize("key,scope,unit,factor", [
    ("water_municipal", "Scope 3", "kL", 0.344), ("waste_landfill", "Scope 3", "kg", 0.58),
    ("air_domestic", "Scope 3", "passenger-km", 0.273), ("welding_co2", "Scope 1", "kg", 1.0),
])
def test_added_factors(key, scope, unit, factor):
    c = calculate(pd.DataFrame([make_row("2026-01", key, 100)]))
    assert (c.scope.iloc[0], c.unit.iloc[0]) == (scope, unit)
    assert c.emissions_kg.iloc[0] == pytest.approx(100 * factor)
    f = FACTORS[key]
    assert f.source and f.factor_uncertainty_pct > 0 and f.default_price_inr > 0


def test_annualisation_and_summary():
    s = summarise(calculate(demo_ledger()))
    assert s.months == 6
    assert s.annualised_t == pytest.approx(s.total_t * 2)
    assert s.low_t < s.total_t < s.high_t
    assert 0 < s.dq_index <= 100


def test_anomaly_detects_dg_spike():
    a = detect_anomalies(calculate(demo_ledger()))
    assert ((a.period == "2026-10") & a.activity.str.contains("DG")).any()


def test_period_parsing():
    assert normalise_period("2026/7") == "2026-07"
    assert normalise_period("Jul 2026") == "2026-07"
    assert normalise_period("garbage") is None


def test_import_validation():
    raw = pd.DataFrame([
        dict(period="2026-01", factor_key="grid_electricity", quantity=100, unit="kWh"),
        dict(period="2026-01", factor_key="grid_electricity", quantity=100, unit="litre"),   # wrong unit
        dict(period="bad", factor_key="lpg", quantity=1),
        dict(period="2026-01", activity="Alu", scope="3", quantity=5, unit="kg", factor=8.6),
        dict(period="2026-01", factor_key="lpg", quantity=-2),
    ])
    clean, problems = validate_import(raw)
    assert len(clean) == 2 and len(problems) == 3
    assert clean.iloc[1].scope == "Scope 3"


def test_measures_scale_with_data_and_portfolio_no_double_count():
    s = summarise(calculate(demo_ledger()))
    ev = evaluate_measures(MEASURES, s.annual_qty, {}, 0.10)
    led = ev.set_index("Measure").loc["LED lighting retrofit"]
    expected = s.annual_qty["grid_electricity"] * 0.06 * FACTORS["grid_electricity"].kg_co2e_per_unit / 1000
    assert led.Annual_CO2e_t == pytest.approx(expected)
    port = optimise_portfolio(ev, s.annual_qty, 1e6, "co2")
    standalone = ev.set_index("Measure").loc[port["selected"]].Annual_CO2e_t.sum()
    assert port["capex"] <= 1e6
    assert port["co2_t"] <= standalone + 1e-9


def test_measure_not_applicable_without_source():
    ev = evaluate_measures(MEASURES, {"grid_electricity": 1000}, {}, 0.1)
    assert not ev.set_index("Measure").loc["Refrigerant leak-check AMC"].Applicable


def test_import_blank_unit_cells_from_csv(tmp_path):
    p = tmp_path / "x.csv"
    p.write_text("period,factor_key,quantity,unit\n2026-01,lpg,5,\n")
    clean, problems = validate_import(pd.read_csv(p))
    assert len(clean) == 1 and not problems


def test_quick_wins_are_cheap_fast_and_sorted_by_money():
    s = summarise(calculate(demo_ledger()))
    w = quick_wins(evaluate_measures(MEASURES, s.annual_qty, {}, 0.10), s.annual_qty)
    assert 1 <= len(w) <= 2
    assert (w.Payback_years <= 2).all() and w.Capex_INR.sum() <= 100_000
    assert list(w.Annual_savings_INR) == sorted(w.Annual_savings_INR, reverse=True)
    none = quick_wins(evaluate_measures(MEASURES, {}, {}, 0.10), {})
    assert none.empty


def test_share_summary_latest_month():
    c = calculate(pd.DataFrame([make_row("2026-01", "grid_electricity", 1000, "Metered / invoice"),
                                make_row("2026-02", "grid_electricity", 2000, "Metered / invoice")]))
    text = share_summary(c, "Acme\nWorks", pd.DataFrame())
    assert text == "Acme Works — Feb 2026: 1.4 tCO₂e, +100% MoM. Top source: Grid electricity (100%). DQ: 100/100."


def test_share_summary_skips_mom_across_a_gap():
    c = calculate(pd.DataFrame([make_row("2026-01", "lpg", 10), make_row("2026-03", "lpg", 10)]))
    assert "MoM" not in share_summary(c, "Acme", pd.DataFrame())


@pytest.mark.parametrize("value,expected", [
    ("2026-07-05", "2026-07"), ("2026/12/01", "2026-12"), ("05-07-2026", "2026-07"),
    ("Jul-26", "2026-07"), ("Sept 2026", "2026-09"), ("7/2026", "2026-07"), ("2026-13", None),
])
def test_period_formats(value, expected):
    assert normalise_period(value) == expected


def test_factor_uncertainty_is_shared_between_months():
    c = calculate(pd.DataFrame([make_row(f"2026-0{m}", "grid_electricity", 1000, "Metered / invoice") for m in (1, 2)]))
    s = summarise(c)
    month = 1000 * FACTORS["grid_electricity"].kg_co2e_per_unit
    assert s.uncertainty_kg == pytest.approx(math.hypot(2 * month * 0.10, math.sqrt(2) * month * 0.05))


def test_no_month_on_month_across_a_gap():
    c = calculate(pd.DataFrame([make_row("2026-01", "lpg", 10), make_row("2026-03", "lpg", 20)]))
    assert summarise(c).mom_change_pct is None


def test_anomaly_found_when_other_months_are_identical():
    c = calculate(pd.DataFrame([make_row(f"2026-0{m}", "lpg", q) for m, q in enumerate([100, 100, 100, 500], 1)]))
    assert list(detect_anomalies(c).period) == ["2026-04"]


def test_solar_is_not_shrunk_by_efficiency_measures():
    qty = {"grid_electricity": 200_000.0}
    ev = evaluate_measures(MEASURES[MEASURES.Measure.isin(["LED lighting retrofit", "Rooftop solar 50 kWp"])], qty, {}, 0.10)
    port = optimise_portfolio(ev, qty, 1e7, "co2")
    cut_kwh = 200_000 * 0.06 + 70_000
    assert port["co2_t"] == pytest.approx(cut_kwh * FACTORS["grid_electricity"].kg_co2e_per_unit / 1000)
    assert port["savings"] == pytest.approx(cut_kwh * FACTORS["grid_electricity"].default_price_inr - 15_000)


def test_abatement_cost_is_levelised_and_npv_never_picks_a_loss():
    qty = {"r410a": 4.0}
    ev = evaluate_measures(MEASURES, qty, {}, 0.10)
    row = ev.set_index("Measure").loc["Refrigerant leak-check AMC"]
    assert row.Abatement_cost_INR_per_t == pytest.approx(-row.NPV_INR / (row.Annual_CO2e_t * row.Annuity))
    assert optimise_portfolio(ev, qty, 1e6, "npv")["selected"] == []
