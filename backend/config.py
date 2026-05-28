"""
config.py
=========
All global constants, API endpoints, category mappings, country profiles,
and disaster insight data for the Disaster Intelligence System.
"""

# ── API Endpoints ──────────────────────────────────────────────────────────────

EONET_URL  = "https://eonet.gsfc.nasa.gov/api/v3/events"
GDACS_URL  = "https://www.gdacs.org/xml/rss.xml"

# ── EONET Configuration ────────────────────────────────────────────────────────

EONET_FILTER_CATEGORIES = [
    "Wildfires", "Floods", "Earthquakes", "Severe Storms", "Volcanoes", "Drought"
]

EONET_CATEGORY_MAPPING = {
    "Wildfires":        "Wildfire",
    "Floods":           "Flood",
    "Earthquakes":      "Earthquake",
    "Severe Storms":    "Cyclone",
    "Volcanoes":        "Volcano",
    "Drought":          "Drought",
    "Iceberg":          "Other",
    "Sea and Lake Ice": "Other",
    "Landslides":       "Other",
    "Water Color":      "Other",
    "Dust and Haze":    "Other",
    "Manmade":          "Other",
    "Tsunami":          "Other",
    "Temperature Extremes": "Other",
    "Snow":             "Other",
}

MAX_WILDFIRES_FROM_EONET = 10

# ── GDACS Configuration ────────────────────────────────────────────────────────

GDACS_FILTER_CATEGORIES = ["EQ", "FL", "TC", "WF", "VO", "DR"]

GDACS_CATEGORY_MAPPING = {
    "EQ": "Earthquake",
    "FL": "Flood",
    "TC": "Cyclone",
    "WF": "Wildfire",
    "VO": "Volcano",
    "DR": "Drought",
    "TS": "Other",
    "SS": "Severe Storms",
    "MS": "Other",
    "CD": "Other",
}

# ── Standard unified schema columns ───────────────────────────────────────────

STANDARD_COLS = [
    "description", "category", "latitude", "longitude", "country",
    "Severity", "Priority_Level", "Estimated_Population",
    "Estimated_Casualties", "magnitude", "fromdate", "Year", "Month",
    "Day", "source_api",
]

# ── ML Feature Columns ────────────────────────────────────────────────────────

ML_FEATURES = [
    "Category_Encoded", "latitude", "longitude", "Year", "Month", "Day",
    "normalized_unified_severity_value",
]

# ── Severity → raw column mapping for historical data ─────────────────────────

SEVERITY_SOURCE_COLS = {
    "Earthquake": "earthquake magnitude (m)",
    "Wildfire":   "severity (ha)",
    "Flood":      "severity (magnitude)",
    "Cyclone":    "maximum wind speed (km/h)",
    "Volcano":    "max volc. explosivity index vei",
    "Drought":    "severity (km2)",
}

# Wildfire severity is scaled down (ha → comparable range)
WILDFIRE_SEVERITY_SCALE = 0.01

# ── Country Profiles ──────────────────────────────────────────────────────────

COUNTRY_PROFILES: dict = {
    "Japan": {
        "coastal": True, "urban_density": "high",
        "infrastructure_level": "developed", "seismic_zone": True,
        "drought_prone": False, "cyclone_prone": True,
        "major_river_systems": False, "mountainous_terrain": True,
        "population_vulnerability": "low", "governance_capacity": "high",
        "common_hazards": ["earthquake", "tsunami", "cyclone", "volcano"],
    },
    "Bangladesh": {
        "coastal": True, "urban_density": "medium",
        "infrastructure_level": "developing", "seismic_zone": True,
        "drought_prone": True, "cyclone_prone": True,
        "major_river_systems": True, "mountainous_terrain": False,
        "population_vulnerability": "high", "governance_capacity": "medium",
        "common_hazards": ["flood", "cyclone", "drought"],
    },
    "India": {
        "coastal": True, "urban_density": "high",
        "infrastructure_level": "developing", "seismic_zone": True,
        "drought_prone": True, "cyclone_prone": True,
        "major_river_systems": True, "mountainous_terrain": True,
        "population_vulnerability": "high", "governance_capacity": "medium",
        "common_hazards": ["monsoon_flood", "drought", "cyclone", "earthquake"],
    },
    "USA": {
        "coastal": True, "urban_density": "medium",
        "infrastructure_level": "developed", "seismic_zone": True,
        "drought_prone": True, "cyclone_prone": True,
        "major_river_systems": True, "mountainous_terrain": True,
        "population_vulnerability": "low", "governance_capacity": "high",
        "common_hazards": ["wildfire", "hurricane", "tornado", "flood"],
    },
    "Australia": {
        "coastal": True, "urban_density": "low",
        "infrastructure_level": "developed", "seismic_zone": False,
        "drought_prone": True, "cyclone_prone": True,
        "major_river_systems": False, "mountainous_terrain": False,
        "population_vulnerability": "low", "governance_capacity": "high",
        "common_hazards": ["wildfire", "drought", "cyclone", "flood"],
    },
    "Philippines": {
        "coastal": True, "urban_density": "high",
        "infrastructure_level": "developing", "seismic_zone": True,
        "drought_prone": False, "cyclone_prone": True,
        "major_river_systems": False, "mountainous_terrain": True,
        "population_vulnerability": "high", "governance_capacity": "medium",
        "common_hazards": ["typhoon", "earthquake", "volcano", "flood"],
    },
    "Unknown": {
        "coastal": False, "urban_density": "unknown",
        "infrastructure_level": "unknown", "seismic_zone": False,
        "drought_prone": False, "cyclone_prone": False,
        "major_river_systems": False, "mountainous_terrain": False,
        "population_vulnerability": "unknown", "governance_capacity": "unknown",
        "common_hazards": [],
    },
}

