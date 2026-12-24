import math

import pandas as pd
import pytest

from carbonwise.engine import (
    CUSTOM_FACTOR_UNCERTAINTY,
    MEASURES,
    calculate,
    demo_ledger,
    detect_anomalies,
    empty_ledger,
    evaluate_measures,
    generate_insights,
    intensity_metrics,
    make_row,
    narrative,
    normalise_period,
    optimise_portfolio,
    summarise,
    validate_import,
)
from carbonwise.factors import DATA_QUALITY


def test_empty_ledger_calculation_and_summary():
    calc = calculate(empty_ledger())
    assert calc.empty
    for col in ("emissions_kg", "uncertainty_pct", "uncertainty_kg", "dq_score"):
        assert col in calc.columns
    s = summarise(calc)
    assert s.total_t == 0
    assert s.low_t == 0
    assert s.high_t == 0
    assert s.dq_index == 0
    assert s.latest_period is None
    assert narrative(s, "Empty Co", {}) == "No activity data yet."


def test_custom_factor_uncertainty():
    row = make_row(
        "2026-01",
        "custom",
        100,
        "Metered / invoice",
        activity="Biomass",
        scope="Scope 1",
        unit="kg",
        factor=0.5,
    )
    calc = calculate(pd.DataFrame([row]))
    assert calc.emissions_kg.iloc[0] == pytest.approx(50.0)
    expected_unc = math.sqrt(CUSTOM_FACTOR_UNCERTAINTY**2 + DATA_QUALITY["Metered / invoice"]["uncertainty_pct"]**2)
    assert calc.uncertainty_pct.iloc[0] == pytest.approx(expected_unc)


def test_intensity_metrics_and_narrative():
    s = summarise(calculate(demo_ledger()))
    metrics = intensity_metrics(s, annual_revenue_lakh=650.0, monthly_units=42000.0)
    assert metrics["per_lakh"] == pytest.approx(s.annualised_t * 1000 / 650.0)
    assert metrics["per_unit"] == pytest.approx(s.total_kg / s.months / 42000.0)

    text = narrative(s, "Acme Works", metrics)
    assert "Acme Works" in text
    assert "kg CO₂e per ₹ lakh" in text
    assert "Data-quality index" in text

    assert intensity_metrics(s, 0.0, 0.0) == {}


def test_generate_insights_rules():
    rows = [
        make_row("2026-01", "grid_electricity", 10000, "Estimated"),
        make_row("2026-02", "grid_electricity", 15000, "Estimated"),
        make_row("2026-02", "diesel_dg", 1000, "Metered / invoice"),
        make_row("2026-02", "r410a", 1.0, "Metered / invoice"),
    ]
    calc = calculate(pd.DataFrame(rows))
    s = summarise(calc)
    anoms = detect_anomalies(calc)
    insights = generate_insights(calc, s, anoms)
    rules = {i["rule"] for i in insights}
    assert "Top source ≥ 40% of total" in rules
    assert "Grid electricity ≥ 35% of total" in rules
    assert "DG diesel ≥ 8% of total" in rules
    assert "Any refrigerant top-up recorded" in rules
    assert "Fewer than 2 Scope 3 sources recorded" in rules
    assert "Estimated + proxy rows ≥ 25% of emissions" in rules
    assert "Month-on-month change ≥ 10%" in rules


def test_optimise_portfolio_npv_and_zero_budget():
    s = summarise(calculate(demo_ledger()))
    ev = evaluate_measures(MEASURES, s.annual_qty, {}, 0.10)
    empty_port = optimise_portfolio(ev, s.annual_qty, 0.0, "npv")
    assert empty_port["selected"] == []
    assert empty_port["capex"] == 0.0

    npv_port = optimise_portfolio(ev, s.annual_qty, 500_000.0, "npv", max_payback=3.0)
    assert npv_port["capex"] <= 500_000.0
    assert npv_port["npv"] > 0


def test_validate_import_missing_required_columns():
    clean, problems = validate_import(pd.DataFrame([{"activity": "Electricity", "unit": "kWh"}]))
    assert clean.empty
    assert len(problems) == 1
    assert "period" in problems[0] and "quantity" in problems[0]


def test_normalise_period_edge_cases():
    assert normalise_period(None) is None
    assert normalise_period(float("nan")) is None
    assert normalise_period("2026-07-15") == "2026-07"
