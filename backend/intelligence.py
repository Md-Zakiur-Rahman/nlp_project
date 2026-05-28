"""
intelligence.py
===============
Operational disaster response intelligence generation.
All column references use unified snake_case schema.

Public functions
----------------
generate_event_report(row)  → full dict report
enrich_dataframe(df)        → adds resources, response_plan, executive_summary columns
"""

import logging

import pandas as pd

from config import COUNTRY_PROFILES, DISASTER_INSIGHTS, PRIORITY_TO_EMERGENCY

logger = logging.getLogger(__name__)


# ── Resource Allocation ───────────────────────────────────────────────────────

def _base_resources(severity: str) -> dict:
    return {
        "High":    dict(amb=25, rescue=15, med=10, food=5_000, shelter=8, heli=4),
        "Medium":  dict(amb=10, rescue=6,  med=4,  food=2_000, shelter=3, heli=1),
        "Low":     dict(amb=3,  rescue=2,  med=1,  food=500,   shelter=1, heli=0),
        "Unknown": dict(amb=3,  rescue=2,  med=1,  food=500,   shelter=1, heli=0),
    }.get(severity, dict(amb=3, rescue=2, med=1, food=500, shelter=1, heli=0))


def recommend_resources(row: pd.Series) -> dict:
    cat       = row.get("category", "Other")
    sev       = row.get("severity", "Low")
    intensity = float(row.get("normalized_severity", 0) or 0)
    b = _base_resources(sev)
    i = intensity

    templates = {
        "Earthquake": {
            "Urban Search & Rescue Teams": int(b["rescue"] * (1.5 + i * 5)),
            "Trauma Medical Teams":        int(b["med"]    * (1.5 + i * 5)),
            "Ambulances":                  int(b["amb"]    * (1.2 + i * 3)),
            "Emergency Shelters":          int(b["shelter"]* (1   + i)),
            "Food Supplies (units)":       int(b["food"]   * (1   + i * 2)),
        },
        "Flood": {
            "Rescue Boats":                int(b["rescue"] * (1.5 + i * 4)),
            "Evacuation Camps":            int(b["shelter"]* (1.5 + i * 3)),
            "Clean Water Treatment Units": int(b["med"]    * (1.5 + i * 3)),
            "Helicopters":                 int(b["heli"]   * (1.5 + i * 3)),
            "Food Supplies (units)":       int(b["food"]   * (1.5 + i * 2)),
        },
        "Wildfire": {
            "Fire Trucks":                 int(b["amb"]    * (1   + i * 5)),
            "Firefighting Helicopters":    int(b["heli"]   * (1.5 + i * 7)),
            "Firefighters":                int(b["rescue"] * 5 * (1.5 + i * 5)),
            "Emergency Shelters":          int(b["shelter"]* (1   + i)),
            "Air Quality Monitoring Units":int(b["med"]    * (1   + i * 2)),
        },
        "Cyclone": {
            "Emergency Shelters":          int(b["shelter"]* (1.5 + i * 4)),
            "Evacuation Teams":            int(b["rescue"] * (1.5 + i * 3)),
            "Medical Units":               int(b["med"]    * (1   + i * 2)),
            "Food Supplies (units)":       int(b["food"]   * (1   + i * 2)),
            "Search & Rescue Boats":       int(b["rescue"] * (1   + i * 2)),
        },
        "Drought": {
            "Water Tankers":               int(b["amb"]    * (1.5 + i * 3)),
            "Humanitarian Aid Workers":    int(b["rescue"] * (1.2 + i * 2)),
            "Food Supplies (tonnes)":      int(b["food"] / 1_000 * (1.5 + i * 3)),
            "Water Purification Tablets":  int(b["food"] * 10   * (1   + i)),
            "Agricultural Relief Kits":    int(b["shelter"]* (1   + i * 2)),
        },
        "Volcano": {
            "Evacuation Zone Teams":       int(b["rescue"] * (1.5 + i * 5)),
            "Respiratory Aid Supplies":    int(b["food"]   * (1   + i * 3)),
            "Helicopters":                 int(b["heli"]   * (1.5 + i * 4)),
            "Emergency Shelters":          int(b["shelter"]* (1   + i * 2)),
            "Hazmat / Volcanic Gas Units": int(b["med"]    * (1   + i * 3)),
        },
    }
    resources = templates.get(cat, {
        "Ambulances": b["amb"], "Rescue Teams": b["rescue"],
        "Medical Units": b["med"], "Food Supplies": b["food"],
        "Emergency Shelters": b["shelter"], "Helicopters": b["heli"],
    })
    return {k: max(1, int(v)) for k, v in resources.items()}


