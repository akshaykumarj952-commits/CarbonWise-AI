"""Calculation engine for CarbonWise. Pure functions, no Streamlit, so it can be unit-tested."""
from __future__ import annotations

import itertools
import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .factors import CUSTOM_KEY, DATA_QUALITY, DEFAULT_DQ, FACTORS

LEDGER_COLUMNS = ["period", "factor_key", "activity", "scope", "quantity", "unit",
                  "factor", "factor_source", "data_quality", "evidence"]
SCOPES = ["Scope 1", "Scope 2", "Scope 3"]
CUSTOM_FACTOR_UNCERTAINTY = 40.0
MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july",
               "august", "september", "october", "november", "december"]


def empty_ledger() -> pd.DataFrame:
    return pd.DataFrame(columns=LEDGER_COLUMNS)


# ---------------------------------------------------------------------------
# Row construction & validation
# ---------------------------------------------------------------------------
def make_row(period: str, factor_key: str, quantity: float, data_quality: str = DEFAULT_DQ,
             evidence: str = "", activity: str | None = None, scope: str | None = None,
             unit: str | None = None, factor: float | None = None, factor_source: str | None = None) -> dict:
    """Build one ledger row. Library factors fill scope/unit/factor/source automatically."""
    if factor_key in FACTORS:
        f = FACTORS[factor_key]
        return dict(period=period, factor_key=factor_key, activity=activity or f.label, scope=f.scope,
                    quantity=float(quantity), unit=f.unit, factor=f.kg_co2e_per_unit,
                    factor_source=f.source, data_quality=data_quality, evidence=evidence)
    return dict(period=period, factor_key=CUSTOM_KEY, activity=activity or "Custom activity",
                scope=scope or "Scope 3", quantity=float(quantity), unit=unit or "unit",
                factor=float(factor or 0), factor_source=factor_source or "User-entered (unverified)",
                data_quality=data_quality, evidence=evidence)


