# 🌿 CarbonWise AI – Carbon Accounting & Green-Investment Decision Engine for Indian MSMEs

> **Hackathon Demo & Senior Engineering Edition** — Turning raw electricity bills, fuel invoices, and purchase records into an **uncertainty-aware GHG inventory**, **robust statistical anomaly alerts**, and a **rupee-first green capex plan** in under 60 seconds.

CarbonWise AI is a single-user, decision-grade carbon accounting and capital-allocation workbench tailored for Indian Micro, Small, and Medium Enterprises (MSMEs). It transforms raw utility bills, fuel invoices, and procurement logs into a **scope-classified GHG inventory with propagated uncertainty bounds**, surfaces operational anomalies via robust statistics, and evaluates abatement investments using **bottom-up consumption math, Marginal Abatement Cost Curves (MACC), and a budget-constrained portfolio optimiser that prevents double counting**.

**Tech Stack:** Python 3.11–3.13 · Streamlit · pandas · NumPy · Plotly · ReportLab · pytest · Docker · GitHub Actions

**Live demo:** [carbonwise-ai.streamlit.app](https://carbonwise-ai.streamlit.app)

---

## Table of contents

- [Hackathon Pitch & 2-Minute Demo Script](#hackathon-pitch--2-minute-demo-script)
- [Design Philosophy & Honest Positioning](#design-philosophy--honest-positioning)
- [Architecture](#architecture)
- [Mathematical & Algorithmic Foundations](#mathematical--algorithmic-foundations)
- [Demo Screenshots](#demo-screenshots)
- [Quick Start (Local & Docker)](#quick-start-local--docker)
- [Feature Reference](#feature-reference)
- [Emission Factors & Data Quality](#emission-factors--data-quality)
- [Project Structure](#project-structure)
- [CI/CD & Testing](#cicd--testing)
- [Contributors](#contributors)

---

## Hackathon Pitch & 2-Minute Demo Script

- **The Problem:** Over 63 million Indian MSMEs face growing Scope 3 supplier questionnaires from OEMs/exporters and volatile diesel/power costs, yet existing carbon tools are either static spreadsheets or expensive enterprise platforms that stop at "here is your tonnage" without answering *"what should I fix first to save money?"*
- **The Solution:** CarbonWise AI pairs **India-calibrated emission factors (CEA v22, IPCC, DEFRA)** with **rupee-denominated ROI, payback, and MACC optimisation**—designed to work on real shop-floor bills, even when half the data is estimated.

### 2-Minute Live Demo Walkthrough
1. **Launch & Load Demo (`🏠 Overview`):** Click **Load demo** in the sidebar to load 6 months of data for *Shree Ganesh Auto Components* (Pune). Highlight the **Quick Win** cards (`₹1.72 L/yr` & `₹1.37 L/yr`), the **195.7 tCO₂e** footprint with its **uncertainty range** (`174.1–217.2 t`), and the 1-click **📲 Share Summary** for WhatsApp. Point out that savings are labelled as estimates and very fast paybacks are flagged to check with a vendor quote.
2. **Catch Real Operational Spikes (`💡 Insights`):** Show the transparent rule-based findings (each displays the exact rule that fired) and the **Median/MAD robust z-score** automatically catching the October diesel-generator outage spike.
3. **Capital Allocation Without Double Counting (`💰 Investment optimizer`):** Adjust the capex budget and show how the **MACC chart** and **combinatorial portfolio optimiser** combine overlapping electricity measures multiplicatively (`1 - (1 - r1)(1 - r2)`).
4. **Export & Governance (`✅ Data quality` & `📄 Reports`):** Show the `94/100` emissions-weighted Data Quality Index and download the **A4 PDF management report** with full factor citations.

---

## Design Philosophy & Honest Positioning

1. **Deterministic & Auditable ("Glass-Box AI"):** "AI" in CarbonWise means **transparent rule-based diagnostics** (every finding displays the exact rule and threshold that fired) and **robust statistical anomaly detection**, never an opaque black-box LLM or uncalibrated spend-based guess.
2. **Uncertainty-First Reporting:** MSME data is messy—electricity bills are metered, whereas freight or packaging is often estimated. Rather than presenting false precision, every calculation propagates both **emission-factor uncertainty** and **activity data-quality uncertainty** into a likely range (`low_t`–`high_t`) and an emissions-weighted Data Quality Index (`0–100`).
3. **Pure-Core / Thin-UI Separation:** All domain logic resides in [carbonwise/engine.py](carbonwise/engine.py) with zero Streamlit imports, enabling fast, deterministic unit testing (`97%` coverage) independent of the UI layer in [app.py](app.py).
4. **Scope & Compliance Boundary:** Outputs are indicative management estimates for operational and capex screening—not a statutory BRSR filing or third-party audited GHG inventory. Always verify factors against the latest edition of each cited source before formal disclosure.

---

## Architecture

### System & Module Architecture

```mermaid
flowchart LR
    subgraph UI["Streamlit Presentation Layer (app.py)"]
        P1["Overview & Guided Onboarding"]
        P2["Add Data & CSV Import"]
        P3["Insights & Anomalies"]
        P4["Investment Optimizer"]
        P5["Scenario Planner"]
        P6["Data Quality"]
        P7["Reports & Backup"]
        P8["Methodology"]
    end

    subgraph Engine["Pure-Python Domain Engine (carbonwise/engine.py)"]
        VAL["validate_import / make_row"]
        CALC["calculate (Emissions + Quadrature Uncertainty)"]
        SUM["summarise (Scopes, Annualisation, DQ Index)"]
        ANOM["detect_anomalies (Median/MAD Robust Z-Score)"]
        INS["generate_insights (Rule Engine)"]
        OPT["evaluate_measures & optimise_portfolio"]
    end

    subgraph Lib["Immutable Factor Registry (carbonwise/factors.py)"]
        EF["FACTORS (CEA v22, IPCC 2006/AR5, DEFRA 2024)"]
        DQ["DATA_QUALITY (4 Tiers: +/-5% to +/-50%)"]
    end

    subgraph Out["Reporting & Persistence"]
        PDF["build_pdf (carbonwise/report.py)"]
        STORE["Local Workspace (data/ledger.csv, data/profile.json), localhost only"]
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

### Data, Uncertainty & Decision Pipeline

```mermaid
flowchart TD
    IN["Inputs: Guided Setup / Monthly Form / CSV Upload / Demo"] --> NORM["Normalise period (YYYY-MM) & scope (1/2/3)"]
    NORM --> CHECK{"Valid row?"}
    CHECK -- No --> ERR["Collect row-level validation diagnostics"]
    CHECK -- Yes --> ROW["Build canonical ledger row"]
    ROW --> COMP["Emissions = quantity x factor"]
    COMP --> UNC["Row uncertainty = sqrt(factor_unc^2 + dq_unc^2)"]
    UNC --> AGG["Quadrature total uncertainty & emissions-weighted DQ index"]
    AGG --> BRANCH1["Robust z-score (|z| >= 3 & >= 20% dev) + Rule-based insights"]
    AGG --> BRANCH2["Annualised qty -> Measure NPV, Payback, MACC & Combinatorial Portfolio (multiplicative overlap)"]
    AGG --> BRANCH3["A4 PDF Report (ReportLab), CSV Export, JSON Backup"]
```

---

## Mathematical & Algorithmic Foundations

### 1. Quadrature Uncertainty Propagation & Data Quality Index
Each ledger row $i$ combines its emission-factor uncertainty $u_{\text{factor}, i}$ and activity data-quality uncertainty $u_{\text{data}, i}$ in quadrature:

$$\text{uncertainty}_{\text{pct}, i} = \sqrt{u_{\text{factor}, i}^2 + u_{\text{data}, i}^2}$$

In totals, activity-data errors are independent between rows, but an emission-factor error is shared by every row that uses the same factor. So for each source $s$ the factor error applies to its summed emissions, and sources are then combined in quadrature:

$$U_{\text{total}} = \sqrt{\sum_s \left[\left(u_{\text{factor}, s} \sum_{i \in s} E_i\right)^2 + \sum_{i \in s} \left(E_i \cdot u_{\text{data}, i}\right)^2\right]}$$

with $u$ written as a fraction.

The **Data Quality Index** (`0–100`) is the emissions-weighted mean of row quality scores (`0.20` to `1.00`), ensuring high-emitting sources dominate data-improvement priorities.

### 2. Robust Statistical Anomaly Detection
Monthly activity series with $\ge 4$ periods are evaluated per `(activity, unit)` pair using the **Median** and **Median Absolute Deviation (MAD)** rather than mean/standard deviation, preventing a single spike from masking itself:

$$z_t = \frac{0.6745 \cdot (q_t - \text{median}(q))}{\text{MAD}(q)}$$

An anomaly is flagged only when $|z_t| \ge 3.0$ **and** $|\Delta \%| \ge 20\%$, filtering out statistically noisy but operationally trivial fluctuations. When MAD is 0 (most months identical), $z_t = (q_t - \text{median}) / (1.2533 \cdot \text{MeanAD})$ is used instead.

### 3. Financial Evaluation & Non-Double-Counting Portfolio Optimiser
Every abatement measure is sized against the business's **own annualised consumption** (`annual_qty`) and local tariffs:
- **NPV & Payback:** Uses standard annuity discounting $\text{NPV} = -\text{Capex} + (\text{Gross Saving} - \text{O\&M}) \cdot \frac{1 - (1 + r)^{-n}}{r}$.
- **Marginal Abatement Cost (MAC):** $\text{MAC} = -\text{NPV} / (\text{Annual CO}_2\text{e} \cdot \text{annuity factor})$ (negative values indicate net-profitable abatement).
- **Combinatorial Portfolio Search:** `optimise_portfolio` evaluates valid subsets within the capex budget (capped at top 16 scored candidates to bound $2^{16}$ search). Overlapping measures targeting the same emission source combine **multiplicatively**—e.g. two 10% electricity cuts yield $1 - (0.9 \times 0.9) = 19\%$ reduction rather than $20\%$—preventing inflated savings claims. Fixed-output measures (rooftop solar) are then subtracted from what is left, and O&M is charged in full.

---

## Demo Screenshots

Captured from the 6-month Pune auto-components demo dataset (`Load demo`), except the Hindi setup screen, which is what a new user sees:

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

| First-run setup in Hindi | |
|---|---|
| ![Setup screen in Hindi](docs/screenshots/09_setup_hindi.png) | |

---

## Quick Start (Local & Docker)

### Option A: Local Python Environment

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

On first run, the **Overview** page walks you through entering your electricity bill and fuel use.
Alternatively, click **Load demo** in the sidebar to load six months of data for a sample auto-components unit in Pune (`Shree Ganesh Auto Components`, `2026-07` to `2026-12`).

### Option B: Docker

```bash
# Build the multi-stage runtime image (non-root user + healthcheck)
docker build -t carbonwise-ai .

# Run the app on http://localhost:8501 with persistent local storage
docker run --rm -p 8501:8501 -v "$(pwd)/data:/app/data" carbonwise-ai

# Run the full test suite inside the container
docker run --rm carbonwise-ai python -m pytest -v
```

When opened on `localhost`, your entries are saved to `data/ledger.csv` and `data/profile.json` (git-ignored). On any other address they stay in the browser session only, so visitors to a public demo cannot see each other's data. Set `CARBONWISE_PERSIST=1` to save to disk anyway (single-user use), or `0` to never save. The first-run setup screens are available in English and Hindi.

---

## Feature Reference

| Page | What it does |
|---|---|
| 🏠 **Overview** | Guided first-run setup (English or Hindi), quick-win rupee savings, WhatsApp-ready share summary, footprint + likely range, annualised total, carbon intensity (per unit and per ₹ lakh), data-quality index, auto-written summary, top action |
| 📝 **Add data** | **Monthly quick entry** (all bills in one form), single records, validated CSV import with template, editable ledger with delete |
| 💡 **Insights** | Rule-based findings (each shows the exact rule that fired), Pareto 80/20 chart, **statistical anomaly detection** (robust z-score using median & MAD) |
| 💰 **Investment optimizer** | Savings and CO₂ calculated from *your* consumption and prices, NPV, payback, ₹/tCO₂e, **MACC chart**, **budget-constrained portfolio optimiser** (multiplicative overlap prevents double counting), finance-scheme hints (SIDBI 4E, BEE, SBI Surya Shakti) |
| 🎯 **Scenario planner** | Multiple levers at once, production growth, waterfall chart, 5-year pathway vs. reduction target |
| ✅ **Data quality** | Uncertainty breakdown, evidence gaps, "fix these first" uncertainty drivers, completeness checklist |
| 📄 **Reports** | A4 PDF report (footprint, range, findings, investment plan, factor sources), CSV export, JSON backup/restore |
| 📚 **Methodology** | Formulas, assumptions, full emission-factor library with sources |

**On every page:**
- A new user starts with a blank business profile; the sample company appears only with the demo.
- **Clear data**, and **Load demo** over your own records, ask before replacing anything.
- Each chart has a one-line text summary, and **Words used here** in the sidebar explains the carbon and finance terms.

---

## Emission Factors & Data Quality

| Data-quality tier | Uncertainty | Quality score | Typical evidence |
|---|---:|---:|---|
| **Metered / invoice** | ±5% | 1.00 | Electricity bill, fuel invoice, weighbridge slip |
| **Calculated from records** | ±15% | 0.75 | Running hours × rated consumption, vehicle log |
| **Estimated** | ±30% | 0.45 | Staff estimate without supporting document |
| **Proxy / spend-based** | ±50% | 0.20 | Back-calculated from spend or industry average |

Factor sources in `carbonwise/factors.py` include **CEA CO₂ Baseline Database v22.0 (FY2025-26)**, **IPCC 2006 Guidelines**, **IPCC AR5 (100-yr GWP)**, and **UK DESNZ/DEFRA 2024**. Custom factors can also be entered with a default ±40% factor uncertainty.

---

## Project Structure

```text
app.py                                  Streamlit UI (8 pages; saves to disk on localhost only)
Dockerfile                              Multi-stage Python 3.12-slim container with non-root user & healthcheck
.dockerignore                           Excludes git, caches, docs, and local runtime data from build context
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
.github/workflows/ci.yml                GitHub Actions CI/CD (lint, multi-version pytest + coverage, smoke, Docker)
docs/screenshots/                       Demo screenshots for all 8 Streamlit pages
.streamlit/config.toml                  Dark theme & upload size configuration
data/                                   Auto-saved workspace (created at runtime, git-ignored)
```

---

## CI/CD & Testing

Run the full test suite locally with coverage:

```bash
python -m pytest -v --cov=carbonwise --cov-report=term-missing
```

GitHub Actions (`.github/workflows/ci.yml`) runs automatically on pushes to `main` and on all pull requests:

1. **Lint & syntax check** – `python -m compileall` and `ruff` critical checks (`E9,F63,F7,F82`) across `app.py`, `carbonwise/`, and `tests/`.
2. **Test matrix & coverage** – `pytest` across Python `3.11`, `3.12`, and `3.13` (`49` tests, `97%` coverage on `carbonwise`) with `coverage.xml` artifact upload.
3. **End-to-end PDF & app smoke check** – Verifies ReportLab PDF synthesis on `demo_ledger()`.
4. **Docker build, in-container tests & healthcheck** – Builds `Dockerfile`, runs `pytest` inside the container, and verifies `GET /_stcore/health` returns `200 OK`.

---

## Contributors

- **Arrhat** ([@samudragupto](https://github.com/samudragupto))
- **Akshay** ([@akshaykumarj952-commits](https://github.com/akshaykumarj952-commits))