# ── Response Plans ────────────────────────────────────────────────────────────

_RESPONSE_PLANS = {
    ("Earthquake","High"):   "Deploy full-scale urban search and rescue; mobilise trauma medical teams; activate ICS command structure; conduct structural engineering assessments; establish temporary housing and psychosocial support for displaced populations.",
    ("Earthquake","Medium"): "Conduct rapid localised SAR; activate preliminary damage assessment teams; mobilise regional medical resources; issue public safety advisories.",
    ("Earthquake","Low"):    "Monitor aftershock activity; issue public safety communications; conduct damage assessments; keep emergency services on standby.",
    ("Flood","High"):        "Execute mass water rescue operations; activate large-scale evacuation camps; distribute food and potable water; deploy disease prevention teams; coordinate with military for logistical air support.",
    ("Flood","Medium"):      "Focus water rescue on high-risk zones; open shelter facilities; establish clean water distribution points; activate public health monitoring.",
    ("Flood","Low"):         "Monitor water levels and forecast trajectories; pre-position sandbags; alert populations in low-lying flood plains; test pumping infrastructure.",
    ("Wildfire","High"):     "Initiate aggressive containment lines with ground and aerial suppression; enforce mandatory evacuation in all fire corridors; protect critical infrastructure; establish air quality emergency zones; deploy retardant aircraft.",
    ("Wildfire","Medium"):   "Establish containment perimeters; coordinate ground firefighting with aerial support; prepare evacuation corridors for at-risk communities; air quality health advisories.",
    ("Wildfire","Low"):      "Monitor fire spread with satellite and ground observation; issue fire-prevention communications; local fire services on elevated readiness.",
    ("Cyclone","High"):      "Enforce mandatory coastal and inland evacuation; activate full shelter network; pre-position emergency supplies; mobilise search and rescue for post-landfall; coordinate infrastructure protection for power and communications.",
    ("Cyclone","Medium"):    "Issue pre-emptive evacuation advisories; prepare and stock shelter facilities; secure maritime assets; review hospital and emergency capacity.",
    ("Cyclone","Low"):       "Monitor storm track and intensity; issue public preparation guidelines; review emergency kit readiness; maritime warning advisories.",
    ("Drought","High"):      "Activate large-scale food and water humanitarian aid programme; implement strict water rationing; agricultural relief and crop insurance activation; long-term water infrastructure review.",
    ("Drought","Medium"):    "Targeted food and water humanitarian aid; voluntary water conservation programmes; livestock and agricultural support; groundwater monitoring.",
    ("Drought","Low"):       "Public awareness campaigns on water conservation; monitor reservoir and groundwater levels; agro-meteorological advisories.",
    ("Volcano","High"):      "Enforce exclusion zones and continuous seismic monitoring; execute immediate evacuation of all hazard-zone populations; deploy respiratory medical support; air traffic advisories for ashfall corridors.",
    ("Volcano","Medium"):    "Increase monitoring frequency; prepare ash-fall evacuation plans; distribute respiratory protection equipment; review lahar risk corridors.",
    ("Volcano","Low"):       "Maintain routine geophysical monitoring; conduct community awareness drills; review volcanic hazard maps; keep exclusion zone boundaries current.",
}


def generate_response_plan(row: pd.Series) -> str:
    cat = row.get("category", "Other")
    sev = row.get("severity", "Low")
    return _RESPONSE_PLANS.get(
        (cat, sev),
        f"Deploy regional emergency services; conduct rapid impact assessment; distribute basic relief supplies. ({sev} severity — {cat} protocol pending.)"
    )


# ── Executive Summary ─────────────────────────────────────────────────────────