def normalise_period(value) -> str | None:
    """Accept 2026-07, 2026/7, Jul-26, July 2026, 07/2026, 2026-07-05, 05-07-2026 (day first) -> 'YYYY-MM'."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    s = str(value).strip()

    def ym(year: int, month: int) -> str | None:
        return f"{year:04d}-{month:02d}" if 1990 <= year <= 2100 and 1 <= month <= 12 else None

    # Year-first dates are unambiguous; never let day-first parsing swap their month and day.
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})(?:[-/.](\d{1,2}))?(?:[ T].*)?", s):
        if m.group(3) and not 1 <= int(m.group(3)) <= 31:
            return None
        return ym(int(m.group(1)), int(m.group(2)))
    if m := re.fullmatch(r"(\d{1,2})[-/.](\d{4})", s):
        return ym(int(m.group(2)), int(m.group(1)))
    # Month name + year: "Jul-26" means July 2026, not day 26 or year 1.
    if m := re.fullmatch(r"([A-Za-z]{3,9})\.?[\s\-/']*(\d{4}|\d{2})", s):
        name = m.group(1).lower()
        for n, full in enumerate(MONTH_NAMES, start=1):
            if full.startswith(name) or (name == "sept" and n == 9):
                year = int(m.group(2))
                return ym(year + 2000 if year < 100 else year, n)
        return None
    try:
        ts = pd.to_datetime(s, dayfirst=True)
        return ym(ts.year, ts.month)
    except (ValueError, TypeError, OverflowError):
        return None


def normalise_scope(value) -> str | None:
    s = str(value).strip().lower().replace(" ", "")
    for n in ("1", "2", "3"):
        if s in (n, f"scope{n}", f"s{n}"):
            return f"Scope {n}"
    return None


def validate_import(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Validate an uploaded CSV. Returns (clean rows, human-readable problems).

    Two accepted shapes:
      * Library rows: period, factor_key, quantity [, data_quality, evidence]
      * Custom rows:  period, activity, scope, quantity, unit, factor [, factor_source, ...]
    """
    df = raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    problems: list[str] = []
    if "period" not in df or "quantity" not in df:
        return empty_ledger(), ["CSV must contain at least 'period' and 'quantity' columns."]
    rows = []
    for i, r in df.iterrows():
        line = i + 2  # header is line 1
        period = normalise_period(r.get("period"))
        if not period:
            problems.append(f"Line {line}: unreadable period '{r.get('period')}' (use YYYY-MM).")
            continue
        qty = pd.to_numeric(r.get("quantity"), errors="coerce")
        if pd.isna(qty) or qty < 0:
            problems.append(f"Line {line}: quantity must be a number ≥ 0.")
            continue
        dq = r.get("data_quality", "")
        dq = "" if pd.isna(dq) else str(dq).strip()
        dq = dq if dq in DATA_QUALITY else DEFAULT_DQ
        evidence = "" if pd.isna(r.get("evidence", "")) else str(r.get("evidence", ""))
        key = r.get("factor_key", "")
        key = "" if pd.isna(key) else str(key).strip()
        if key in FACTORS:
            unit = r.get("unit", "")
            unit = "" if pd.isna(unit) else str(unit).strip()
            if unit and unit.lower() != FACTORS[key].unit.lower():
                problems.append(f"Line {line}: unit '{unit}' does not match {key} ({FACTORS[key].unit}); row skipped.")
                continue
            rows.append(make_row(period, key, qty, dq, evidence,
                                 activity=(str(r["activity"]) if "activity" in df and pd.notna(r.get("activity")) else None)))
            continue
        scope = normalise_scope(r.get("scope", ""))
        factor = pd.to_numeric(r.get("factor"), errors="coerce")
        activity = r.get("activity")
        if not scope or pd.isna(factor) or factor < 0 or pd.isna(activity):
            problems.append(f"Line {line}: needs a known factor_key, or activity + scope (1/2/3) + factor ≥ 0.")
            continue
        rows.append(make_row(period, CUSTOM_KEY, qty, dq, evidence, activity=str(activity), scope=scope,
                             unit=str(r.get("unit", "unit")), factor=float(factor),
                             factor_source=(str(r["factor_source"]) if "factor_source" in df and pd.notna(r.get("factor_source")) else None)))
    return (pd.DataFrame(rows, columns=LEDGER_COLUMNS) if rows else empty_ledger()), problems


# ---------------------------------------------------------------------------
# Core calculation
# ---------------------------------------------------------------------------
def calculate(ledger: pd.DataFrame) -> pd.DataFrame:
    """Emissions = activity quantity × emission factor, plus per-row uncertainty."""
    out = ledger.copy()
    if out.empty:
        for c in ["emissions_kg", "uncertainty_pct", "uncertainty_kg", "dq_score"]:
            out[c] = pd.Series(dtype=float)
        return out
    out["quantity"] = pd.to_numeric(out["quantity"], errors="coerce").fillna(0.0)
    out["factor"] = pd.to_numeric(out["factor"], errors="coerce").fillna(0.0)
    out["data_quality"] = out["data_quality"].where(out["data_quality"].isin(list(DATA_QUALITY)), DEFAULT_DQ)
    out["emissions_kg"] = out["quantity"] * out["factor"]
    f_unc = out["factor_key"].map(lambda k: FACTORS[k].factor_uncertainty_pct if k in FACTORS else CUSTOM_FACTOR_UNCERTAINTY)
    d_unc = out["data_quality"].map(lambda d: DATA_QUALITY[d]["uncertainty_pct"])
    out["uncertainty_pct"] = np.sqrt(f_unc.astype(float) ** 2 + d_unc.astype(float) ** 2)
    out["uncertainty_kg"] = out["emissions_kg"] * out["uncertainty_pct"] / 100
    out["dq_score"] = out["data_quality"].map(lambda d: DATA_QUALITY[d]["score"])
    return out


