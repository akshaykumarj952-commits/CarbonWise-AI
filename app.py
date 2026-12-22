"""CarbonWise AI – carbon accounting & green-investment decisions for Indian MSMEs.

Run:  streamlit run app.py
"""
from __future__ import annotations

import html
import json
import math
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from carbonwise.engine import (LEDGER_COLUMNS, MEASURES, SCOPES, calculate, demo_ledger, detect_anomalies,
                               empty_ledger, evaluate_measures, generate_insights, intensity_metrics, make_row,
                               narrative, normalise_period, optimise_portfolio, quick_wins, share_summary, summarise, validate_import)
from carbonwise.factors import CUSTOM_KEY, DATA_QUALITY, DEFAULT_DQ, FACTORS, factor_label
from carbonwise.report import build_pdf

st.set_page_config(page_title="CarbonWise AI · MSME carbon intelligence", page_icon="🌿", layout="wide")

# ---------------------------------------------------------------- styling
INK, MUTED, CARD, LINE = "#E7EEF8", "#9AAAC0", "#111D2E", "#263A50"
TEAL, BLUE, AMBER, RED, GREY = "#36D6C5", "#6E9BFF", "#F6B85B", "#FF7B83", "#60758D"
SCOPE_COLORS = {"Scope 1": AMBER, "Scope 2": TEAL, "Scope 3": BLUE}