def generate_executive_summary(row: pd.Series) -> str:
    cat          = row.get("category", "Other")
    sev          = row.get("severity", "Low")
    country      = row.get("country", "Unknown")
    priority     = row.get("priority_level", "Normal")
    emergency_lv = row.get("emergency_level", "Level 1 Emergency")
    population   = int(row.get("estimated_population", 0) or 0)
    casualties   = int(row.get("estimated_casualties", 0) or 0)
    intensity    = float(row.get("normalized_severity", 0) or 0)
    description  = row.get("description", row.get("title", "Unnamed event"))

    profile = COUNTRY_PROFILES.get(country, COUNTRY_PROFILES["Unknown"])
    insight = DISASTER_INSIGHTS.get(cat, DISASTER_INSIGHTS["Other"])

    intensity_label = (
        "extreme" if intensity > 0.75 else
        "severe"  if intensity > 0.50 else
        "moderate"if intensity > 0.25 else
        "low-level"
    )

    lines = [
        f"[{emergency_lv}] {cat.upper()} — {country}",
        "",
        f"Event: {description}",
        f"Classification: {priority} Priority | {sev} Severity | {intensity_label.title()} Intensity",
        "",
        "SITUATION OVERVIEW",
        f"A {intensity_label} {cat.lower()} event has been recorded in {country}. "
        f"The primary operational threat is {insight.get('primary_threat', 'general hazard')}. "
        f"Estimated {population:,} people are within the impact zone, "
        f"with {casualties:,} projected casualties under current conditions.",
        "",
        "COUNTRY CONTEXT",
        f"{country} has a {profile.get('population_vulnerability','unknown')} population vulnerability rating, "
        f"{profile.get('infrastructure_level','unknown')} infrastructure, and "
        f"{profile.get('governance_capacity','unknown')} governance capacity — "
        f"factors that {'significantly complicate' if profile.get('population_vulnerability') == 'high' else 'moderately affect'} "
        "response effectiveness.",
        "",
        "OPERATIONAL OUTLOOK",
        f"Based on historical patterns for {cat} events at this severity level, "
        f"full recovery is projected to require approximately {insight.get('recovery_window_days', 30)} days. "
        "Early decisive action in the first 72 hours is critical to limiting humanitarian impact.",
    ]
    return "\n".join(lines)


# ── Infrastructure Risk ───────────────────────────────────────────────────────

_INFRA_RISKS = {
    "Earthquake": ["Structural collapse of multi-storey buildings","Bridge and road network disruption","Utility outages (power, gas, water)","Hospital capacity overload","Telecommunications failure"],
    "Flood":      ["Road and bridge inundation","Wastewater treatment plant flooding","Power substation damage","Agricultural land loss","Drinking water contamination"],
    "Wildfire":   ["Power line and substation destruction","Road closures and evacuation route blockage","Air quality degradation affecting urban centers","Telecommunications infrastructure damage"],
    "Cyclone":    ["Coastal infrastructure storm surge damage","Power grid failure (transmission lines)","Port and maritime facility damage","Airport closure","Road network flooding and debris"],
    "Volcano":    ["Ashfall disruption of aviation (airspace closure)","Agricultural land contamination","Respiratory health infrastructure pressure","Road networks blocked by lava or lahars"],
    "Drought":    ["Agricultural output collapse","Reservoir depletion and water supply failure","Energy generation reduction (hydropower)","Rural economic infrastructure stress"],
}


