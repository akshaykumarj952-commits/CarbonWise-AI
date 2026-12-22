# 🌿 CarbonWise AI – Carbon accounting & green-investment decisions for Indian MSMEs

CarbonWise turns electricity bills, fuel invoices and purchase records into a carbon footprint **with an uncertainty
range**, finds hotspots and anomalies, and recommends the green investments that pay back fastest, with
budget-constrained portfolio optimisation and a marginal abatement cost curve (MACC).

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On first run the Overview page walks you through entering your electricity bill and fuel use.
Alternatively, click **Load demo** in the sidebar to load six months of data for a sample auto-components unit in Pune.
Run the tests with `python -m pytest -q`.

## Features

| Page | What it does |
|---|---|
| 🏠 Overview | Footprint + likely range, annualised total, carbon intensity (per unit and per ₹ lakh), data-quality index, auto-written summary, top action |
| 📝 Add data | **Monthly quick entry** (all bills in one form), single records, validated CSV import with template, editable ledger with delete |
| 💡 Insights | Rule-based findings (each shows the rule that fired), Pareto 80/20 chart, **statistical anomaly detection** (robust z-score) |
| 💰 Investment optimizer | Savings and CO₂ calculated from *your* consumption and prices, NPV, payback, ₹/tCO₂e, **MACC chart**, **budget-constrained portfolio optimiser** with no double counting, finance-scheme hints |
| 🎯 Scenario planner | Multiple levers at once, production growth, waterfall chart, 5-year pathway vs. reduction target |
| ✅ Data quality | Uncertainty, evidence gaps, "fix these first" uncertainty drivers, completeness checklist |
| 📄 Reports | PDF report (footprint, range, findings, investment plan, factor sources), CSV export, JSON backup/restore |
| 📚 Methodology | Formulas, assumptions, full emission-factor library with sources |

## Project structure

```
app.py                  Streamlit UI
carbonwise/factors.py   Emission-factor library (CEA, IPCC, DEFRA) + data-quality tiers
carbonwise/engine.py    Calculations, uncertainty, anomalies, insights, optimiser (pure Python, tested)
carbonwise/report.py    PDF report
tests/test_engine.py    Unit tests
sample_data/            Example CSVs in both import formats
data/                   Auto-saved workspace (created at runtime, git-ignored)
```

## Honest positioning

"AI" here means **transparent rule-based analysis and statistical anomaly detection**, not a trained black-box model.
Results are indicative management estimates, not an audited GHG inventory or BRSR filing. Check emission factors against
the latest edition of each source before formal reporting.
