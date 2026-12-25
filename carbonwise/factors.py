"""Emission-factor library for India-focused MSME carbon screening.

Every factor carries its unit, GHG scope, source, and an uncertainty band so the
app can show *where a number came from* and *how much to trust it*.

IMPORTANT: these are reference values for screening and management estimates.
Before formal disclosure (BRSR, CDP, bank ESG questionnaires, CBAM), confirm each
factor against the latest edition of the cited source.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Factor:
    key: str
    label: str
    category: str          # Electricity / Fuel / Fugitive / Freight / Materials / Travel
    scope: str             # "Scope 1" | "Scope 2" | "Scope 3"
    unit: str
    kg_co2e_per_unit: float
    source: str
    factor_uncertainty_pct: float  # +/- % uncertainty of the factor itself
    default_price_inr: float       # typical price per unit (for savings maths); editable in-app
    note: str = ""


FACTORS: dict[str, Factor] = {f.key: f for f in [
    # ---- Scope 2 -------------------------------------------------------
    Factor("grid_electricity", "Grid electricity", "Electricity", "Scope 2", "kWh", 0.675,
           "CEA CO2 Baseline Database v22.0 (FY2025-26), all-India weighted average incl. renewables", 10, 8.5,
           "Location-based. Generation-side factor; T&D losses are not added."),
    Factor("solar_captive", "Rooftop solar (own use)", "Electricity", "Scope 2", "kWh", 0.0,
           "Zero operational emissions for self-generated renewable power", 0, 0.0,
           "Record so solar share is visible; adds no emissions."),
    # ---- Scope 1: stationary & mobile combustion -------------------------
    Factor("diesel_dg", "Diesel – DG set / boiler", "Fuel", "Scope 1", "litre", 2.68,
           "IPCC 2006 default (74.1 tCO2/TJ, NCV 43 TJ/Gg, 0.84 kg/L)", 5, 90.0),
    Factor("diesel_vehicle", "Diesel – company vehicles", "Fuel", "Scope 1", "litre", 2.68,
           "IPCC 2006 default (74.1 tCO2/TJ, NCV 43 TJ/Gg, 0.84 kg/L)", 5, 90.0),
    Factor("petrol_vehicle", "Petrol – company vehicles", "Fuel", "Scope 1", "litre", 2.29,
           "IPCC 2006 default (69.3 tCO2/TJ, NCV 44.3 TJ/Gg, 0.745 kg/L)", 5, 103.0),
    Factor("lpg", "LPG (commercial cylinders)", "Fuel", "Scope 1", "kg", 2.98,
           "IPCC 2006 default (63.1 tCO2/TJ, NCV 47.3 TJ/Gg)", 5, 95.0),
    Factor("png", "Piped natural gas (PNG)", "Fuel", "Scope 1", "scm", 2.045,
           "UK DESNZ/DEFRA 2024 conversion factors (natural gas, per m3)", 8, 55.0),
    Factor("coal", "Coal – Indian non-coking", "Fuel", "Scope 1", "kg", 1.76,
           "IPCC 2006 bituminous (94.6 tCO2/TJ) x typical Indian NCV ~18.6 MJ/kg", 20, 9.0,
           "Indian coal quality varies widely; use supplier GCV where available."),
    # ---- Scope 1: fugitive ---------------------------------------------
    Factor("r32", "Refrigerant R-32 top-up", "Fugitive", "Scope 1", "kg", 677.0,
           "IPCC AR5 100-yr GWP", 10, 900.0, "Top-up quantity ≈ leaked quantity."),
    Factor("r410a", "Refrigerant R-410A top-up", "Fugitive", "Scope 1", "kg", 1924.0,
           "IPCC AR5 100-yr GWP", 10, 1100.0, "Top-up quantity ≈ leaked quantity."),
    # ---- Scope 3 -------------------------------------------------------
    Factor("road_freight", "Inbound road freight (truck)", "Freight", "Scope 3", "tonne-km", 0.0975,
           "UK DESNZ/DEFRA 2024, all HGVs average laden (proxy for Indian HCV)", 30, 3.5,
           "Indian HCV fleet factors are not officially published; treat as a proxy."),
    Factor("rail_freight", "Inbound rail freight", "Freight", "Scope 3", "tonne-km", 0.028,
           "UK DESNZ/DEFRA 2024, freight train (proxy)", 30, 1.5),
    Factor("corrugated_box", "Corrugated boxes / paperboard", "Materials", "Scope 3", "kg", 1.19,
           "UK DESNZ/DEFRA 2024 material use – paper & board (primary)", 30, 45.0),
    Factor("plastic_film", "Plastic packaging film (LDPE)", "Materials", "Scope 3", "kg", 2.96,
           "UK DESNZ/DEFRA 2024 material use – LDPE/LLDPE incl. forming (primary)", 30, 140.0),
    Factor("packaging_mixed", "Packaging – mixed / unknown", "Materials", "Scope 3", "kg", 1.20,
           "Screening estimate (blend of paper & plastic)", 50, 70.0),
    Factor("steel", "Purchased steel", "Materials", "Scope 3", "kg", 2.50,
           "Screening estimate for Indian BF-BOF steel (worldsteel range 2.0-2.6)", 30, 65.0),
    Factor("car_travel", "Business travel – car / taxi", "Travel", "Scope 3", "km", 0.17,
           "UK DESNZ/DEFRA 2024 average car (proxy)", 25, 14.0),
    Factor("air_domestic", "Business travel – domestic flight", "Travel", "Scope 3", "passenger-km", 0.273,
           "UK DESNZ/DEFRA 2024 domestic flight, average passenger, with radiative forcing (proxy)", 25, 6.0,
           "Includes radiative forcing (the higher, recommended figure)."),
    Factor("water_municipal", "Water – municipal supply", "Water", "Scope 3", "kL", 0.344,
           "Screening estimate (CEA/CPHEEO-based assumption, not a published factor)", 50, 50.0,
           "1 kL = 1 cubic metre. Depends heavily on local pumping and treatment."),
    Factor("waste_landfill", "Waste sent to landfill", "Waste", "Scope 3", "kg", 0.58,
           "Screening estimate after IPCC 2006 defaults for India (not a single published factor)", 50, 3.0,
           "Varies with waste composition and landfill management."),
    # ---- Scope 1: process gases ------------------------------------------
    Factor("welding_co2", "Welding gas (CO2 shielding)", "Process gas", "Scope 1", "kg", 1.0,
           "Direct release: 1 kg of CO2 used = 1 kg emitted", 5, 40.0,
           "For argon/CO2 mixes, enter only the CO2 weight."),
]}

CUSTOM_KEY = "custom"

# Data-quality tiers of the *activity data* (how the quantity was obtained).
DATA_QUALITY: dict[str, dict] = {
    "Metered / invoice": {"uncertainty_pct": 5, "score": 1.0,
                           "help": "Read from a bill, invoice, meter or weighbridge slip."},
    "Calculated from records": {"uncertainty_pct": 15, "score": 0.75,
                                 "help": "Derived from logs, e.g. running hours × rated consumption."},
    "Estimated": {"uncertainty_pct": 30, "score": 0.45,
                  "help": "Informed estimate by staff; no supporting document yet."},
    "Proxy / spend-based": {"uncertainty_pct": 50, "score": 0.2,
                            "help": "Back-calculated from money spent or an industry average."},
}
DEFAULT_DQ = "Calculated from records"


def factor_options() -> list[str]:
    return list(FACTORS.keys()) + [CUSTOM_KEY]


def factor_label(key: str) -> str:
    return FACTORS[key].label if key in FACTORS else "Custom factor"
