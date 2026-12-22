# CarbonWise AI – Independent Review & What Was Changed

This reviews the original prototype (`carbonwise_ai_upgrade/app.py`, 389 lines) and lists every fix made in this rebuild.

---

## 1. Executive assessment

The original was a **well-styled demo with a thin, partly disconnected core**. The ledger maths was correct
(quantity × factor), but:

- the **Green Investment Optimizer was not connected to the user's data**: CO₂ cuts and savings were hard-coded numbers, so it showed the same result for every business.
- it did not optimise anything. It sorted a fixed list.
- the **Judge's Desk awarded itself a hard-coded 77–82/100**. A real judge would see that as self-grading and mark it down.
- several advertised features **did not exist**: no inbound freight records, no India factor library, no uncertainty handling.

The idea is strong and well suited to MSMEs. Execution was about 55% of the way to credible.

## 2. Technical audit (original)

| # | Finding | Severity |
|---|---|---|
| T1 | Optimizer values (CO₂, savings) were hard-coded and unrelated to the ledger | Critical |
| T2 | "Factor coverage" KPI was always 100%, because the form forbids a zero factor. The metric meant nothing | High |
| T3 | Judge's Desk score was hard-coded (`problem_fit=17`, `decision_value=17`…) | High |
| T4 | Payback score `1/(1+payback)` gives 0.5 for a 1-year and 0.17 for a 5-year payback, which is non-linear and ignores asset life | Medium |
| T5 | CSV import did not validate scope labels, negative quantities, units or periods. Bad rows broke grouping silently | High |
| T6 | Business name was injected into HTML unescaped (XSS/layout break with `<`) | Medium |
| T7 | Data lived only in session state. A browser refresh lost everything | High |
| T8 | No way to edit or delete a ledger row | Medium |
| T9 | Scenario simulator: one source at a time, with no growth and no target | Medium |
| T10 | Redundant charts: treemap + top-sources table + Pareto all showed the same ranking | Low |
| T11 | Monolithic 389-line file, no tests | Medium |
| T12 | Demo had 2 months for some sources and 1 for others, so the trend chart compared mismatched months | Medium |

## 3. Carbon-accounting audit (original)

- **Factors**: 0.716 kg/kWh matched CEA v19 (FY22-23), now superseded by v20 (≈0.727). Diesel 2.68 and petrol 2.31 kg/L are correct IPCC-derived values. Packaging 1.20 kg/kg was unsourced.
- **Units**: users could type any factor against any unit. Nothing stopped "kWh" from being paired with a diesel factor.
- **Scopes**: classifications were correct but entered manually, so they were error-prone.
- **Missing for India**: CEA grid factor with version, LPG/PNG/coal, refrigerant leaks (often 3–8% of an MSME footprint), freight in tonne-km, captive solar, intensity metrics (per unit, per ₹ revenue), annualisation, data quality and uncertainty.
- **Uncertainty**: none was shown. A single precise number like "8.247 t" overstates confidence.

## 4. AI & innovation assessment

The original correctly said its insights were rule-based, but the product name still implies ML. **Our approach: be
honest and still be genuinely smart.** We added things that are both defensible and useful:

1. **Statistical anomaly detection** (robust z-score / MAD). It catches the October diesel-generator spike in the demo.
2. **Explainable insight engine**. Every finding prints the rule that fired, so judges can audit it.
3. **Auto-generated plain-language summary** of the footprint.
4. **Real optimisation**: exhaustive budget-constrained portfolio search that handles overlapping measures (two 10% cuts = 19%, not 20%).
5. **MACC chart (₹/tCO₂e)**: the tool consultants charge lakhs for, generated from the MSME's own bills.

Differentiators to pitch: *uncertainty ranges*, a *data-quality index*, *MACC + portfolio optimisation from your own bills*, and
*India finance-scheme hints* (SIDBI 4E, green loans, ZED).

## 5. UI/UX assessment