@dataclass
class Summary:
    total_kg: float
    uncertainty_kg: float
    months: int
    annualised_t: float
    by_scope: pd.DataFrame
    by_activity: pd.DataFrame
    by_period: pd.DataFrame
    by_period_scope: pd.DataFrame
    dq_index: float          # 0-100, emissions-weighted
    latest_period: str | None
    mom_change_pct: float | None
    annual_qty: dict = field(default_factory=dict)   # factor_key -> annualised quantity

    @property
    def total_t(self) -> float:
        return self.total_kg / 1000

    @property
    def low_t(self) -> float:
        return max(0.0, (self.total_kg - self.uncertainty_kg) / 1000)

    @property
    def high_t(self) -> float:
        return (self.total_kg + self.uncertainty_kg) / 1000


def _follows(previous: str, latest: str) -> bool:
    """True when `previous` is the calendar month right before `latest`."""
    try:
        return str(pd.Period(latest, freq="M") - 1) == str(previous)
    except ValueError:
        return False


def source_variance(calc: pd.DataFrame) -> pd.DataFrame:
    """Uncertainty variance (kg²) of each emission source.

    An emission-factor error is the same on every row that uses that factor, so it applies to the
    source's summed emissions. Activity-data errors are independent from row to row.
    """
    rows = []
    custom = calc.factor_key == CUSTOM_KEY
    keys = [calc.factor_key, calc.activity.where(custom, ""), calc.factor.where(custom, 0.0)]
    for (key, _, _), g in calc.groupby(keys, sort=False, dropna=False):
        f_pct = FACTORS[key].factor_uncertainty_pct if key in FACTORS else CUSTOM_FACTOR_UNCERTAINTY
        d_pct = g.data_quality.map(lambda d: DATA_QUALITY[d]["uncertainty_pct"]).astype(float)
        variance = (g.emissions_kg.sum() * f_pct / 100) ** 2 + ((g.emissions_kg * d_pct / 100) ** 2).sum()
        rows.append(dict(activity=g.activity.iloc[0], variance=float(variance)))
    return pd.DataFrame(rows, columns=["activity", "variance"])


def summarise(calc: pd.DataFrame) -> Summary:
    if calc.empty:
        e = pd.DataFrame
        return Summary(0, 0, 0, 0, e(columns=["scope", "emissions_kg"]), e(columns=["activity", "factor_key", "emissions_kg"]),
                       e(columns=["period", "emissions_kg"]), e(columns=["period", "scope", "emissions_kg"]), 0, None, None, {})
    total = float(calc.emissions_kg.sum())
    # Different sources are independent: combine them in quadrature.
    unc = float(np.sqrt(source_variance(calc).variance.sum()))
    months = int(calc.period.nunique())
    by_scope = (calc.groupby("scope", as_index=False).emissions_kg.sum()
                .set_index("scope").reindex(SCOPES, fill_value=0).reset_index())
    by_activity = (calc.groupby(["activity", "factor_key"], as_index=False).emissions_kg.sum()
                   .sort_values("emissions_kg", ascending=False).reset_index(drop=True))
    by_period = calc.groupby("period", as_index=False).emissions_kg.sum().sort_values("period")
    by_ps = calc.groupby(["period", "scope"], as_index=False).emissions_kg.sum()
    dq = float((calc.dq_score * calc.emissions_kg).sum() / total * 100) if total > 0 else float(calc.dq_score.mean() * 100)
    mom = None
    if len(by_period) >= 2 and _follows(by_period.period.iloc[-2], by_period.period.iloc[-1]):
        prev, last = by_period.emissions_kg.iloc[-2], by_period.emissions_kg.iloc[-1]
        mom = float((last - prev) / prev * 100) if prev else None
    annual_qty = (calc.groupby("factor_key").quantity.sum() / max(months, 1) * 12).to_dict()
    return Summary(total, unc, months, total / max(months, 1) * 12 / 1000, by_scope, by_activity, by_period,
                   by_ps, dq, by_period.period.iloc[-1], mom, annual_qty)


