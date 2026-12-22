import math
import pandas as pd
import pytest
from carbonwise.engine import (MEASURES, calculate, demo_ledger, detect_anomalies, evaluate_measures,
                               make_row, optimise_portfolio, summarise, validate_import, normalise_period, quick_wins, share_summary)
from carbonwise.factors import FACTORS


def test_basic_calculation():
    c = calculate(pd.DataFrame([make_row("2026-01", "grid_electricity", 1000, "Metered / invoice")]))
    assert c.emissions_kg.iloc[0] == pytest.approx(727.0)
    # uncertainty = sqrt(10^2 + 5^2)
    assert c.uncertainty_pct.iloc[0] == pytest.approx(math.sqrt(125))


def test_scope_assignment_from_library():
    assert make_row("2026-01", "diesel_dg", 10)["scope"] == "Scope 1"
    assert make_row("2026-01", "grid_electricity", 10)["scope"] == "Scope 2"
    assert make_row("2026-01", "road_freight", 10)["scope"] == "Scope 3"


@pytest.mark.parametrize("key,scope,unit,factor", [
    ("water_municipal", "Scope 3", "kL", 0.344), ("waste_landfill", "Scope 3", "kg", 0.58),
    ("air_domestic", "Scope 3", "passenger-km", 0.255), ("welding_co2", "Scope 1", "kg", 1.0),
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
    assert text == "Acme Works — Feb 2026: 1.5 tCO₂e, +100% MoM. Top source: Grid electricity (100%). DQ: 100/100."


def test_share_summary_skips_mom_across_a_gap():
    c = calculate(pd.DataFrame([make_row("2026-01", "lpg", 10), make_row("2026-03", "lpg", 10)]))
    assert "MoM" not in share_summary(c, "Acme", pd.DataFrame())