Original problems: the user had to know scopes and emission factors, the page list was long, and the jargon was heavy.
Fixes: **monthly quick-entry form** (type numbers from your bills; factor, unit and scope fill in automatically), a factor library
picker, an inline ledger editor, insight cards with a priority level, a "What to do next" panel on the overview, ₹ shown as L/Cr,
and the treemap removed.

## 6. Business viability

**Real pain**: buyer supply-chain questionnaires (BRSR Core value-chain reporting for top-listed companies), bank green-loan
applications, EU CBAM for steel/aluminium exporters, and rising energy costs. **The wedge is cost savings, not carbon.**
MSMEs pay for "save ₹8 lakh/yr" and tolerate the carbon reporting that comes with it.
Barriers: data entry effort, low trust in numbers, no auditor sign-off. Monetisation: freemium ledger → paid report
(₹2–5k) → B2B2SME (anchor buyers or banks pay to onboard their supplier base). That last channel is the most viable one.

## 7. Hackathon score

| Criterion | Original | Rebuild (estimate) | Why |
|---|---:|---:|---|
| Problem relevance | 16 | 17 | Strong MSME/India fit; the rebuild adds CBAM/BRSR/bank framing |
| Innovation | 9 | 15 | Was a sorted list; now MACC, portfolio optimisation, anomalies, uncertainty |
| Technical implementation | 11 | 16 | Was disconnected and untested; now modular, validated, persistent, tested |
| Business feasibility | 12 | 15 | Savings-led value proposition is now quantified from user data |
| Presentation / demo | 13 | 16 | Realistic 6-month demo with a built-in "story" (DG spike, steel hotspot) |
| **Total** | **61** | **79** | Remaining deductions: no real pilot, no OCR, single-user local storage |

## 8. Top 10 improvements (★ = done in this rebuild)

| Pri | Improvement | Effort | Impact |
|---|---|---|---|
| P0 ★ | Link the optimizer to ledger data (CO₂ and ₹ derived from annualised quantities × user prices) | M | Very high |
| P0 ★ | Remove the self-scoring Judge's Desk; replace it with an honest Data-quality page | S | High |
| P0 ★ | Sourced India factor library; auto scope/unit; CEA v20 grid factor | S | High |
| P0 ★ | Validated CSV import (period, scope, unit, negatives) + template | S | High |
| P0 ★ | Persistence (auto-save) + edit/delete rows + backup/restore | S | High |
| P1 ★ | Uncertainty ranges + data-quality index | M | High (credibility) |
| P1 ★ | Budget-constrained portfolio optimiser + MACC + NPV | M | Very high (innovation) |
| P1 ★ | Statistical anomaly detection + explainable insight rules | S | High |
| P1 ★ | Monthly quick-entry form, multi-lever scenario with target pathway, carbon intensity | M | High (UX) |
| P2 | Bill OCR (electricity/fuel invoice → quantity), multi-user DB, buyer-specific questionnaire export (BRSR Core / CBAM), state-level grid factors, real pilot with 2–3 MSMEs | L | High, post-hackathon |

## 9. Removed or simplified

- **Judge's Desk**: removed. Self-awarded scores hurt credibility. Its useful checks moved to *Data quality*.
- **Treemap**: removed (duplicated the top-sources chart).
- **"Factor coverage" KPI**: replaced by the Data-quality index.
- **Single-source scenario**: replaced by multi-lever scenario + pathway.

## 10. Roadmap

- **Before demo (done)**: everything marked ★ above.
- **Demo script (3 min)**: Load demo → Overview ("199 t, ±5%, steel and electricity dominate") → Insights ("caught a DG
  spike in October: grid outage") → Optimizer (MACC: "10 measures pay for themselves; a ₹10 L budget cuts about 46 t/yr and saves about ₹8.9 L/yr") →
  Scenario (target gap) → PDF report. End on: "From bills to a bank-ready action plan in 5 minutes."
- **Next 1–3 months**: bill OCR, PostgreSQL + login, CBAM/BRSR export templates, pilot with an industrial cluster/association.