# ---------------------------------------------------------------------------
# Statistical anomaly detection (robust z-score on each source's monthly series)
# ---------------------------------------------------------------------------
def detect_anomalies(calc: pd.DataFrame, threshold: float = 3.0, min_dev_pct: float = 20.0) -> pd.DataFrame:
    cols = ["period", "activity", "quantity", "unit", "expected", "deviation_pct", "robust_z"]
    if calc.empty:
        return pd.DataFrame(columns=cols)
    found = []
    for (activity, unit), g in calc.groupby(["activity", "unit"]):
        s = g.groupby("period").quantity.sum().sort_index()
        if len(s) < 4:
            continue
        med = float(s.median())
        mad = float((s - med).abs().median())
        mean_ad = float((s - med).abs().mean())
        if med == 0 or mean_ad == 0:
            continue
        for period, q in s.items():
            # MAD is 0 when most months are identical; Iglewicz & Hoaglin then use the mean deviation.
            z = 0.6745 * (q - med) / mad if mad > 0 else (q - med) / (1.253314 * mean_ad)
            if abs(z) >= threshold and abs(q - med) / med * 100 >= min_dev_pct:
                found.append(dict(period=period, activity=activity, quantity=q, unit=unit, expected=med,
                                  deviation_pct=(q - med) / med * 100, robust_z=z))
    return pd.DataFrame(found, columns=cols).sort_values("robust_z", key=abs, ascending=False) if found else pd.DataFrame(columns=cols)


# ---------------------------------------------------------------------------
# Rule-based insight engine (transparent: each insight states the rule that fired)
# ---------------------------------------------------------------------------
def generate_insights(calc: pd.DataFrame, s: Summary, anomalies: pd.DataFrame) -> list[dict]:
    if calc.empty or s.total_kg <= 0:
        return []
    out: list[dict] = []
    share = lambda keys: float(calc[calc.factor_key.isin(keys)].emissions_kg.sum() / s.total_kg * 100)

    top = s.by_activity.iloc[0]
    top_share = top.emissions_kg / s.total_kg * 100
    if top_share >= 40:
        out.append(dict(level="high", title=f"{top.activity} drives {top_share:.0f}% of your footprint",
                        detail="One source dominates. Any reduction here moves the total more than everything else combined.",
                        rule="Top source ≥ 40% of total"))
    grid = share(["grid_electricity"])
    if grid >= 35:
        out.append(dict(level="high", title=f"Grid electricity is {grid:.0f}% of emissions – solar & efficiency first",
                        detail="Check sanctioned load vs. contract demand, power factor penalties and idle loads. Rooftop solar under net/gross metering, "
                               "or green open access (Green Energy Open Access Rules 2022, ≥100 kW), can cut both cost and Scope 2.",
                        rule="Grid electricity ≥ 35% of total"))
    dg = share(["diesel_dg"])
    if dg >= 8:
        out.append(dict(level="medium", title=f"Diesel generator use is {dg:.0f}% of emissions",
                        detail="DG power typically costs ₹25–35/kWh vs ₹7–10/kWh from the grid. Log running hours, fix auto-start logic, and evaluate a "
                               "solar + battery backup for critical loads.",
                        rule="DG diesel ≥ 8% of total"))
    fug = share(["r32", "r410a"])
    if fug > 0:
        out.append(dict(level="medium", title=f"Refrigerant leaks add {fug:.1f}% to your footprint",
                        detail=f"Each kg of R-410A leaked ≈ {FACTORS['r410a'].kg_co2e_per_unit / 1000:.1f} tCO₂e. A leak-check AMC and better brazing is usually the cheapest tonne you can cut.",
                        rule="Any refrigerant top-up recorded"))
    s3_cats = calc[calc.scope == "Scope 3"].factor_key.nunique()
    if s3_cats < 2:
        out.append(dict(level="info", title="Scope 3 coverage is thin",
                        detail="Large buyers increasingly ask suppliers for purchased-goods and freight data. Add your top 3 purchased materials and inbound freight.",
                        rule="Fewer than 2 Scope 3 sources recorded"))
    low_dq = float(calc[calc.data_quality.isin(["Estimated", "Proxy / spend-based"])].emissions_kg.sum() / s.total_kg * 100)
    if low_dq >= 25:
        out.append(dict(level="medium", title=f"{low_dq:.0f}% of emissions rest on estimates",
                        detail="Upload or reference the underlying bills/invoices to tighten the uncertainty range before sharing numbers with a buyer or bank.",
                        rule="Estimated + proxy rows ≥ 25% of emissions"))
    for a in anomalies.head(3).itertuples():
        direction = "above" if a.deviation_pct > 0 else "below"
        out.append(dict(level="medium", title=f"Unusual {a.activity} in {a.period}: {abs(a.deviation_pct):.0f}% {direction} normal",
                        detail=f"Recorded {a.quantity:,.0f} {a.unit} vs. a typical {a.expected:,.0f} {a.unit}. Check for a data-entry error, "
                               "an outage, or an operational change.",
                        rule=f"Robust z-score {a.robust_z:+.1f} (|z| ≥ 3)"))
    if s.mom_change_pct is not None and abs(s.mom_change_pct) >= 10:
        word = "rose" if s.mom_change_pct > 0 else "fell"
        out.append(dict(level="info", title=f"Emissions {word} {abs(s.mom_change_pct):.0f}% in {s.latest_period}",
                        detail="Compare against production volume before drawing conclusions – intensity matters more than absolute totals.",
                        rule="Month-on-month change ≥ 10%"))
    return out