# ── Disaster Insights ─────────────────────────────────────────────────────────

DISASTER_INSIGHTS: dict = {
    "Earthquake": {
        "risks": [
            "Structural Collapse", "Aftershocks", "Landslides",
            "Tsunamis", "Infrastructure Failure",
        ],
        "needs": [
            "Urban Search & Rescue", "Medical Triage",
            "Structural Assessments", "Shelter & Relief",
        ],
        "primary_threat": "building collapse and mass casualty",
        "recovery_window_days": 90,
    },
    "Flood": {
        "risks": [
            "Displacement", "Waterborne Diseases",
            "Infrastructure Damage", "Agricultural Loss",
        ],
        "needs": [
            "Evacuation Coordination", "Water Rescue",
            "Temporary Shelters", "Clean Water",
        ],
        "primary_threat": "population displacement and disease outbreak",
        "recovery_window_days": 30,
    },
    "Wildfire": {
        "risks": [
            "Rapid Fire Spread", "Smoke Hazards",
            "Property Loss", "Displacement",
        ],
        "needs": [
            "Fire Containment", "Aerial Support",
            "Evacuation Management", "Air Quality Monitoring",
        ],
        "primary_threat": "rapid uncontrolled fire spread",
        "recovery_window_days": 60,
    },
    "Cyclone": {
        "risks": [
            "Storm Surge", "High Winds", "Power Failure",
            "Heavy Rainfall", "Landslides",
        ],
        "needs": [
            "Coastal Evacuation", "Shelter Management",
            "Power Restoration", "Search & Rescue",
        ],
        "primary_threat": "coastal storm surge and wind destruction",
        "recovery_window_days": 45,
    },
    "Volcano": {
        "risks": [
            "Ashfall", "Lava Flows", "Pyroclastic Flows",
            "Gas Emissions", "Lahars",
        ],
        "needs": [
            "Exclusion Zone Enforcement", "Evacuation Corridors",
            "Respiratory Protection", "Ash Clean-up",
        ],
        "primary_threat": "pyroclastic flows and toxic gas emission",
        "recovery_window_days": 180,
    },
    "Drought": {
        "risks": [
            "Food Insecurity", "Water Scarcity",
            "Crop Failure", "Economic Decline",
        ],
        "needs": [
            "Food Aid", "Water Provision",
            "Agricultural Support", "Long-term Water Management",
        ],
        "primary_threat": "prolonged food and water insecurity",
        "recovery_window_days": 365,
    },
    "Other": {
        "risks": ["General Safety Hazards", "Localized Disruption"],
        "needs": ["Assessment Teams", "Basic Aid", "Information Dissemination"],
        "primary_threat": "undefined localised hazard",
        "recovery_window_days": 14,
    },
}

# ── Severity alert-score mapping ──────────────────────────────────────────────

ALERTSCORE_TO_SEVERITY = {1: "Low", 2: "Medium", 3: "High"}

# ── Priority level → emergency classification ─────────────────────────────────

PRIORITY_TO_EMERGENCY = {
    "Critical":  "Level 3 Emergency",
    "Important": "Level 2 Emergency",
    "Normal":    "Level 1 Emergency",
}
