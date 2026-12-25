"""PDF management report."""
from __future__ import annotations

from datetime import date
from io import BytesIO
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .engine import Summary

TEAL = colors.HexColor("#0F766E")
GRID = colors.HexColor("#D5DEE8")


def _rupee(v: float) -> str:
    # Base-14 PDF fonts lack the ₹ glyph, so use "Rs".
    return f"Rs {v:,.0f}"


def _table(data, widths):
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), TEAL), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.4, GRID), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F3F7FA")]),
        ("ALIGN", (1, 1), (-1, -1), "RIGHT"), ("PADDING", (0, 0), (-1, -1), 5)]))
    return t


def build_pdf(s: Summary, calc: pd.DataFrame, business: str, industry: str, narrative_md: str,
              insights: list[dict], ranked: pd.DataFrame, portfolio: dict | None) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title="CarbonWise carbon report", author="CarbonWise AI")
    st = getSampleStyleSheet()
    st.add(ParagraphStyle("Brand", parent=st["Title"], textColor=TEAL, fontSize=22, leading=26, alignment=0))
    st.add(ParagraphStyle("H", parent=st["Heading2"], textColor=colors.HexColor("#0B1220"), spaceBefore=8))
    st.add(ParagraphStyle("Small", parent=st["BodyText"], fontSize=8.5, leading=12, textColor=colors.HexColor("#334155")))
    md = escape(narrative_md).replace("₹", "Rs ").replace("CO₂", "CO2")
    while "**" in md:
        md = md.replace("**", "<b>", 1).replace("**", "</b>", 1)

    story = [Paragraph("CarbonWise AI", st["Brand"]),
             Paragraph("MSME Carbon Footprint &amp; Action Report", st["Heading3"]),
             Paragraph(f"<b>{escape(business)}</b> · {escape(industry)} · Generated {date.today().isoformat()} · "
                       f"Periods {escape(str(calc.period.min()))} to {escape(str(calc.period.max()))}", st["Small"]),
             Spacer(1, 4 * mm),
             _table([["Total (period)", "Likely range", "Annualised", "Data quality"],
                     [f"{s.total_t:,.1f} tCO2e", f"{s.low_t:,.1f} - {s.high_t:,.1f} t", f"{s.annualised_t:,.0f} t/yr", f"{s.dq_index:.0f}/100"]],
                    [44 * mm] * 4),
             Spacer(1, 3 * mm), Paragraph(md, st["BodyText"]),
             Paragraph("Emissions by scope", st["H"]),
             _table([["Scope", "tCO2e", "Share"]] + [[r.scope, f"{r.emissions_kg / 1000:,.2f}", f"{r.emissions_kg / (s.total_kg or 1) * 100:.1f}%"]
                                                     for r in s.by_scope.itertuples()], [70 * mm, 45 * mm, 45 * mm]),
             Paragraph("Top emission sources", st["H"]),
             _table([["Source", "tCO2e", "Share"]] + [[escape(str(r.activity)).replace("–", "-"), f"{r.emissions_kg / 1000:,.2f}", f"{r.emissions_kg / (s.total_kg or 1) * 100:.1f}%"]
                                                      for r in s.by_activity.head(8).itertuples()], [90 * mm, 35 * mm, 35 * mm])]
    if insights:
        story.append(Paragraph("Key findings", st["H"]))
        for i in insights[:6]:
            story.append(Paragraph(f"• <b>{escape(i['title']).replace('₹', 'Rs ').replace('CO₂', 'CO2')}</b> — "
                                   f"{escape(i['detail']).replace('₹', 'Rs ').replace('CO₂', 'CO2').replace('≥', '>=')}", st["Small"]))
    if ranked is not None and not ranked.empty:
        story.append(Paragraph("Recommended green investments", st["H"]))
        top = ranked[ranked.Applicable].head(6)
        story.append(_table([["Measure", "Capex", "Saving/yr", "tCO2e/yr", "Payback"]] +
                            [[escape(r.Measure), _rupee(r.Capex_INR), _rupee(r.Annual_savings_INR), f"{r.Annual_CO2e_t:,.1f}",
                              f"{r.Payback_years:.1f} y" if r.Payback_years != float('inf') else "n/a"] for r in top.itertuples()],
                            [68 * mm, 27 * mm, 27 * mm, 20 * mm, 20 * mm]))
        if portfolio and portfolio.get("selected"):
            story.append(Spacer(1, 2 * mm))
            story.append(Paragraph(f"<b>Optimised portfolio</b> ({_rupee(portfolio['capex'])} capex): {escape(', '.join(portfolio['selected']))}. "
                                   f"Combined cut ≈ {portfolio['co2_t']:,.1f} tCO2e/yr, saving ≈ {_rupee(portfolio['savings'])}/yr.", st["Small"]))
    story += [Paragraph("Method, factors &amp; limitations", st["H"]),
              Paragraph("Emissions = activity quantity × emission factor (GHG Protocol, location-based Scope 2). Ranges combine factor "
                        "uncertainty and activity-data quality in quadrature; factor error is treated as shared within a source. Factors used:", st["Small"])]
    used = calc.drop_duplicates("activity")[["activity", "unit", "factor", "factor_source"]]
    story.append(_table([["Activity", "kg CO2e / unit", "Source"]] +
                        [[Paragraph(escape(str(r.activity)).replace("–", "-"), st["Small"]), f"{r.factor:g} / {escape(str(r.unit))}",
                          Paragraph(escape(str(r.factor_source)), st["Small"])] for r in used.itertuples()],
                        [50 * mm, 30 * mm, 90 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("This is an indicative management estimate, not an audited GHG inventory or statutory (e.g. BRSR) disclosure. "
                           "Investment figures are screening estimates; obtain vendor quotations and an energy audit before committing capital.",
                           st["Small"]))
    doc.build(story)
    return buf.getvalue()