def assess_infrastructure_risk(row: pd.Series) -> list:
    cat   = row.get("category", "Other")
    sev   = row.get("severity", "Low")
    risks = _INFRA_RISKS.get(cat, ["General infrastructure disruption risk"])
    n     = len(risks)
    if sev == "High":    return risks
    elif sev == "Medium": return risks[:max(2, n // 2)]
    else:                 return risks[:2]


# ── Operational Timeline ──────────────────────────────────────────────────────

def generate_operational_timeline(row: pd.Series) -> list:
    cat = row.get("category", "Other")
    sev = row.get("severity", "Low")
    recovery = DISASTER_INSIGHTS.get(cat, {}).get("recovery_window_days", 90)

    if sev == "High":
        return [
            {"phase": "IMMEDIATE",  "timeframe": "0 – 6 hours",   "actions": "Activate ICS; deploy first responders; establish EOC; issue public alert."},
            {"phase": "SHORT-TERM", "timeframe": "6 – 72 hours",  "actions": "Full resource deployment; SAR operations; mass casualty management."},
            {"phase": "MID-TERM",   "timeframe": "3 – 14 days",   "actions": "Transition to sustained relief; shelter operations; infrastructure assessment."},
            {"phase": "LONG-TERM",  "timeframe": f"2 weeks – {recovery} days", "actions": "Reconstruction; psychosocial support; return-to-normalcy planning."},
        ]
    elif sev == "Medium":
        return [
            {"phase": "RESPONSE",      "timeframe": "0 – 12 hours",    "actions": "Deploy regional assets; situation assessment; public advisories."},
            {"phase": "STABILISATION", "timeframe": "12 – 72 hours",   "actions": "Resource allocation; community support services; damage assessment."},
            {"phase": "RECOVERY",      "timeframe": "3 days – 30 days","actions": "Infrastructure repairs; humanitarian assistance; monitoring."},
        ]
    else:
        return [
            {"phase": "MONITORING",  "timeframe": "0 – 24 hours", "actions": "Situational awareness; community advisory issued."},
            {"phase": "ASSESSMENT",  "timeframe": "24 – 72 hours","actions": "Ground truth assessment; standby resources confirmed."},
            {"phase": "STANDDOWN",   "timeframe": "72 hours+",    "actions": "Continuous monitoring; de-escalation if no deterioration."},
        ]


# ── Full Report ───────────────────────────────────────────────────────────────

def generate_event_report(row: pd.Series) -> dict:
    """
    Generate a complete operational intelligence report for a single event row.
    Returns a dict with all report sections — ready for frontend rendering.
    """
    cat    = row.get("category", "Other")
    insight = DISASTER_INSIGHTS.get(cat, DISASTER_INSIGHTS["Other"])

    resources    = recommend_resources(row)
    response_plan = generate_response_plan(row)
    exec_summary  = generate_executive_summary(row)
    infra_risks   = assess_infrastructure_risk(row)
    timeline      = generate_operational_timeline(row)
    humanitarian_needs = insight.get("needs", [])

    return {
        "event_id":            row.get("event_id", ""),
        "title":               row.get("title", "Unnamed Event"),
        "category":            cat,
        "severity":            row.get("severity", "Low"),
        "priority_level":      row.get("priority_level", "Normal"),
        "country":             row.get("country", "Unknown"),
        "estimated_population": int(row.get("estimated_population", 0) or 0),
        "estimated_casualties": int(row.get("estimated_casualties", 0) or 0),
        "latitude":            row.get("latitude"),
        "longitude":           row.get("longitude"),
        "executive_summary":   exec_summary,
        "response_plan":       response_plan,
        "resources":           resources,
        "infrastructure_risks": infra_risks,
        "operational_timeline": timeline,
        "humanitarian_needs":  humanitarian_needs,
        "containment_notes": (
            f"Primary containment strategy for {cat}: focus on {insight.get('primary_threat', 'the core hazard')}. "
            f"Priority actions include: {', '.join(humanitarian_needs[:3])}."
        ),
    }


def generate_full_intelligence_report(row: pd.Series) -> dict:
    """Backward-compatible wrapper expected by main.py."""
    return generate_event_report(row)


# ── Batch enrichment ──────────────────────────────────────────────────────────

def enrich_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add resources, response_plan, executive_summary columns to a DataFrame.
    Lazy: only computes if not already present.
    """
    df = df.copy()
    df["resources"]        = df.apply(recommend_resources, axis=1)
    df["response_plan"]    = df.apply(generate_response_plan, axis=1)
    df["executive_summary"]= df.apply(generate_executive_summary, axis=1)
    df["emergency_level"]  = df["priority_level"].map(PRIORITY_TO_EMERGENCY).fillna("Level 1 Emergency")
    logger.info("Intelligence enriched %d rows.", len(df))
    return df
