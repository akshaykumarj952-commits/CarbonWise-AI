# 🌿 CarbonWise AI – Carbon accounting & green-investment decisions for Indian MSMEs

CarbonWise turns electricity bills, fuel invoices and purchase records into a carbon footprint **with an uncertainty
range**, finds hotspots and anomalies, and recommends the green investments that pay back fastest, with
budget-constrained portfolio optimisation and a marginal abatement cost curve (MACC).

**Built with:** Python · Streamlit · pandas · NumPy · Plotly · ReportLab · pytest

---

## Quick start

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On first run, the **Overview** page walks you through entering your electricity bill and fuel use.
Alternatively, click **Load demo** in the sidebar to load six months of data for a sample auto-components unit in Pune (`Shree Ganesh Auto Components`, `2026-07` to `2026-12`).

Run the test suite with:

```bash
python -m pytest -v
```

Your entries are saved locally to `data/ledger.csv` and `data/profile.json` (git-ignored). There are no user accounts, so run it as a single-user tool.

---

## Architecture

### System & Module Architecture

```mermaid
flowchart LR
    subgraph UI["Streamlit UI (app.py)"]
        P1["Overview & Onboarding"]
        P2["Add Data & CSV Import"]
        P3["Insights & Anomalies"]
        P4["Investment Optimizer"]
        P5["Scenario Planner"]
        P6["Data Quality"]
        P7["Reports & Backup"]
        P8["Methodology"]
    end

    subgraph Engine["Calculation & Decision Engine (carbonwise/engine.py)"]
        VAL["validate_import / make_row"]
        CALC["calculate (Emissions + Quadrature Uncertainty)"]
        SUM["summarise (Scopes, Annualisation, DQ Index)"]
        ANOM["detect_anomalies (Robust Z-Score)"]
        INS["generate_insights (Transparent Rules)"]
        OPT["evaluate_measures & optimise_portfolio"]
    end

    subgraph Lib["Emission Factors (carbonwise/factors.py)"]
        EF["FACTORS (CEA v20, IPCC 2006/AR5, DEFRA 2024)"]
        DQ["DATA_QUALITY (4 Tiers: +/-5% to +/-50%)"]
    end

    subgraph Out["Reporting & Storage"]
        PDF["build_pdf (carbonwise/report.py)"]
        STORE["Local Workspace (data/ledger.csv, data/profile.json)"]
    end

    P1 & P2 --> VAL
    VAL --> CALC
    EF & DQ --> CALC
    CALC --> SUM
    SUM --> ANOM & INS & OPT
    ANOM & INS --> P3
    OPT --> P4 & P5
    SUM --> P1 & P6
    SUM & INS & OPT --> PDF
    PDF --> P7
    UI <--> STORE
```

### Data & Decision Pipeline

```mermaid
flowchart TD
    IN["Inputs: Guided Setup / Monthly Form / CSV Upload / Demo"] --> NORM["Normalise period (YYYY-MM) & scope (1/2/3)"]
    NORM --> CHECK{"Valid row?"}
    CHECK -- No --> ERR["Collect row-level validation errors"]
    CHECK -- Yes --> ROW["Build canonical ledger row"]
    ROW --> COMP["Emissions = quantity x factor"]
    COMP --> UNC["Row uncertainty = sqrt(factor_unc^2 + dq_unc^2)"]
    UNC --> AGG["Quadrature total uncertainty & emissions-weighted DQ index"]
    AGG --> BRANCH1["Robust z-score (|z| >= 3 & >= 20% dev) + Rule-based insights"]
    AGG --> BRANCH2["Annualised qty -> Measure NPV, Payback, MACC & Combinatorial Portfolio (multiplicative overlap)"]
    AGG --> BRANCH3["A4 PDF Report (ReportLab), CSV Export, JSON Backup"]
```

---

## Features

| Page | What it does |
|---|---|
| 🏠 **Overview** | Guided first-run setup, quick-win rupee savings, WhatsApp-ready share summary, footprint + likely range, annualised total, carbon intensity (per unit and per ₹ lakh), data-quality index, auto-written summary, top action |
| 📝 **Add data** | **Monthly quick entry** (all bills in one form), single records, validated CSV import with template, editable ledger with delete |
| 💡 **Insights** | Rule-based findings (each shows the exact rule that fired), Pareto 80/20 chart, **statistical anomaly detection** (robust z-score using median & MAD) |
| 💰 **Investment optimizer** | Savings and CO₂ calculated from *your* consumption and prices, NPV, payback, ₹/tCO₂e, **MACC chart**, **budget-constrained portfolio optimiser** (multiplicative overlap prevents double counting), finance-scheme hints (SIDBI 4E, BEE, SBI Surya Shakti) |
| 🎯 **Scenario planner** | Multiple levers at once, production growth, waterfall chart, 5-year pathway vs. reduction target |
| ✅ **Data quality** | Uncertainty breakdown, evidence gaps, "fix these first" uncertainty drivers, completeness checklist |
| 📄 **Reports** | A4 PDF report (footprint, range, findings, investment plan, factor sources), CSV export, JSON backup/restore |
| 📚 **Methodology** | Formulas, assumptions, full emission-factor library with sources |

