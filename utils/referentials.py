"""Static lookups: département names and the region each one belongs to."""

import json
from pathlib import Path

GEO_FILE = Path(__file__).parent.parent / "data" / "geo" / "departements.geojson"

# Overseas départements are not in the simplified geojson, so their names are added by hand
OVERSEAS = {
    "971": "Guadeloupe",
    "972": "Martinique",
    "973": "Guyane",
    "974": "La Réunion",
    "976": "Mayotte",
}

REGIONS = {
    "Auvergne-Rhône-Alpes": ["01", "03", "07", "15", "26", "38", "42", "43", "63", "69", "73", "74"],
    "Bourgogne-Franche-Comté": ["21", "25", "39", "58", "70", "71", "89", "90"],
    "Bretagne": ["22", "29", "35", "56"],
    "Centre-Val de Loire": ["18", "28", "36", "37", "41", "45"],
    "Corse": ["2A", "2B"],
    "Grand Est": ["08", "10", "51", "52", "54", "55", "57", "67", "68", "88"],
    "Hauts-de-France": ["02", "59", "60", "62", "80"],
    "Île-de-France": ["75", "77", "78", "91", "92", "93", "94", "95"],
    "Normandie": ["14", "27", "50", "61", "76"],
    "Nouvelle-Aquitaine": ["16", "17", "19", "23", "24", "33", "40", "47", "64", "79", "86", "87"],
    "Occitanie": ["09", "11", "12", "30", "31", "32", "34", "46", "48", "65", "66", "81", "82"],
    "Pays de la Loire": ["44", "49", "53", "72", "85"],
    "Provence-Alpes-Côte d'Azur": ["04", "05", "06", "13", "83", "84"],
    "Outre-mer": ["971", "972", "973", "974", "976"],
}

DEPT_TO_REGION = {d: region for region, depts in REGIONS.items() for d in depts}


def load_geojson() -> dict:
    with open(GEO_FILE, encoding="utf-8") as f:
        return json.load(f)


def dept_names() -> dict:
    names = {f["properties"]["code"]: f["properties"]["nom"] for f in load_geojson()["features"]}
    names.update(OVERSEAS)
    return names
