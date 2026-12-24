import pandas as pd

from carbonwise.engine import (
    MEASURES,
    calculate,
    demo_ledger,
    detect_anomalies,
    evaluate_measures,
    generate_insights,
    intensity_metrics,
    narrative,
    optimise_portfolio,
    summarise,
)
from carbonwise.report import build_pdf


def test_build_pdf_with_demo_data():
    calc = calculate(demo_ledger())
    s = summarise(calc)
    anoms = detect_anomalies(calc)
    ins = generate_insights(calc, s, anoms)
    ranked = evaluate_measures(MEASURES, s.annual_qty, {}, 0.10)
    port = optimise_portfolio(ranked, s.annual_qty, 1_000_000, "co2")
    md = narrative(s, "Shree Ganesh Auto Components", intensity_metrics(s, 650.0, 42000.0))

    pdf_bytes = build_pdf(s, calc, "Shree Ganesh Auto Components", "Auto components", md, ins, ranked, port)
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 2000


def test_build_pdf_handles_special_chars_and_empty_optional_sections():
    calc = calculate(demo_ledger().head(2))
    s = summarise(calc)
    md = "Total is **1.2 tCO₂e** & savings ≥ ₹10,000 – <test>"
    pdf_bytes = build_pdf(s, calc, "A & B <MSME>", "Food & Beverage", md, [], pd.DataFrame(), None)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000