def narrative(s: Summary, business: str, intensity: dict) -> str:
    if s.total_kg <= 0:
        return "No activity data yet."
    top = s.by_activity.iloc[0]
    sc = s.by_scope.set_index("scope").emissions_kg
    parts = [f"Over {s.months} month(s), {business} emitted an estimated **{s.total_t:,.1f} tCO₂e** "
             f"(likely range {s.low_t:,.1f}–{s.high_t:,.1f} t), which annualises to about **{s.annualised_t:,.0f} tCO₂e/year**.",
             f"The largest source is **{top.activity}** ({top.emissions_kg / s.total_kg * 100:.0f}%). "
             f"Scope split: S1 {sc.get('Scope 1', 0) / s.total_kg * 100:.0f}% · S2 {sc.get('Scope 2', 0) / s.total_kg * 100:.0f}% · "
             f"S3 {sc.get('Scope 3', 0) / s.total_kg * 100:.0f}%."]
    if intensity.get("per_lakh"):
        parts.append(f"Carbon intensity is **{intensity['per_lakh']:,.1f} kg CO₂e per ₹ lakh of revenue**.")
    parts.append(f"Data-quality index: **{s.dq_index:.0f}/100**.")
    return " ".join(parts)


def intensity_metrics(s: Summary, annual_revenue_lakh: float, monthly_units: float) -> dict:
    out = {}
    if annual_revenue_lakh > 0:
        out["per_lakh"] = s.annualised_t * 1000 / annual_revenue_lakh
    if monthly_units > 0 and s.months:
        out["per_unit"] = s.total_kg / s.months / monthly_units
    return out


# ---------------------------------------------------------------------------
# Green investment optimiser
# ---------------------------------------------------------------------------
MEASURES = pd.DataFrame([
    # name, targets, kind, value, capex, annual O&M, life, finance/scheme hint
    ["LED lighting retrofit", "grid_electricity", "pct", 6.0, 85_000, 0, 10, "Often eligible under SIDBI 4E / EESL schemes"],
    ["IE3 motors + VFDs on pumps/fans", "grid_electricity", "pct", 10.0, 220_000, 2_000, 15, "SIDBI 4E; BEE SME programme energy audits"],
    ["Compressed-air leak programme", "grid_electricity", "pct", 4.0, 25_000, 5_000, 5, "Low-cost; no finance needed"],
    ["Rooftop solar 50 kWp", "grid_electricity", "abs", 70_000, 2_100_000, 15_000, 25, "Accelerated depreciation; green loans (SIDBI, SBI Surya Shakti)"],
    ["DG auto-start fix & maintenance", "diesel_dg", "pct", 15.0, 30_000, 4_000, 5, "Low-cost"],
    ["Solar + battery backup for critical loads", "diesel_dg", "pct", 60.0, 900_000, 10_000, 12, "Green loan / CGTMSE-backed credit"],
    ["Fleet telematics & route planning", "diesel_vehicle,petrol_vehicle", "pct", 10.0, 45_000, 12_000, 4, "Low-cost"],
    ["Refrigerant leak-check AMC", "r32,r410a", "pct", 50.0, 20_000, 12_000, 5, "Low-cost"],
    ["Packaging lightweighting", "corrugated_box,plastic_film,packaging_mixed", "pct", 15.0, 40_000, 0, 5, "Supplier co-design"],
    ["Inbound freight consolidation", "road_freight", "pct", 15.0, 15_000, 0, 5, "Supplier scheduling"],
    ["Material yield / scrap reduction", "steel", "pct", 3.0, 60_000, 0, 5, "Lean / ZED certification support"],
], columns=["Measure", "Targets", "Kind", "Value", "Capex_INR", "OandM_INR", "Life_years", "Finance_hint"])