st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Manrope:wght@600;800&display=swap');
html, body, [class*="css"] {{ font-family:'DM Sans',sans-serif; }}
.stApp {{ background:radial-gradient(circle at 85% 0%,#142B3A 0%,#0B1220 42%); }}
[data-testid="stSidebar"] {{ background:#080F1B; border-right:1px solid {LINE}; }}
.block-container {{ padding-top:1.2rem; max-width:1450px; }}
.hero {{ background:linear-gradient(115deg,#14283D 0%,#123B4A 62%,#14665F 100%); border-radius:20px; padding:22px 28px; margin-bottom:18px; }}
.hero h1 {{ font-family:Manrope; font-size:27px; font-weight:800; margin:0 0 4px; color:#fff; }}
.hero p {{ color:#D8EBDD; margin:0; font-size:14px; }}
.eyebrow {{ text-transform:uppercase; letter-spacing:1.5px; font-size:10px; font-weight:800; color:#7DE7D8; margin-bottom:6px; }}
.section-title {{ font-family:Manrope; font-size:22px; font-weight:800; color:{INK}; margin:4px 0 2px; }}
.section-sub {{ color:{MUTED}; font-size:13px; margin-bottom:14px; }}
.metric {{ background:{CARD}; border:1px solid {LINE}; border-radius:16px; padding:15px 17px; min-height:112px; }}
.metric-label {{ color:{MUTED}; font-size:11px; font-weight:700; letter-spacing:.5px; }}
.metric-value {{ font-family:Manrope; font-size:25px; font-weight:800; color:{INK}; margin:6px 0 2px; }}
.metric-note {{ color:{MUTED}; font-size:11.5px; }}
.callout {{ border-left:4px solid {TEAL}; background:#132F3A; padding:12px 15px; border-radius:8px; color:{INK}; font-size:13.5px; margin:6px 0 12px; }}
.insight {{ background:{CARD}; border:1px solid {LINE}; border-radius:14px; padding:13px 16px; margin-bottom:10px; }}
.insight b {{ color:{INK}; }} .insight p {{ color:#C7D4E5; font-size:13px; margin:5px 0 4px; }}
.rule {{ color:{MUTED}; font-size:11px; font-family:monospace; }}
.pill {{ display:inline-block; border-radius:20px; padding:2px 9px; font-size:10px; font-weight:800; margin-right:6px; }}
.small-muted {{ color:{MUTED}; font-size:11px; }}
.win {{ background:linear-gradient(115deg,#132F3A,{CARD}); border:1px solid {TEAL}66; border-radius:16px; padding:16px 19px; margin-bottom:14px; min-height:112px; }}
.win-money {{ font-family:Manrope; font-size:19px; font-weight:800; color:{TEAL}; }}
.win-action {{ color:{INK}; font-size:14px; margin:2px 0 6px; }}
div.stButton > button, .stDownloadButton button {{ border-radius:10px; font-weight:700; }}
</style>""", unsafe_allow_html=True)

DATA_DIR = Path(__file__).parent / "data"
LEDGER_FILE, PROFILE_FILE = DATA_DIR / "ledger.csv", DATA_DIR / "profile.json"
DEFAULT_PROFILE = dict(business="Shree Ganesh Auto Components", industry="Auto components", city="Pune",
                       revenue_lakh=650.0, monthly_units=42000.0, unit_name="parts", discount_rate=10.0)


# ---------------------------------------------------------------- persistence
def save():
    DATA_DIR.mkdir(exist_ok=True)
    st.session_state.ledger[LEDGER_COLUMNS].to_csv(LEDGER_FILE, index=False)
    PROFILE_FILE.write_text(json.dumps(st.session_state.profile, indent=2))


def init_state():
    if "ledger" in st.session_state:
        return
    led = empty_ledger()
    if LEDGER_FILE.exists():
        try:
            led = pd.read_csv(LEDGER_FILE, dtype={"period": str}).reindex(columns=LEDGER_COLUMNS)
            led[["evidence", "factor_source"]] = led[["evidence", "factor_source"]].fillna("")
        except Exception:  # corrupt file – start fresh rather than crash the demo
            led = empty_ledger()
    st.session_state.ledger = led
    prof = dict(DEFAULT_PROFILE)
    if PROFILE_FILE.exists():
        try:
            prof.update(json.loads(PROFILE_FILE.read_text()))
        except Exception:
            pass
    st.session_state.profile = prof
    st.session_state.prices = {k: f.default_price_inr for k, f in FACTORS.items()}
    st.session_state.measures = MEASURES.copy()


init_state()
P = st.session_state.profile


def reset_onboarding():
    for k in ("onboard_step", "onboard_month", "onboard_finished"):
        st.session_state.pop(k, None)


def load_demo():
    reset_onboarding()
    st.session_state.ledger = demo_ledger()
    save()
    st.rerun()


def add_rows(rows: list[dict]):
    st.session_state.ledger = pd.concat([st.session_state.ledger, pd.DataFrame(rows, columns=LEDGER_COLUMNS)], ignore_index=True)
    save()


# ---------------------------------------------------------------- UI helpers
def esc(x) -> str:
    return html.escape(str(x))


def header(kicker, title, sub):
    st.markdown(f'<div class="eyebrow">{kicker}</div><div class="section-title">{title}</div><div class="section-sub">{sub}</div>',
                unsafe_allow_html=True)


def metric(label, value, note=""):
    st.markdown(f'<div class="metric"><div class="metric-label">{label}</div><div class="metric-value">{value}</div>'
                f'<div class="metric-note">{note}</div></div>', unsafe_allow_html=True)


def style(fig, h=330, legend=True):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=28, b=8), paper_bgcolor=CARD, plot_bgcolor=CARD, font_color=INK,
                      legend=dict(orientation="h", y=1.02, yanchor="bottom", x=1, xanchor="right", title_text="") if legend else None, showlegend=legend)
    fig.update_xaxes(gridcolor=LINE, zerolinecolor=LINE)
    fig.update_yaxes(gridcolor=LINE, zerolinecolor=LINE)
    return fig


def show(fig):
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})


def inr(v: float) -> str:
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "—"
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e7:
        return f"{sign}₹{v / 1e7:,.2f} Cr"
    if v >= 1e5:
        return f"{sign}₹{v / 1e5:,.2f} L"
    return f"{sign}₹{v:,.0f}"


LEVEL = {"high": (RED, "PRIORITY"), "medium": (AMBER, "WATCH"), "info": (BLUE, "NOTE")}


def insight_card(i):
    c, word = LEVEL[i["level"]]
    st.markdown(f'<div class="insight"><span class="pill" style="background:{c}22;color:{c}">{word}</span><b>{esc(i["title"])}</b>'
                f'<p>{esc(i["detail"])}</p><div class="rule">Rule fired: {esc(i["rule"])}</div></div>', unsafe_allow_html=True)


# ---------------------------------------------------------------- sidebar
PAGES = ["🏠 Overview", "📝 Add data", "💡 Insights", "💰 Investment optimizer", "🎯 Scenario planner",
         "✅ Data quality", "📄 Reports", "📚 Methodology"]
with st.sidebar:
    st.markdown("## 🌿 CarbonWise AI")
    st.caption("Carbon accounting & green-investment decisions for MSMEs")
    page = st.radio("Navigate", PAGES, label_visibility="collapsed")
    st.divider()
    with st.expander("🏭 Business profile", expanded=False):
        P["business"] = st.text_input("Business name", P["business"])
        P["industry"] = st.text_input("Industry", P["industry"])
        P["city"] = st.text_input("City / state", P["city"])
        P["revenue_lakh"] = st.number_input("Annual revenue (₹ lakh)", 0.0, value=float(P["revenue_lakh"]), step=10.0)
        P["monthly_units"] = st.number_input("Monthly production (units)", 0.0, value=float(P["monthly_units"]), step=100.0)
        P["unit_name"] = st.text_input("Unit name", P["unit_name"])
        if st.button("Save profile", width="stretch"):
            save()
            st.toast("Profile saved")
    c1, c2 = st.columns(2)
    if c1.button("Load demo", width="stretch", help="Six months of data for a sample auto-components unit"):
        load_demo()
    if c2.button("Clear data", width="stretch"):
        reset_onboarding()
        st.session_state.ledger = empty_ledger()
        save()
        st.rerun()
    st.caption("💾 Data auto-saves to the local `data/` folder.")

# ---------------------------------------------------------------- shared computation
calc = calculate(st.session_state.ledger)
S = summarise(calc)
anoms = detect_anomalies(calc)
insights = generate_insights(calc, S, anoms)
intens = intensity_metrics(S, P["revenue_lakh"], P["monthly_units"])
ranked = evaluate_measures(st.session_state.measures, S.annual_qty, st.session_state.prices, P["discount_rate"] / 100)

st.markdown(f'<div class="hero"><div class="eyebrow">Climate action, made practical</div><h1>Know your carbon. Cut your costs.</h1>'
            f'<p>{esc(P["business"])} · {esc(P["industry"])} · {esc(P["city"])}</p></div>', unsafe_allow_html=True)


def empty_state():
    st.info("No activity data yet. Open **🏠 Overview** for the guided setup, go to **📝 Add data**, or click **Load demo** in the sidebar.")


FUEL_KEYS = ["diesel_dg", "diesel_vehicle", "petrol_vehicle", "lpg"]


def onboarding(step: int):
    """First-run walkthrough. Each step saves straight to the ledger, so nothing is lost if the user leaves."""
    header("Welcome", "Let's find your carbon footprint", "Three short steps. Have your latest electricity bill and fuel records handy.")
    titles = ["Electricity bill", "Fuel use", "Your footprint"]
    for n, (col, title) in enumerate(zip(st.columns(3), titles), start=1):
        mark = "✅" if n < step else ("👉" if n == step else "○")
        col.markdown(f'<div class="insight"><div class="small-muted">STEP {n}</div><b>{mark} {title}</b></div>', unsafe_allow_html=True)

    this_month = st.session_state.get("onboard_month", date.today().strftime("%Y-%m"))
    with st.form(f"onboard_{step}"):
        st.markdown("#### Enter your latest electricity bill" if step == 1 else "#### Add your fuel use")
        c1, c2 = st.columns([1, 2])
        period = c1.text_input("Month (YYYY-MM)", this_month, key=f"ob_month_{step}")
        dq = c2.selectbox("How were these numbers obtained?", list(DATA_QUALITY), index=0, key=f"ob_dq_{step}")
        keys = ["grid_electricity"] if step == 1 else FUEL_KEYS
        vals = {k: col.number_input(f"{FACTORS[k].label} ({FACTORS[k].unit})", min_value=0.0, value=0.0, step=1.0, key=f"ob_{k}")
                for col, k in zip(st.columns(len(keys)), keys)}
        evidence = st.text_input("Evidence reference (bill no., invoice) – optional", key=f"ob_ev_{step}")
        b1, b2 = st.columns(2)
        go_next = b1.form_submit_button("Save and continue" if step == 1 else "See my footprint", type="primary", width="stretch")
        skip = b2.form_submit_button("I don't have this – skip", width="stretch")

    if go_next or skip:
        p = normalise_period(period)
        rows = [] if skip else [make_row(p, k, v, dq, evidence) for k, v in vals.items() if v > 0]
        if not skip and not p:
            st.error("Month must look like 2026-12.")
        elif not skip and not rows:
            st.warning("Enter a quantity, or skip this step.")
        elif step == 2 and not rows and st.session_state.ledger.empty:
            st.warning("There is nothing to show yet – enter at least one fuel quantity, or load the demo.")
        else:
            if rows:
                add_rows(rows)
                st.session_state.onboard_month = p
            st.session_state.onboard_step = 2 if step == 1 else "done"
            st.session_state.onboard_finished = step == 2
            st.rerun()

    st.caption("Just exploring? Load six months of sample data instead.")
    if st.button("Load demo", key="ob_demo"):
        load_demo()


# ================================================================ OVERVIEW
if page == PAGES[0]:
    step = st.session_state.get("onboard_step")
    if step == 2 or calc.empty:
        onboarding(2 if step == 2 else 1)
        st.stop()
    header("Command centre", "Your carbon footprint at a glance", "Every number below is calculated from your own bills and records.")
    if st.session_state.pop("onboard_finished", False):
        st.success("Step 3 of 3 done – here is your footprint. Add more months and sources under 📝 Add data to sharpen it.")
    wins = quick_wins(ranked, S.annual_qty)
    if not wins.empty:
        for col, r in zip(st.columns(len(wins)), wins.itertuples()):
            months = max(1, round(r.Payback_years * 12))
            payback = (f"{months} month{'s' if months > 1 else ''}" if r.Payback_years < 1
                       else f"{r.Payback_years:.1f} years")
            col.markdown(f'<div class="win"><div class="eyebrow">Quick win</div>'
                         f'<div class="win-money">You could save {inr(r.Annual_savings_INR)}/year</div>'
                         f'<div class="win-action">by doing: <b>{esc(r.Measure)}</b></div>'
                         f'<div class="metric-note">Invest {inr(r.Capex_INR)} · pays back in {payback} · '
                         f'also cuts {r.Annual_CO2e_t:,.1f} tCO₂e/yr</div></div>', unsafe_allow_html=True)
        st.caption("Screening estimates from your annualised use and the prices under 💰 Investment optimizer. Get vendor quotes before spending.")
    c = st.columns(4)
    with c[0]:
        metric("FOOTPRINT (RECORDED PERIOD)", f"{S.total_t:,.1f} tCO₂e", f"Likely range {S.low_t:,.1f}–{S.high_t:,.1f} t · {S.months} months")
    with c[1]:
        metric("ANNUALISED", f"{S.annualised_t:,.0f} t / yr",
               f"Last month {'+' if (S.mom_change_pct or 0) >= 0 else ''}{S.mom_change_pct or 0:.1f}% vs previous" if S.mom_change_pct is not None else "Need 2+ months for trend")
    with c[2]:
        if "per_unit" in intens:
            metric("CARBON INTENSITY", f"{intens['per_unit'] * 1000:,.0f} g / {esc(P['unit_name'][:-1] if P['unit_name'].endswith('s') else P['unit_name'])}",
                   f"{intens.get('per_lakh', 0):,.0f} kg per ₹ lakh revenue" if "per_lakh" in intens else "")
        else:
            metric("CARBON INTENSITY", "—", "Add revenue / production in Business profile")
    with c[3]:
        metric("DATA QUALITY INDEX", f"{S.dq_index:.0f} / 100", "Emissions-weighted evidence strength")

    st.markdown(f'<div class="callout">{narrative(S, esc(P["business"]), intens).replace("**", "")}</div>', unsafe_allow_html=True)

    if st.button("📲 Share Summary", help="A short WhatsApp-ready text for the latest recorded month"):
        st.session_state.show_share = not st.session_state.get("show_share", False)
    if st.session_state.get("show_share"):
        st.code(share_summary(calc, P["business"], wins), language=None, wrap_lines=True)
        st.caption("Use the copy icon at the top right of the box, then paste into WhatsApp.")

    a, b = st.columns([1.5, 1])
    with a:
        fig = px.bar(S.by_period_scope.assign(t=lambda d: d.emissions_kg / 1000), x="period", y="t", color="scope",
                     color_discrete_map=SCOPE_COLORS, category_orders={"scope": SCOPES},
                     labels={"period": "", "t": "tCO₂e"}, title="Monthly emissions by scope")
        show(style(fig))
    with b:
        fig = px.pie(S.by_scope, names="scope", values="emissions_kg", hole=.62, color="scope", color_discrete_map=SCOPE_COLORS,
                     title="Scope split")
        fig.update_traces(textinfo="percent+label", hovertemplate="%{label}: %{value:,.0f} kg<extra></extra>")
        show(style(fig, legend=False))
    a, b = st.columns([1.5, 1])
    with a:
        top = S.by_activity.head(8).assign(t=lambda d: d.emissions_kg / 1000).iloc[::-1]
        fig = px.bar(top, x="t", y="activity", orientation="h", labels={"t": "tCO₂e", "activity": ""}, title="Biggest sources")
        fig.update_traces(marker_color=TEAL, text=top.t.map(lambda v: f"{v:,.1f} t"), textposition="outside")
        show(style(fig, legend=False))
    with b:
        st.markdown("#### What to do next")
        for i in insights[:2]:
            insight_card(i)
        best = ranked[ranked.Applicable].head(1)
        if not best.empty:
            r = best.iloc[0]
            st.markdown(f'<div class="insight"><span class="pill" style="background:{TEAL}22;color:{TEAL}">TOP INVESTMENT</span>'
                        f'<b>{esc(r.Measure)}</b><p>Cuts ≈ {r.Annual_CO2e_t:,.1f} tCO₂e/yr and saves ≈ {inr(r.Annual_savings_INR)}/yr; '
                        f'pays back in {r.Payback_years:.1f} years.</p></div>', unsafe_allow_html=True)

# ================================================================ ADD DATA
elif page == PAGES[1]:
    header("Measure", "Add activity data", "Enter monthly bills in one go, add a single record, or import a spreadsheet.")
    t1, t2, t3, t4 = st.tabs(["⚡ Monthly quick entry", "➕ Single record", "📤 Import CSV", "📋 Ledger (edit / delete)"])

    with t1:
        st.caption("Fill only what applies – blank fields are skipped. Units and emission factors are filled in automatically.")
        with st.form("quick", clear_on_submit=True):
            c1, c2 = st.columns([1, 2])
            period = c1.text_input("Month (YYYY-MM)", date.today().strftime("%Y-%m"))
            dq = c2.selectbox("How were these numbers obtained?", list(DATA_QUALITY), index=0,
                              help="\n".join(f"{k}: {v['help']}" for k, v in DATA_QUALITY.items()))
            quick_keys = ["grid_electricity", "solar_captive", "diesel_dg", "diesel_vehicle", "petrol_vehicle", "lpg",
                          "png", "corrugated_box", "plastic_film", "road_freight",
                          "water_municipal", "waste_landfill", "air_domestic", "welding_co2"]
            vals = {}
            cols = st.columns(5)
            for i, k in enumerate(quick_keys):
                vals[k] = cols[i % 5].number_input(f"{FACTORS[k].label} ({FACTORS[k].unit})", min_value=0.0, value=0.0, step=1.0, key=f"q_{k}")
            evidence = st.text_input("Evidence reference (bill no., invoice, log book)")
            if st.form_submit_button("Add this month", type="primary", width="stretch"):
                p = normalise_period(period)
                rows = [make_row(p, k, v, dq, evidence) for k, v in vals.items() if v > 0]
                if not p:
                    st.error("Month must look like 2026-12.")
                elif not rows:
                    st.warning("Enter at least one quantity.")
                else:
                    add_rows(rows)
                    st.success(f"Added {len(rows)} records for {p}.")

    with t2:
        lib = st.selectbox("Emission source", list(FACTORS) + [CUSTOM_KEY], format_func=lambda k: (
            f"{FACTORS[k].label} · {FACTORS[k].scope} · {FACTORS[k].kg_co2e_per_unit:g} kg/{FACTORS[k].unit}" if k in FACTORS else "✏️ Custom source (enter my own factor)"))
        with st.form("single", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            period = c1.text_input("Month (YYYY-MM)", date.today().strftime("%Y-%m"))
            qty = c2.number_input(f"Quantity ({FACTORS[lib].unit if lib in FACTORS else 'units'})", min_value=0.0, step=1.0)
            dq = c3.selectbox("Data quality", list(DATA_QUALITY), index=list(DATA_QUALITY).index(DEFAULT_DQ))
            custom = {}
            if lib == CUSTOM_KEY:
                d1, d2, d3, d4 = st.columns(4)
                custom["activity"] = d1.text_input("Activity name")
                custom["scope"] = d2.selectbox("Scope", SCOPES)
                custom["unit"] = d3.text_input("Unit", "kg")
                custom["factor"] = d4.number_input("Factor (kg CO₂e / unit)", min_value=0.0, step=0.001, format="%.4f")
                custom["factor_source"] = st.text_input("Factor source (publication, supplier EPD…)")
            else:
                st.caption(f"Source: {FACTORS[lib].source}" + (f" · {FACTORS[lib].note}" if FACTORS[lib].note else ""))
            evidence = st.text_input("Evidence reference")
            if st.form_submit_button("Add record", type="primary"):
                p = normalise_period(period)
                if not p or qty <= 0 or (lib == CUSTOM_KEY and (not custom["activity"].strip() or custom["factor"] <= 0)):
                    st.error("Check the month format, quantity > 0, and (for custom sources) name and factor.")
                else:
                    add_rows([make_row(p, lib, qty, dq, evidence, **custom)])
                    st.success("Record added.")

    with t3:
        st.markdown("Use the **library format** (`period, factor_key, quantity, data_quality, evidence`) – factors fill in automatically – "
                    "or the **custom format** (`period, activity, scope, quantity, unit, factor, factor_source`). Both can be mixed.")
        template = pd.DataFrame([
            dict(period="2026-12", factor_key="grid_electricity", activity="", scope="", quantity=18000, unit="kWh", factor="", factor_source="", data_quality="Metered / invoice", evidence="Bill #123"),
            dict(period="2026-12", factor_key="", activity="Aluminium ingots", scope="Scope 3", quantity=500, unit="kg", factor=8.6, factor_source="Supplier EPD 2025", data_quality="Metered / invoice", evidence="PO 456"),
        ])
        st.download_button("⬇️ Download CSV template", template.to_csv(index=False).encode(), "carbonwise_template.csv", "text/csv")
        with st.expander("Valid factor_key values"):
            st.dataframe(pd.DataFrame([(k, f.label, f.unit, f.scope) for k, f in FACTORS.items()], columns=["factor_key", "Source", "Unit", "Scope"]),
                         hide_index=True, width="stretch")
        up = st.file_uploader("Upload CSV", type=["csv"])
        if up is not None:
            try:
                clean, problems = validate_import(pd.read_csv(up))
            except Exception as ex:
                clean, problems = empty_ledger(), [f"Could not read file: {ex}"]
            if problems:
                st.warning(f"{len(problems)} row(s) need attention and will be skipped:")
                st.code("\n".join(problems[:25]))
            if not clean.empty:
                st.success(f"{len(clean)} valid rows ready.")
                st.dataframe(clean, hide_index=True, width="stretch", height=220)
                if st.button("Confirm import", type="primary"):
                    add_rows(clean.to_dict("records"))
                    st.success("Imported.")
                    st.rerun()

    with t4:
        if st.session_state.ledger.empty:
            st.info("No records yet.")
        else:
            st.caption("Edit quantities or data quality inline. Select rows and press Delete to remove them. Click **Save changes** when done.")
            edited = st.data_editor(st.session_state.ledger, num_rows="dynamic", hide_index=True, width="stretch", key="ledger_editor",
                                    disabled=["factor_key", "scope", "unit", "factor", "factor_source"],
                                    column_config={"data_quality": st.column_config.SelectboxColumn("data_quality", options=list(DATA_QUALITY)),
                                                   "quantity": st.column_config.NumberColumn("quantity", min_value=0)})
            c1, c2 = st.columns([1, 4])
            if c1.button("Save changes", type="primary"):
                st.session_state.ledger = edited.dropna(subset=["period"]).reset_index(drop=True)
                save()
                st.rerun()
            c2.download_button("⬇️ Download ledger CSV", calc.to_csv(index=False).encode(), "carbonwise_ledger.csv", "text/csv")

# ================================================================ INSIGHTS
elif page == PAGES[2]:
    header("Understand", "Insights & hotspots",
           "Transparent analysis: rule-based checks plus statistical anomaly detection. Every insight shows the rule that produced it.")
    if calc.empty:
        empty_state()
        st.stop()
    st.markdown(f'<div class="callout">{narrative(S, esc(P["business"]), intens).replace("**", "")}</div>', unsafe_allow_html=True)
    a, b = st.columns([1, 1])
    with a:
        st.markdown("#### Findings")
        for i in insights:
            insight_card(i)
        if not insights:
            st.success("No issues flagged by the current rules.")
    with b:
        st.markdown("#### Pareto: which few sources matter most")
        par = S.by_activity.copy()
        par["cum"] = par.emissions_kg.cumsum() / S.total_kg * 100
        fig = go.Figure()
        fig.add_bar(x=par.activity, y=par.emissions_kg / 1000, name="tCO₂e", marker_color=TEAL)
        fig.add_scatter(x=par.activity, y=par.cum, name="Cumulative %", yaxis="y2", mode="lines+markers", line=dict(color=AMBER, width=3))
        fig.add_hline(y=80, yref="y2", line_dash="dot", line_color=GREY)
        fig.update_layout(yaxis=dict(title="tCO₂e"), yaxis2=dict(title="Cumulative %", overlaying="y", side="right", range=[0, 105], showgrid=False))
        show(style(fig, 380))
        n80 = int((par.cum < 80).sum()) + 1
        st.caption(f"{n80} of {len(par)} sources make up 80% of your footprint – focus there.")

    st.markdown("#### Anomaly detection")
    if anoms.empty:
        st.caption("No unusual months detected (needs ≥ 4 months per source; robust z-score threshold |z| ≥ 3).")
    else:
        sel = st.selectbox("Flagged source", anoms.activity.unique())
        series = calc[calc.activity == sel].groupby("period").quantity.sum().reset_index()
        flagged = anoms[anoms.activity == sel]
        fig = px.line(series, x="period", y="quantity", markers=True, labels={"quantity": calc[calc.activity == sel].unit.iloc[0], "period": ""})
        fig.update_traces(line_color=TEAL)
        fig.add_hline(y=flagged.expected.iloc[0], line_dash="dot", line_color=GREY, annotation_text="typical (median)")
        fig.add_scatter(x=flagged.period, y=flagged.quantity, mode="markers", marker=dict(size=16, color=RED, symbol="x"), name="Anomaly")
        show(style(fig, 300))
        st.dataframe(anoms.round(1), hide_index=True, width="stretch")

# ================================================================ INVESTMENT OPTIMIZER
elif page == PAGES[3]:
    header("Turn insight into action", "Green investment optimizer",
           "Carbon cuts and ₹ savings are calculated from YOUR annualised consumption and prices – not fixed guesses.")
    if calc.empty:
        empty_state()
        st.stop()
    with st.expander("⚙️ Assumptions – prices, discount rate, measure library", expanded=False):
        c1, c2 = st.columns([1, 2])
        with c1:
            P["discount_rate"] = st.slider("Discount rate (cost of capital, %)", 0.0, 20.0, float(P["discount_rate"]), 0.5)
            st.markdown("**Prices you pay (₹ per unit)**")
            used_keys = [k for k in S.annual_qty if k in FACTORS and FACTORS[k].default_price_inr > 0]
            for k in used_keys:
                st.session_state.prices[k] = st.number_input(f"{FACTORS[k].label} (₹/{FACTORS[k].unit})", 0.0,
                                                             value=float(st.session_state.prices[k]), key=f"price_{k}")
        with c2:
            st.markdown("**Measure library** – edit capex, % reduction, lifetime; add your own rows. `Kind` = pct (% of source) or abs (units/yr).")
            st.session_state.measures = st.data_editor(st.session_state.measures, num_rows="dynamic", hide_index=True, width="stretch",
                                                       column_config={"Kind": st.column_config.SelectboxColumn(options=["pct", "abs"]),
                                                                      "Capex_INR": st.column_config.NumberColumn(format="₹%d")})
        ranked = evaluate_measures(st.session_state.measures, S.annual_qty, st.session_state.prices, P["discount_rate"] / 100)

    w1, w2, w3 = st.columns(3)
    wc = w1.slider("Weight: carbon cut", 0, 100, 45)
    ws = w2.slider("Weight: annual savings", 0, 100, 35)
    wp = w3.slider("Weight: fast payback", 0, 100, 20)
    ranked = evaluate_measures(st.session_state.measures, S.annual_qty, st.session_state.prices, P["discount_rate"] / 100, (wc, ws, wp))
    app_ = ranked[ranked.Applicable]
    if app_.empty:
        st.warning("None of the measures apply to the sources in your ledger.")
        st.stop()

    st.markdown("#### Ranked opportunities")
    tbl = app_[["Measure", "Capex_INR", "Annual_savings_INR", "Annual_CO2e_t", "Payback_years", "NPV_INR", "Abatement_cost_INR_per_t", "Score", "Finance_hint"]].copy()
    tbl["Payback_years"] = tbl.Payback_years.replace(math.inf, None)
    st.dataframe(tbl, hide_index=True, width="stretch", column_config={
        "Capex_INR": st.column_config.NumberColumn("Capex", format="₹%,.0f"),
        "Annual_savings_INR": st.column_config.NumberColumn("Net saving / yr", format="₹%,.0f"),
        "Annual_CO2e_t": st.column_config.NumberColumn("tCO₂e cut / yr", format="%.1f"),
        "Payback_years": st.column_config.NumberColumn("Payback (yrs)", format="%.1f"),
        "NPV_INR": st.column_config.NumberColumn("NPV (lifetime)", format="₹%,.0f"),
        "Abatement_cost_INR_per_t": st.column_config.NumberColumn("₹ per tCO₂e", format="%,.0f", help="Negative = the measure makes money for every tonne it saves"),
        "Score": st.column_config.ProgressColumn("Priority", min_value=0, max_value=100, format="%.0f"),
        "Finance_hint": "Finance / scheme"})

    a, b = st.columns([1.3, 1])
    with a:
        st.markdown("#### Marginal abatement cost curve (MACC)")
        mac = app_[app_.Annual_CO2e_t > 0].sort_values("Abatement_cost_INR_per_t").copy()
        mac["x1"] = mac.Annual_CO2e_t.cumsum()
        mac["x0"] = mac.x1 - mac.Annual_CO2e_t
        fig = go.Figure()
        for r in mac.itertuples():
            fig.add_bar(x=[(r.x0 + r.x1) / 2], y=[r.Abatement_cost_INR_per_t], width=[r.Annual_CO2e_t * 0.97], name=r.Measure,
                        marker_color=TEAL if r.Abatement_cost_INR_per_t < 0 else RED,
                        hovertemplate=f"<b>{esc(r.Measure)}</b><br>{r.Annual_CO2e_t:.1f} tCO₂e/yr<br>₹{r.Abatement_cost_INR_per_t:,.0f} per t<extra></extra>")
        fig.update_layout(xaxis_title="Cumulative tCO₂e cut per year", yaxis_title="₹ per tCO₂e (negative = profit)", bargap=0)
        show(style(fig, 380, legend=False))
        st.caption("Each bar is one measure: width = tonnes saved per year, height = lifetime cost per tonne. Bars below zero pay for themselves.")
    with b:
        st.markdown("#### Budget-constrained portfolio")
        budget = st.slider("Capex budget (₹ lakh)", 1, 50, 10) * 1e5
        obj = st.radio("Optimise for", ["Max carbon cut", "Max financial return (NPV)"], horizontal=True)
        maxpb = st.slider("Maximum acceptable payback (years)", 1, 10, 5)
        port = optimise_portfolio(ranked, S.annual_qty, budget, "co2" if obj.startswith("Max carbon") else "npv", maxpb)
        st.session_state.portfolio = port
        if port["selected"]:
            k1, k2 = st.columns(2)
            with k1:
                metric("CARBON CUT", f"{port['co2_t']:,.1f} t/yr", f"{port['co2_t'] / S.annualised_t * 100:.1f}% of annual footprint")
            with k2:
                metric("NET SAVING", f"{inr(port['savings'])}/yr", f"Capex {inr(port['capex'])} · NPV {inr(port['npv'])}")
            st.markdown("**Selected measures**")
            for m in port["selected"]:
                st.markdown(f"✅ {m}")
            st.caption("Exhaustive search over all combinations. Overlapping measures on the same source are combined multiplicatively, so savings aren't double-counted.")
        else:
            st.warning("No measure fits this budget and payback limit.")

# ================================================================ SCENARIO PLANNER
elif page == PAGES[4]:
    header("Plan the change", "Scenario planner", "Combine several changes, include business growth, and test them against a reduction target.")
    if calc.empty:
        empty_state()
        st.stop()
    base = S.by_activity.copy()
    base["annual_t"] = base.emissions_kg / S.months * 12 / 1000
    c1, c2 = st.columns([1, 1.4])
    with c1:
        growth = st.slider("Expected production growth per year (%)", -10, 30, 8)
        st.markdown("**Reduction levers (% cut per source)**")
        cuts = {}
        for r in base.head(6).itertuples():
            cuts[r.activity] = st.slider(f"{r.activity} · {r.annual_t:,.0f} t/yr", 0, 100, 0, 5, key=f"cut_{r.activity}")
    total_base = base.annual_t.sum()
    saved = {a: base.set_index("activity").annual_t[a] * v / 100 for a, v in cuts.items() if v > 0}
    after = total_base - sum(saved.values())
    with c2:
        k1, k2, k3 = st.columns(3)
        with k1:
            metric("BASELINE", f"{total_base:,.0f} t/yr", "Annualised")
        with k2:
            metric("AFTER LEVERS", f"{after:,.0f} t/yr", f"-{(1 - after / total_base) * 100:.1f}%" if total_base else "")
        with k3:
            metric("AVOIDED", f"{total_base - after:,.0f} t/yr", "At today's production")
        fig = go.Figure(go.Waterfall(x=["Baseline"] + list(saved) + ["Scenario"], measure=["absolute"] + ["relative"] * len(saved) + ["total"],
                                     y=[total_base] + [-v for v in saved.values()] + [0],
                                     decreasing=dict(marker_color=TEAL), totals=dict(marker_color=BLUE), increasing=dict(marker_color=RED),
                                     connector=dict(line=dict(color=LINE))))
        fig.update_layout(yaxis_title="tCO₂e / year", title="Where the reduction comes from")
        show(style(fig, 330, legend=False))

    st.markdown("#### 5-year pathway vs. target")
    t1, t2 = st.columns([1, 3])
    target_pct = t1.slider("Target: cut absolute emissions by (%)", 0, 80, 30, 5)
    years = t1.slider("…within (years)", 2, 10, 5)
    start = int(S.latest_period[:4]) if S.latest_period else date.today().year
    yrs = list(range(start, start + years + 1))
    bau = [total_base * (1 + growth / 100) ** i for i in range(len(yrs))]
    ramp = [min(1.0, i / 2) for i in range(len(yrs))]  # levers phase in over 2 years
    scen = [b * (1 - (1 - after / total_base) * r) if total_base else 0 for b, r in zip(bau, ramp)]
    target = [total_base * (1 - target_pct / 100 * i / years) for i in range(len(yrs))]
    fig = go.Figure()
    fig.add_scatter(x=yrs, y=bau, name="Business as usual", line=dict(color=GREY, dash="dot"))
    fig.add_scatter(x=yrs, y=scen, name="With your levers", line=dict(color=TEAL, width=3), fill="tonexty", fillcolor="rgba(54,214,197,.10)")
    fig.add_scatter(x=yrs, y=target, name=f"Target (-{target_pct}%)", line=dict(color=AMBER, dash="dash"))
    show(style(fig, 330))
    gap = scen[-1] - target[-1]
    with t2:
        pass
    if gap > 0:
        st.warning(f"Gap to target in {yrs[-1]}: **{gap:,.0f} tCO₂e/yr**. Add levers or check the Investment optimizer for more options.")
    else:
        st.success(f"Your levers meet the target in {yrs[-1]} with {abs(gap):,.0f} t/yr to spare.")
    st.caption("Assumes emissions scale with production and levers phase in over two years. Linear model: no rebound effects or grid decarbonisation.")

# ================================================================ DATA QUALITY
elif page == PAGES[5]:
    header("Trust", "Data quality & completeness", "How much you can rely on these numbers – and what to fix first.")
    if calc.empty:
        empty_state()
        st.stop()
    c = st.columns(4)
    no_ev = int((calc.evidence.fillna("").astype(str).str.strip() == "").sum())
    with c[0]:
        metric("DATA QUALITY INDEX", f"{S.dq_index:.0f}/100", "Emissions-weighted")
    with c[1]:
        metric("UNCERTAINTY", f"± {S.uncertainty_kg / S.total_kg * 100:.1f}%", f"± {S.uncertainty_kg / 1000:,.1f} tCO₂e")
    with c[2]:
        metric("RECORDS WITHOUT EVIDENCE", f"{no_ev}", f"of {len(calc)} records")
    with c[3]:
        metric("CUSTOM FACTORS", f"{int((calc.factor_key == CUSTOM_KEY).sum())}", "Not from the reference library")
    a, b = st.columns(2)
    with a:
        dq = calc.groupby("data_quality", as_index=False).emissions_kg.sum()
        fig = px.bar(dq, x="data_quality", y="emissions_kg", labels={"data_quality": "", "emissions_kg": "kg CO₂e"},
                     title="Emissions by evidence type", category_orders={"data_quality": list(DATA_QUALITY)},
                     color="data_quality", color_discrete_sequence=[TEAL, BLUE, AMBER, RED])
        show(style(fig, legend=False))
    with b:
        u = calc.groupby("activity", as_index=False).uncertainty_kg.apply(lambda x: (x ** 2).sum())
        u["share"] = u.uncertainty_kg / u.uncertainty_kg.sum() * 100
        u = u.sort_values("share").tail(6)
        fig = px.bar(u, x="share", y="activity", orientation="h", labels={"share": "% of total uncertainty", "activity": ""},
                     title="Fix these first: biggest sources of uncertainty")
        fig.update_traces(marker_color=AMBER)
        show(style(fig, legend=False))
    st.markdown("#### Completeness checklist")
    checks = [
        ("At least 3 months of data", S.months >= 3),
        ("12 months of data (needed for an annual inventory)", S.months >= 12),
        ("Scope 1 recorded (fuels, refrigerants)", calc[calc.scope == "Scope 1"].shape[0] > 0),
        ("Scope 2 recorded (electricity)", calc[calc.scope == "Scope 2"].shape[0] > 0),
        ("At least 2 Scope 3 categories (materials, freight…)", calc[calc.scope == "Scope 3"].factor_key.nunique() >= 2),
        ("Refrigerant top-ups checked", calc.factor_key.isin(["r32", "r410a"]).any()),
        ("Every record has an evidence reference", no_ev == 0),
        ("Revenue / production entered (for intensity)", bool(intens)),
    ]
    cc = st.columns(2)
    for i, (label, ok) in enumerate(checks):
        cc[i % 2].markdown(("✅ " if ok else "⚠️ ") + label)

# ================================================================ REPORTS
elif page == PAGES[6]:
    header("Export & share", "Reports", "A bank- and buyer-ready summary of your footprint and action plan.")
    if calc.empty:
        empty_state()
        st.stop()
    port = st.session_state.get("portfolio") or optimise_portfolio(ranked, S.annual_qty, 10e5, "co2", 5)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("**📄 PDF management report**")
        st.caption("Footprint, range, scope split, findings, investment plan, factor sources.")
        if st.button("Generate PDF", type="primary"):
            st.session_state.pdf = build_pdf(S, calc, P["business"], P["industry"], narrative(S, P["business"], intens), insights, ranked, port)
        if "pdf" in st.session_state:
            st.download_button("⬇️ Download PDF", st.session_state.pdf, f"CarbonWise_Report_{date.today()}.pdf", "application/pdf")
    with c2:
        st.markdown("**📊 Detailed emissions data**")
        st.caption("Every record with factor, source, emissions and uncertainty.")
        st.download_button("⬇️ Download CSV", calc.to_csv(index=False).encode(), "carbonwise_emissions_detail.csv", "text/csv")
    with c3:
        st.markdown("**💾 Workspace backup**")
        st.caption("Save or restore ledger + profile as one file.")
        st.download_button("⬇️ Backup (JSON)", json.dumps({"profile": P, "ledger": st.session_state.ledger.to_dict("records")}, default=str).encode(),
                           "carbonwise_workspace.json", "application/json")
        rest = st.file_uploader("Restore backup", type=["json"], label_visibility="collapsed")
        if rest is not None and st.button("Restore"):
            try:
                data = json.load(rest)
                st.session_state.profile.update(data.get("profile", {}))
                st.session_state.ledger = pd.DataFrame(data["ledger"]).reindex(columns=LEDGER_COLUMNS)
                reset_onboarding()
                save()
                st.rerun()
            except Exception as ex:
                st.error(f"Invalid backup file: {ex}")
    st.markdown("#### Preview")
    st.markdown(narrative(S, P["business"], intens))

# ================================================================ METHODOLOGY
elif page == PAGES[7]:
    header("Transparency", "Methodology & emission factors", "What we calculate, how, and what we don't claim.")
    st.markdown("""
**Formula.** `Emissions (kg CO₂e) = Activity quantity × Emission factor` – the GHG Protocol activity-based method.

**Scopes.** Scope 1 = fuels burned on site and in owned vehicles, plus refrigerant leaks. Scope 2 = purchased grid electricity
(location-based, CEA national grid factor). Scope 3 = purchased materials, packaging, inbound freight, business travel,
water supply and landfill waste (screening only).

**Uncertainty.** Each record combines the factor's uncertainty with the activity-data quality tier
(metered ±5%, calculated ±15%, estimated ±30%, proxy ±50%) as √(a² + b²). Records are combined in quadrature assuming independent errors.

**Data-quality index.** Emissions-weighted average of tier scores (metered = 100, calculated = 75, estimated = 45, proxy = 20).

**Anomalies.** Robust z-score per source: z = 0.6745 × (x − median) / MAD; flagged at |z| ≥ 3 and ≥ 20% from the median, with ≥ 4 months of data.

**Investment maths.** Carbon cut = annualised quantity × reduction × factor. Net saving = reduced quantity × your price − added O&M.
NPV at your discount rate over the measure's life; abatement cost = −NPV ÷ lifetime tCO₂e. The portfolio optimizer tests every
combination within the budget and combines overlapping measures multiplicatively.

**What this is *not*.** Not an audited GHG inventory, BRSR filing, or CBAM declaration. "AI" in this product means transparent
rule-based analysis and statistical anomaly detection – there is no trained black-box model.
""")
    st.markdown("#### Emission factor library")
    st.dataframe(pd.DataFrame([dict(Source=f.label, Scope=f.scope, Unit=f.unit, **{"kg CO₂e / unit": f.kg_co2e_per_unit},
                                    **{"± %": f.factor_uncertainty_pct}, Reference=f.source, Note=f.note) for f in FACTORS.values()]),
                 hide_index=True, width="stretch")
    st.caption("Confirm factors against the latest edition of each source before formal reporting. CEA publishes an updated grid factor annually.")

st.divider()
st.markdown('<div class="small-muted">CarbonWise AI · Indicative management estimates · Verify factors and evidence before compliance use.</div>',
            unsafe_allow_html=True)