---

## Demo screenshots

Captured from the 6-month Pune auto-components demo dataset (`Load demo`):

| Overview | Add data |
|---|---|
| ![Overview](docs/screenshots/01_overview.png) | ![Add data](docs/screenshots/02_add_data.png) |

| Insights & anomalies | Investment optimizer |
|---|---|
| ![Insights](docs/screenshots/03_insights.png) | ![Investment optimizer](docs/screenshots/04_investment_optimizer.png) |

| Scenario planner | Data quality |
|---|---|
| ![Scenario planner](docs/screenshots/05_scenario_planner.png) | ![Data quality](docs/screenshots/06_data_quality.png) |

| Reports | Methodology |
|---|---|
| ![Reports](docs/screenshots/07_reports.png) | ![Methodology](docs/screenshots/08_methodology.png) |

---

## Emission factors & data quality

Every activity row combines **factor uncertainty** and **activity data-quality uncertainty** in quadrature:

$$\text{uncertainty}_{\text{pct}} = \sqrt{u_{\text{factor}}^2 + u_{\text{data}}^2}$$

| Data-quality tier | Uncertainty | Quality score | Typical evidence |
|---|---:|---:|---|
| **Metered / invoice** | ±5% | 1.00 | Electricity bill, fuel invoice, weighbridge slip |
| **Calculated from records** | ±15% | 0.75 | Running hours × rated consumption, vehicle log |
| **Estimated** | ±30% | 0.45 | Staff estimate without supporting document |
| **Proxy / spend-based** | ±50% | 0.20 | Back-calculated from spend or industry average |

Factor sources in `carbonwise/factors.py` include **CEA CO₂ Baseline Database v20 (FY2023-24)**, **IPCC 2006 Guidelines**, **IPCC AR5 (100-yr GWP)**, and **UK DESNZ/DEFRA 2024**. Custom factors can also be entered with a default ±40% factor uncertainty.

---

## Project structure

```text
app.py                                  Streamlit UI (8 pages + local persistence)
carbonwise/
  factors.py                            Emission-factor library (CEA, IPCC, DEFRA) + data-quality tiers
  engine.py                             Validation, calculations, uncertainty, anomalies, insights, optimiser
  report.py                             ReportLab A4 PDF management report
tests/
  test_engine.py                        Core calculation, import, anomaly & portfolio tests
  test_engine_extended.py               Edge cases, insights rules, intensity, narrative & NPV optimiser tests
  test_report.py                        PDF generation & special-character escaping tests
  test_sample_data.py                   Validation & calculation checks across all sample CSVs
  test_app.py                           Onboarding walkthrough & UI flow tests (Streamlit AppTest)
sample_data/
  demo_ledger_library_format.csv        6-month Pune auto-components demo dataset
  custom_format_example.csv             Custom emission-factor CSV example
  test_dataset_food_processing_12m.csv  12-month food-processing test dataset
  test_validation_errors.csv            Intentional invalid rows for import-validation testing
.github/workflows/ci.yml                GitHub Actions CI/CD (lint, multi-version pytest + coverage, smoke check)
docs/screenshots/                       Demo screenshots for all 8 Streamlit pages
.streamlit/config.toml                  Dark theme & upload size configuration
REVIEW.md                               Review of the original prototype and what changed
data/                                   Auto-saved workspace (created at runtime, git-ignored)
```

---

## CI/CD & testing

GitHub Actions (`.github/workflows/ci.yml`) runs automatically on pushes to `main` and on all pull requests:

1. **Lint & syntax check** – `python -m compileall` and `ruff` critical checks (`E9,F63,F7,F82`) across `app.py`, `carbonwise/`, and `tests/`.
2. **Test matrix & coverage** – `pytest` across Python `3.11`, `3.12`, and `3.13` with `pytest-cov` reporting coverage for `carbonwise`.
3. **PDF & app smoke check** – Verifies end-to-end PDF generation and Streamlit app importability.

---

## Honest positioning

"AI" here means **transparent rule-based analysis and statistical anomaly detection**, not a trained black-box model.
Results are indicative management estimates, not an audited GHG inventory or BRSR filing. Check emission factors against
the latest edition of each source before formal reporting.