def _annuity(rate: float, years: float) -> float:
    if years <= 0:
        return 0.0
    return years if rate == 0 else (1 - (1 + rate) ** -years) / rate


def evaluate_measures(measures: pd.DataFrame, annual_qty: dict, prices: dict, discount_rate: float,
                      weights: tuple[float, float, float] = (0.45, 0.35, 0.20)) -> pd.DataFrame:
    """Derive every measure's CO2 and ₹ impact from the business's *own* annualised ledger data."""
    rows = []
    for m in measures.itertuples(index=False):
        targets = [t.strip() for t in str(m.Targets).split(",") if t.strip()]
        base = {t: float(annual_qty.get(t, 0.0)) for t in targets}
        base_total = sum(base.values())
        if base_total <= 0:
            frac = 0.0
        elif m.Kind == "abs":
            frac = min(float(m.Value), base_total) / base_total
        else:
            frac = min(max(float(m.Value), 0.0), 100.0) / 100
        reduced = {t: q * frac for t, q in base.items()}
        co2_t = sum(q * FACTORS[t].kg_co2e_per_unit for t, q in reduced.items() if t in FACTORS) / 1000
        unit_prices = {t: float(prices.get(t, FACTORS[t].default_price_inr if t in FACTORS else 0)) for t in targets}
        gross = sum(q * unit_prices[t] for t, q in reduced.items())
        net = gross - float(m.OandM_INR)
        capex = float(m.Capex_INR)
        life = float(m.Life_years)
        payback = capex / net if net > 0 else math.inf
        annuity = _annuity(discount_rate, life)
        npv = -capex + net * annuity
        lifetime_t = co2_t * life
        # Levelised ₹ per tCO2e (negative = saves money): money and tonnes are discounted alike.
        mac = -npv / (co2_t * annuity) if co2_t > 0 and annuity > 0 else math.nan
        rows.append(dict(Measure=m.Measure, Targets=m.Targets, Applicable=base_total > 0, Reduction_frac=frac,
                         Capex_INR=capex, Annual_savings_INR=net, Annual_CO2e_t=co2_t, Payback_years=payback,
                         NPV_INR=npv, Abatement_cost_INR_per_t=mac, Lifetime_CO2e_t=lifetime_t,
                         Life_years=life, Finance_hint=m.Finance_hint, Kind=m.Kind, OandM_INR=float(m.OandM_INR),
                         Annuity=annuity, Reduced_qty=reduced, Unit_prices=unit_prices))
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    w_co2, w_sav, w_pay = weights
    wsum = (w_co2 + w_sav + w_pay) or 1
    co2_n = df.Annual_CO2e_t / (df.Annual_CO2e_t.max() or 1)
    sav_n = df.Annual_savings_INR.clip(lower=0) / (df.Annual_savings_INR.clip(lower=0).max() or 1)
    pay_n = (1 - (df.Payback_years / df.Life_years)).clip(lower=0, upper=1).fillna(0)
    df["Score"] = ((w_co2 * co2_n + w_sav * sav_n + w_pay * pay_n) / wsum * 100).where(df.Applicable, 0.0)
    return df.sort_values("Score", ascending=False).reset_index(drop=True)


