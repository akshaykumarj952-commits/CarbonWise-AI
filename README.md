# 🌿 CarbonWise AI

Carbon accounting and green-investment planning for Indian MSMEs.

CarbonWise turns electricity bills, fuel invoices, and material purchase records into a carbon footprint with an uncertainty range, flags unusual monthly spikes, and ranks energy-saving upgrades by payback, NPV, and cost per tonne of CO₂e.

Built with Python, Streamlit, pandas, NumPy, Plotly, ReportLab, pytest, and Docker.

---

## Contents

- [Hackathon Demo Walkthrough](#hackathon-demo-walkthrough)
- [How It Is Built & Scope Limits](#how-it-is-built--scope-limits)
- [Architecture](#architecture)
- [Core Math & Logic](#core-math--logic)
- [Demo Screenshots](#demo-screenshots)
- [Running Locally & with Docker](#running-locally--with-docker)
- [Pages](#pages)
- [Emission Factors & Data Quality](#emission-factors--data-quality)
- [Project Layout](#project-layout)
- [CI/CD & Tests](#cicd--tests)
- [Contributors](#contributors)

---

## Hackathon Demo Walkthrough

Indian MSMEs increasingly get Scope 3 questionnaires from large buyers, while dealing with high grid tariffs and diesel backup costs. Most carbon tools stop at a total tonnage number. CarbonWise connects that footprint directly to rupee savings so a plant owner can see which upgrades pay back fastest.

If you are presenting this live (around 2 minutes):

1. **Load the demo (`🏠 Overview`):** Click **Load demo** in the sidebar to load six months of data for *Shree Ganesh Auto Components* (Pune). Point out the two **Quick Win** cards (`₹1.72 L/yr` and `₹1.37 L/yr`), the `199.4 tCO₂e` footprint with its uncertainty band (`190.1–208.7 t`), and the **📲 Share Summary** button that formats a one-line update for WhatsApp.
2. **Spot the spike (`💡 Insights`):** Show the rule-based findings (each card prints the exact rule that triggered it) and the anomaly detector catching the October diesel-generator outage spike.
3. **Plan capex without double counting (`💰 Investment optimizer`):** Change the capex budget slider to show the MACC chart and the portfolio optimiser. Two upgrades targeting electricity combine multiplicatively (`1 - (1 - r1)(1 - r2)`) instead of adding up naively.
4. **Check data gaps & export (`✅ Data quality` & `📄 Reports`):** Show the `94/100` data-quality index and download the A4 PDF report with all emission-factor sources listed.

---

## How It Is Built & Scope Limits

- **Transparent rules, not a black box:** "AI" here means deterministic rule checks and statistical outlier detection. Every insight tells you which threshold fired.
- **Honest uncertainty:** Shop-floor data mixes metered utility bills with rough estimates. Instead of hiding that, every row carries both factor uncertainty and data-quality uncertainty into the final range (`low_t` to `high_t`).
- **Testable core:** All calculations live in [carbonwise/engine.py](carbonwise/engine.py) with no Streamlit dependency, so the math can be unit-tested directly (`97%` coverage). [app.py](app.py) only handles UI state, charts, and local file saves.
- **Not a formal audit:** Numbers are management estimates for internal planning, not an audited GHG inventory or BRSR filing. Confirm emission factors against the latest official publications before formal reporting.

---

## Architecture

### Module Layout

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

    subgraph Engine["Calculation Engine (carbonwise/engine.py)"]
        VAL["validate_import / make_row"]
        CALC["calculate (Emissions + Uncertainty)"]
        SUM["summarise (Scopes, Annualisation, DQ Index)"]
        ANOM["detect_anomalies (Median/MAD Z-Score)"]
        INS["generate_insights (Rule Checks)"]
        OPT["evaluate_measures & optimise_portfolio"]
    end

    subgraph Lib["Factor Library (carbonwise/factors.py)"]
        EF["FACTORS (CEA v20, IPCC 2006/AR5, DEFRA 2024)"]
        DQ["DATA_QUALITY (4 Tiers: +/-5% to +/-50%)"]
    end

    subgraph Out["Output & Storage"]
        PDF["build_pdf (carbonwise/report.py)"]
        STORE["Local Files (data/ledger.csv, data/profile.json)"]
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

### Data & Calculation Flow

```mermaid
flowchart TD
    IN["Inputs: Guided Setup / Monthly Form / CSV Upload / Demo"] --> NORM["Normalise period (YYYY-MM) & scope (1/2/3)"]
    NORM --> CHECK{"Valid row?"}
    CHECK -- No --> ERR["Collect row-level validation errors"]
    CHECK -- Yes --> ROW["Build ledger row"]
    ROW --> COMP["Emissions = quantity x factor"]
    COMP --> UNC["Row uncertainty = sqrt(factor_unc^2 + dq_unc^2)"]
    UNC --> AGG["Quadrature total uncertainty & emissions-weighted DQ index"]
    AGG --> BRANCH1["Robust z-score (|z| >= 3 & >= 20% dev) + Rule checks"]
    AGG --> BRANCH2["Annualised qty -> Measure NPV, Payback, MACC & Portfolio (multiplicative overlap)"]
    AGG --> BRANCH3["A4 PDF Report (ReportLab), CSV Export, JSON Backup"]
```

---

## Core Math & Logic

### 1. Uncertainty Propagation & Data Quality Index
Each row $i$ combines its factor uncertainty $u_{\text{factor}, i}$ and activity data-quality uncertainty $u_{\text{data}, i}$ in quadrature:

$$\text{uncertainty}_{\text{pct}, i} = \sqrt{u_{\text{factor}, i}^2 + u_{\text{data}, i}^2}$$

Assuming independent errors across rows, total uncertainty in $\text{kg CO}_2\text{e}$ is:

$$U_{\text{total}} = \sqrt{\sum_i \left(E_i \cdot \frac{\text{uncertainty}_{\text{pct}, i}}{100}\right)^2}$$

The Data Quality Index (`0–100`) weights each row's quality score (`0.20` to `1.00`) by its emissions so big sources matter more than small ones.

### 2. Outlier Detection (Median & MAD)
For any `(activity, unit)` series with at least 4 months of data, we use the median and Median Absolute Deviation (MAD) so a single large spike does not skew its own baseline:

$$z_t = \frac{0.6745 \cdot (q_t - \text{median}(q))}{\text{MAD}(q)}$$

A month is flagged only when $|z_t| \ge 3.0$ and the deviation from the median is at least $20\%$.

### 3. Investment Sizing & Portfolio Optimiser
Measures are scaled from the business's annualised consumption (`annual_qty`) and local energy prices:
- **NPV & Payback:** Standard annuity discounting $\text{NPV} = -\text{Capex} + (\text{Gross Saving} - \text{O\&M}) \cdot \frac{1 - (1 + r)^{-n}}{r}$.
- **Abatement Cost:** $\text{MAC} = -\text{NPV} / \text{Lifetime CO}_2\text{e}$ (negative means the measure saves money over its life).
- **No Double Counting:** `optimise_portfolio` searches combinations within the capex budget (capped at the top 16 scored measures to keep $2^{16}$ fast). Measures on the same fuel/electricity source combine multiplicatively—two 10% cuts give $1 - (0.9 \times 0.9) = 19\%$, not $20\%$.

---

## Demo Screenshots

Taken from the 6-month Pune auto-components demo (`Load demo`):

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

## Running Locally & with Docker

### Local Python

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On first launch, **Overview** walks through entering an electricity bill and fuel use, or you can click **Load demo** in the sidebar.

### Docker

```bash
# Build the image
docker build -t carbonwise-ai .

# Run on http://localhost:8501 with local data persisted
docker run --rm -p 8501:8501 -v "$(pwd)/data:/app/data" carbonwise-ai

# Run tests inside the container
docker run --rm carbonwise-ai python -m pytest -v
```

Entries save locally to `data/ledger.csv` and `data/profile.json` (git-ignored). There are no user accounts.

---

## Pages

| Page | What it does |
|---|---|
| 🏠 **Overview** | First-run setup, quick-win rupee savings, WhatsApp share summary, footprint + range, annualised total, carbon intensity (per unit and per ₹ lakh), data-quality index, summary paragraph |
| 📝 **Add data** | Monthly quick-entry form, single records, validated CSV import with template, editable ledger |
| 💡 **Insights** | Rule-based findings (shows the rule that fired), Pareto 80/20 chart, robust z-score anomaly detection |
| 💰 **Investment optimizer** | Savings and CO₂ from your own bills and prices, NPV, payback, ₹/tCO₂e, MACC chart, budget-constrained portfolio optimiser, finance-scheme hints (SIDBI 4E, BEE, SBI Surya Shakti) |
| 🎯 **Scenario planner** | Combine multiple levers, production growth, waterfall chart, 5-year pathway vs. target |
| ✅ **Data quality** | Uncertainty breakdown, evidence gaps, "fix these first" drivers, completeness checklist |
| 📄 **Reports** | A4 PDF report (footprint, range, findings, investment plan, factor sources), CSV export, JSON backup/restore |
| 📚 **Methodology** | Formulas, assumptions, full emission-factor table |

---

## Emission Factors & Data Quality

| Data-quality tier | Uncertainty | Quality score | Typical evidence |
|---|---:|---:|---|
| **Metered / invoice** | ±5% | 1.00 | Electricity bill, fuel invoice, weighbridge slip |
| **Calculated from records** | ±15% | 0.75 | Running hours × rated consumption, vehicle log |
| **Estimated** | ±30% | 0.45 | Staff estimate without supporting document |
| **Proxy / spend-based** | ±50% | 0.20 | Back-calculated from spend or industry average |

Built-in factors in `carbonwise/factors.py` come from **CEA CO₂ Baseline Database v20 (FY2023-24)**, **IPCC 2006 Guidelines**, **IPCC AR5 (100-yr GWP)**, and **UK DESNZ/DEFRA 2024**. Custom factors default to ±40% factor uncertainty.

---

## Project Layout

```text
app.py                                  Streamlit UI (8 pages + local persistence)
Dockerfile                              Multi-stage Python 3.12-slim image (non-root user + healthcheck)
.dockerignore                           Excludes git, caches, docs, and local data from Docker context
carbonwise/
  factors.py                            Emission-factor library (CEA, IPCC, DEFRA) + data-quality tiers
  engine.py                             Validation, calculations, uncertainty, anomalies, insights, optimiser
  report.py                             ReportLab A4 PDF report
tests/
  test_engine.py                        Core calculation, import, anomaly & portfolio tests
  test_engine_extended.py               Edge cases, insight rules, intensity, narrative & NPV optimiser tests
  test_report.py                        PDF generation & character-escaping tests
  test_sample_data.py                   Validation & calculation checks across all sample CSVs
  test_app.py                           Onboarding walkthrough & UI flow tests (Streamlit AppTest)
sample_data/
  demo_ledger_library_format.csv        6-month Pune auto-components demo dataset
  custom_format_example.csv             Custom emission-factor CSV example
  test_dataset_food_processing_12m.csv  12-month food-processing test dataset
  test_validation_errors.csv            Invalid rows for import-validation testing
.github/workflows/ci.yml                GitHub Actions CI/CD (lint, multi-version pytest + coverage, smoke, Docker)
docs/screenshots/                       Demo screenshots for all 8 Streamlit pages
.streamlit/config.toml                  Dark theme & upload size config
REVIEW.md                               Notes on the original prototype and what changed
data/                                   Auto-saved workspace (created at runtime, git-ignored)
```

---

## CI/CD & Tests

Run the test suite locally with coverage:

```bash
python -m pytest -v --cov=carbonwise --cov-report=term-missing
```

GitHub Actions (`.github/workflows/ci.yml`) runs on pushes to `main` and on pull requests:

1. **Lint & syntax check** – `python -m compileall` and `ruff` checks (`E9,F63,F7,F82`) across `app.py`, `carbonwise/`, and `tests/`.
2. **Test matrix & coverage** – `pytest` on Python `3.11`, `3.12`, and `3.13` (`32` tests, `97%` coverage on `carbonwise`) with `coverage.xml` uploaded.
3. **PDF smoke check** – Generates a full PDF from `demo_ledger()` end-to-end.
4. **Docker check** – Builds `Dockerfile`, runs `pytest` inside the container, and checks `GET /_stcore/health` returns `200 OK`.

---

## Contributors

- **Arrhat** ([@samudragupto](https://github.com/samudragupto))
- **Akshay** ([@akshaykumarj952-commits](https://github.com/akshaykumarj952-commits))
