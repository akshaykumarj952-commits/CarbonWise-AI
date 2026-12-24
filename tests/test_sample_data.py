from pathlib import Path

import pandas as pd

from carbonwise.engine import calculate, summarise, validate_import

SAMPLE_DIR = Path(__file__).resolve().parents[1] / "sample_data"


def test_demo_csv_validates_cleanly():
    raw = pd.read_csv(SAMPLE_DIR / "demo_ledger_library_format.csv")
    clean, problems = validate_import(raw)
    assert not problems
    assert len(clean) == len(raw)
    s = summarise(calculate(clean))
    assert s.total_t > 0
    assert s.months == 6


def test_custom_format_csv_validates_cleanly():
    raw = pd.read_csv(SAMPLE_DIR / "custom_format_example.csv")
    clean, problems = validate_import(raw)
    assert not problems
    assert len(clean) == 2
    assert (clean.factor_key == "custom").all()
    calc = calculate(clean)
    assert calc.emissions_kg.sum() > 0


def test_food_processing_12m_csv_validates_and_annualises():
    raw = pd.read_csv(SAMPLE_DIR / "test_dataset_food_processing_12m.csv")
    clean, problems = validate_import(raw)
    assert not problems
    s = summarise(calculate(clean))
    assert s.months == 12
    assert s.annualised_t == s.total_t


def test_validation_errors_csv_catches_bad_rows():
    raw = pd.read_csv(SAMPLE_DIR / "test_validation_errors.csv")
    clean, problems = validate_import(raw)
    # 4 invalid rows (2026-13, wrong unit litre, negative qty -40, Scope 9), 2 valid rows (Nov 2026, 2026/11)
    assert len(clean) == 2
    assert len(problems) == 4