def optimise_portfolio(evaluated: pd.DataFrame, annual_qty: dict, budget_inr: float,
                       objective: str = "co2", max_payback: float | None = None) -> dict:
    """Exhaustive search for the best set of measures within a capex budget.

    Overlapping percentage measures on the same source are combined multiplicatively (two 10% cuts
    on electricity = 19%, not 20%). Fixed-quantity measures (e.g. solar kWh) are then taken off what
    is left. Savings come from the combined quantities and prices; O&M is charged in full.
    """
    cand = evaluated[evaluated.Applicable & (evaluated.Annual_CO2e_t > 0)].copy()
    if max_payback is not None:
        cand = cand[cand.Payback_years <= max_payback]
    cand = cand[cand.Capex_INR <= budget_inr].reset_index(drop=True)
    if len(cand) > 16:   # keep search tractable: 2^16 = 65k combos
        cand = cand.nlargest(16, "Score").reset_index(drop=True)
    best = dict(selected=[], co2_t=0.0, capex=0.0, savings=0.0, npv=0.0)
    if cand.empty:
        return best
    items = cand.to_dict("records")
    for r in range(1, len(items) + 1):
        for combo in itertools.combinations(items, r):
            capex = float(sum(m["Capex_INR"] for m in combo))
            if capex > budget_inr:
                continue
            cut, co2, savings, npv = _combine(combo, annual_qty)
            npv -= capex
            if objective != "co2" and npv <= 0:
                continue   # doing nothing is better than losing money
            value = co2 if objective == "co2" else npv
            best_value = best["co2_t"] if objective == "co2" else best["npv"]
            if not best["selected"] or value > best_value + 1e-9 or (abs(value - best_value) <= 1e-9 and capex < best["capex"]):
                best = dict(selected=[m["Measure"] for m in combo], co2_t=co2, capex=capex, savings=savings, npv=npv)
    return best


def _combine(combo, annual_qty: dict) -> tuple[dict, float, float, float]:
    """Joint effect of several measures: (quantity cut, tCO2e, net ₹/yr, present value of net savings)."""
    targets = {t for m in combo for t in m["Reduced_qty"]}
    left = {t: float(annual_qty.get(t, 0.0)) for t in targets}
    for m in combo:
        if m["Kind"] != "abs":
            for t in m["Reduced_qty"]:
                left[t] *= 1 - m["Reduction_frac"]
    for m in combo:
        if m["Kind"] == "abs":
            available = sum(left[t] for t in m["Reduced_qty"])
            if available > 0:
                share = min(sum(m["Reduced_qty"].values()), available) / available
                for t in m["Reduced_qty"]:
                    left[t] *= 1 - share
    cut = {t: float(annual_qty.get(t, 0.0)) - left[t] for t in targets}
    co2 = sum(q * FACTORS[t].kg_co2e_per_unit for t, q in cut.items() if t in FACTORS) / 1000
    standalone = {t: sum(m["Reduced_qty"].get(t, 0.0) for m in combo) for t in targets}
    savings = present_value = 0.0
    for m in combo:
        gross = sum(q * m["Unit_prices"][t] * (cut[t] / standalone[t]) for t, q in m["Reduced_qty"].items() if standalone[t])
        net = gross - m["OandM_INR"]
        savings += net
        present_value += net * m["Annuity"]
    return cut, float(co2), float(savings), float(present_value)


QUICK_WIN_BUDGET_INR = 100_000.0
QUICK_WIN_MAX_PAYBACK_YEARS = 2.0


def quick_wins(evaluated: pd.DataFrame, annual_qty: dict, n: int = 2) -> pd.DataFrame:
    """Low-capex, fast-payback measures, biggest ₹ saving first.

    Candidates come from the portfolio optimiser (best NPV within a small budget and short payback).
    """
    if evaluated.empty:
        return evaluated
    port = optimise_portfolio(evaluated, annual_qty, QUICK_WIN_BUDGET_INR, "npv", QUICK_WIN_MAX_PAYBACK_YEARS)
    wins = evaluated[evaluated.Measure.isin(port["selected"]) & (evaluated.Annual_savings_INR > 0)]
    return wins.sort_values("Annual_savings_INR", ascending=False).head(n)


