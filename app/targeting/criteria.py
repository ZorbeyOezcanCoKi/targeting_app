"""Available targeting criteria definitions.

Defines all available fields per category that users can filter on,
along with their data types, labels, and the database tables they map to.
"""

CRITERIA_DEFINITIONS = {
    "geography": {
        "label": "Geografie",
        "fields": {
            "land_name": {
                "label": "Bundesland",
                "type": "select",
                "table": "geo_crosswalk",
                "column": "land_name",
                "operators": ["equals", "not_equals", "in_list"],
            },
            "kreis_name": {
                "label": "Kreis / kreisfreie Stadt",
                "type": "select",
                "table": "geo_crosswalk",
                "column": "kreis_name",
                "operators": ["equals", "not_equals", "in_list"],
            },
            "gemeinde_name": {
                "label": "Gemeinde",
                "type": "select",
                "table": "geo_crosswalk",
                "column": "gemeinde_name",
                "operators": ["equals", "not_equals", "in_list"],
            },
            "plz": {
                "label": "Postleitzahl",
                "type": "text",
                "table": "geo_crosswalk",
                "column": "plz",
                "operators": ["equals", "in_list"],
            },
            "wahlkreis_name": {
                "label": "Wahlkreis",
                "type": "select",
                "table": "geo_crosswalk",
                "column": "wahlkreis_name",
                "operators": ["equals", "not_equals", "in_list"],
            },
        },
    },
    "demographics": {
        "label": "Demografie",
        "fields": {
            "total_population": {
                "label": "Gesamtbevölkerung",
                "type": "number",
                "table": "demographics",
                "column": "total_population",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "Einwohner",
            },
            "age_18_24_share": {
                "label": "Anteil 18-24 Jahre",
                "type": "percentage",
                "table": "demographics",
                "column": "age_18_24_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "age_25_34_share": {
                "label": "Anteil 25-34 Jahre",
                "type": "percentage",
                "table": "demographics",
                "column": "age_25_34_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "age_35_44_share": {
                "label": "Anteil 35-44 Jahre",
                "type": "percentage",
                "table": "demographics",
                "column": "age_35_44_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "age_45_54_share": {
                "label": "Anteil 45-54 Jahre",
                "type": "percentage",
                "table": "demographics",
                "column": "age_45_54_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "age_55_64_share": {
                "label": "Anteil 55-64 Jahre",
                "type": "percentage",
                "table": "demographics",
                "column": "age_55_64_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "age_65_plus_share": {
                "label": "Anteil 65+ Jahre",
                "type": "percentage",
                "table": "demographics",
                "column": "age_65_plus_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "male_share": {
                "label": "Männeranteil",
                "type": "percentage",
                "table": "demographics",
                "column": "male_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "female_share": {
                "label": "Frauenanteil",
                "type": "percentage",
                "table": "demographics",
                "column": "female_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "migration_background_share": {
                "label": "Ausländeranteil",
                "type": "percentage",
                "table": "demographics",
                "column": "migration_background_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "avg_household_size": {
                "label": "Durchschnittliche Haushaltsgröße",
                "type": "number",
                "table": "demographics",
                "column": "avg_household_size",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "Personen",
            },
        },
    },
    "economics": {
        "label": "Wirtschaft",
        "fields": {
            "avg_income_eur": {
                "label": "Durchschnittseinkommen",
                "type": "number",
                "table": "economics",
                "column": "avg_income_eur",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "EUR/Jahr",
            },
            "unemployment_rate": {
                "label": "Arbeitslosenquote",
                "type": "percentage",
                "table": "economics",
                "column": "unemployment_rate",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "employment_rate": {
                "label": "Beschäftigungsquote",
                "type": "percentage",
                "table": "economics",
                "column": "employment_rate",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
        },
    },
    "education": {
        "label": "Bildung",
        "fields": {
            "abitur_share": {
                "label": "Anteil mit Abitur",
                "type": "percentage",
                "table": "education",
                "column": "abitur_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "university_share": {
                "label": "Anteil mit Hochschulabschluss",
                "type": "percentage",
                "table": "education",
                "column": "university_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "vocational_share": {
                "label": "Anteil mit Berufsausbildung",
                "type": "percentage",
                "table": "education",
                "column": "vocational_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
        },
    },
    "election": {
        "label": "Wahlergebnisse",
        "fields": {
            "cdu_csu_zweitstimme": {
                "label": "CDU/CSU Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "CDU", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "spd_zweitstimme": {
                "label": "SPD Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "SPD", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "gruene_zweitstimme": {
                "label": "GRÜNE Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "GRÜNE", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "fdp_zweitstimme": {
                "label": "FDP Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "FDP", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "afd_zweitstimme": {
                "label": "AfD Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "AfD", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "linke_zweitstimme": {
                "label": "Die Linke Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "DIE LINKE", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "bsw_zweitstimme": {
                "label": "BSW Zweitstimme",
                "type": "percentage",
                "table": "election_results",
                "column": "votes_share",
                "filter": {"party": "BSW", "vote_type": "zweitstimme"},
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
        },
    },
    "housing": {
        "label": "Wohnen",
        "fields": {
            "owner_occupied_share": {
                "label": "Wohneigentumsquote",
                "type": "percentage",
                "table": "housing",
                "column": "owner_occupied_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "renter_share": {
                "label": "Mieteranteil",
                "type": "percentage",
                "table": "housing",
                "column": "renter_share",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "%",
            },
            "avg_living_space_sqm": {
                "label": "Durchschnittliche Wohnfläche",
                "type": "number",
                "table": "housing",
                "column": "avg_living_space_sqm",
                "operators": ["greater_than", "less_than", "between"],
                "unit": "m²",
            },
        },
    },
}


def get_all_categories() -> dict:
    """Return all criterion categories with their labels."""
    return {k: v["label"] for k, v in CRITERIA_DEFINITIONS.items()}


def get_fields_for_category(category: str) -> dict:
    """Return all available fields for a criterion category."""
    cat = CRITERIA_DEFINITIONS.get(category)
    if not cat:
        return {}
    return {k: v["label"] for k, v in cat["fields"].items()}


def get_field_definition(category: str, field: str) -> dict | None:
    """Return the full definition of a criterion field."""
    cat = CRITERIA_DEFINITIONS.get(category)
    if not cat:
        return None
    return cat["fields"].get(field)