def _short_inr(v: float) -> str:
    if v >= 1e7:
        return f"₹{v / 1e7:.1f}Cr"
    if v >= 1e5:
        return f"₹{v / 1e5:.1f}L"
    if v >= 1e3:
        return f"₹{v / 1e3:.0f}K"
    return f"₹{v:.0f}"


def share_summary(calc: pd.DataFrame, business: str, wins: pd.DataFrame) -> str:
    """One-line plain-text summary of the latest recorded month, for WhatsApp.

    Footprint, top source and data quality describe that month; the saving is annual.
    Month-on-month is shown only when the calendar month before it has data.
    """
    if calc.empty:
        return ""
    latest = str(calc.period.max())
    month = calc[calc.period == latest]
    s = summarise(month)
    when = pd.Period(latest, freq="M")
    head = f"{' '.join(str(business).split())} — {when.strftime('%b %Y')}: {s.total_t:,.1f} tCO₂e"
    prev_kg = float(calc[calc.period == str(when - 1)].emissions_kg.sum())
    if prev_kg > 0:
        head += f", {(s.total_kg - prev_kg) / prev_kg * 100:+.0f}% MoM"
    parts = [head]
    if s.total_kg > 0:
        top = s.by_activity.groupby("activity").emissions_kg.sum()
        parts.append(f"Top source: {top.idxmax()} ({top.max() / s.total_kg * 100:.0f}%)")
    parts.append(f"DQ: {s.dq_index:.0f}/100")
    if not wins.empty:
        w = wins.iloc[0]
        parts.append(f"Top saving: {w.Measure} — save {_short_inr(w.Annual_savings_INR)}/yr (estimate)")
    return ". ".join(parts) + "."


# ---------------------------------------------------------------------------
# Demo data – a 6-month record of a realistic small auto-components unit
# ---------------------------------------------------------------------------
def demo_ledger() -> pd.DataFrame:
    months = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    elec = [18200, 18900, 17600, 19400, 18800, 17900]
    solar = [0, 0, 0, 0, 0, 0]
    dg = [380, 410, 365, 1350, 420, 395]           # October: grid outages -> DG spike (anomaly)
    dveh = [520, 540, 505, 560, 530, 515]
    petrol = [140, 150, 135, 155, 145, 140]
    lpg = [190, 195, 185, 200, 190, 185]
    box = [1400, 1450, 1380, 1520, 1480, 1420]
    film = [210, 220, 205, 230, 225, 215]
    steel = [4200, 4350, 4100, 4500, 4400, 4250]
    freight = [21000, 22000, 20500, 23000, 22400, 21300]
    rows = []
    for i, p in enumerate(months):
        rows += [
            make_row(p, "grid_electricity", elec[i], "Metered / invoice", f"MSEDCL bill {p}"),
            make_row(p, "diesel_dg", dg[i], "Metered / invoice", "Fuel purchase invoices"),
            make_row(p, "diesel_vehicle", dveh[i], "Calculated from records", "Vehicle fuel log"),
            make_row(p, "petrol_vehicle", petrol[i], "Calculated from records", "Vehicle fuel log"),
            make_row(p, "lpg", lpg[i], "Metered / invoice", "Cylinder delivery challans"),
            make_row(p, "corrugated_box", box[i], "Metered / invoice", "Purchase orders"),
            make_row(p, "plastic_film", film[i], "Estimated", "Store-keeper estimate"),
            make_row(p, "steel", steel[i], "Metered / invoice", "GRN / weighbridge slips"),
            make_row(p, "road_freight", freight[i], "Estimated", "Tonnage × supplier distance"),
        ]
        if solar[i]:
            rows.append(make_row(p, "solar_captive", solar[i], "Metered / invoice", "Inverter log"))
    rows.append(make_row("2026-09", "r410a", 3.5, "Metered / invoice", "AC service report"))
    return pd.DataFrame(rows, columns=LEDGER_COLUMNS)
