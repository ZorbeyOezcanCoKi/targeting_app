"""Core targeting engine.

Takes user-defined criteria, queries the database, intersects result sets,
and produces a TargetingResult with the matching regions.
"""

import json
import logging

import pandas as pd
from sqlalchemy import text

from app.db.database import get_session
from app.models.targeting import (
    CriterionCategory,
    Operator,
    OutputResolution,
    TargetedRegion,
    TargetingCriterion,
    TargetingGroupInput,
    TargetingResult,
)
from app.targeting.criteria import get_field_definition

logger = logging.getLogger(__name__)


def execute_targeting(group: TargetingGroupInput) -> TargetingResult:
    """Execute a targeting query and return matching regions.

    1. Start with all geographic units at the requested resolution
    2. For each criterion, filter the set
    3. Intersect (AND) or union (OR) all filtered sets
    4. Enrich with metadata
    5. Return the result
    """
    session = get_session()
    try:
        # Determine the resolution column
        resolution = group.output_resolution
        if resolution == OutputResolution.PLZ:
            key_col = "plz"
        elif resolution == OutputResolution.GEMEINDE:
            key_col = "gemeinde_ags"
        else:
            key_col = "kreis_ags"

        # Start with all region keys
        all_keys = set(
            session.execute(
                text(f"SELECT DISTINCT {key_col} FROM geo_crosswalk WHERE {key_col} IS NOT NULL")
            ).scalars().all()
        )

        logger.info(f"Starting with {len(all_keys)} {resolution.value} regions")

        # Apply each criterion
        matching_sets = []
        for criterion in group.criteria:
            matching = _apply_criterion(session, criterion, key_col, resolution)
            if matching is not None:
                matching_sets.append(matching)
                logger.info(
                    f"Criterion {criterion.category.value}/{criterion.field}: "
                    f"{len(matching)} matches"
                )

        # Combine sets based on logic
        if not matching_sets:
            result_keys = all_keys
        elif group.logic == "OR":
            result_keys = set()
            for s in matching_sets:
                result_keys |= s
        else:  # AND
            result_keys = matching_sets[0]
            for s in matching_sets[1:]:
                result_keys &= s

        logger.info(f"After filtering: {len(result_keys)} {resolution.value} regions")

        # Enrich results with crosswalk data
        regions = _enrich_results(session, result_keys, key_col)

        # Calculate totals
        total_pop = sum(r.population or 0 for r in regions)

        # Build criteria summary
        summary_parts = []
        for c in group.criteria:
            field_def = get_field_definition(c.category.value, c.field)
            field_label = field_def["label"] if field_def else c.field
            summary_parts.append(f"{field_label} {c.operator.value} {c.value}")
        criteria_summary = " UND ".join(summary_parts) if group.logic == "AND" else " ODER ".join(summary_parts)

        return TargetingResult(
            group_name=group.name,
            criteria_summary=criteria_summary,
            total_regions=len(regions),
            total_population=total_pop,
            regions=regions,
        )
    finally:
        session.close()


def _apply_criterion(
    session,
    criterion: TargetingCriterion,
    key_col: str,
    resolution: OutputResolution,
) -> set[str] | None:
    """Apply a single criterion and return matching region keys."""
    field_def = get_field_definition(criterion.category.value, criterion.field)
    if not field_def:
        logger.warning(f"Unknown field: {criterion.category.value}/{criterion.field}")
        return None

    table = field_def["table"]
    column = field_def["column"]

    if table == "geo_crosswalk":
        return _apply_geo_criterion(session, criterion, field_def, key_col)
    elif table == "election_results":
        return _apply_election_criterion(session, criterion, field_def, key_col, resolution)
    else:
        return _apply_data_criterion(session, criterion, field_def, key_col, table, resolution)


def _apply_geo_criterion(
    session,
    criterion: TargetingCriterion,
    field_def: dict,
    key_col: str,
) -> set[str]:
    """Apply a geographic criterion directly on the crosswalk table."""
    column = field_def["column"]
    op = criterion.operator
    value = criterion.value

    if op == Operator.EQUALS:
        query = text(
            f"SELECT DISTINCT {key_col} FROM geo_crosswalk WHERE {column} = :val"
        )
        rows = session.execute(query, {"val": value}).scalars().all()
    elif op == Operator.NOT_EQUALS:
        query = text(
            f"SELECT DISTINCT {key_col} FROM geo_crosswalk WHERE {column} != :val"
        )
        rows = session.execute(query, {"val": value}).scalars().all()
    elif op == Operator.IN_LIST:
        if isinstance(value, str):
            value = [v.strip() for v in value.split(",")]
        placeholders = ",".join(f":v{i}" for i in range(len(value)))
        params = {f"v{i}": v for i, v in enumerate(value)}
        query = text(
            f"SELECT DISTINCT {key_col} FROM geo_crosswalk WHERE {column} IN ({placeholders})"
        )
        rows = session.execute(query, params).scalars().all()
    else:
        return set()

    return set(rows)


def _apply_election_criterion(
    session,
    criterion: TargetingCriterion,
    field_def: dict,
    key_col: str,
    resolution: OutputResolution,
) -> set[str]:
    """Apply an election result criterion.

    Election data is at Wahlkreis level, so we need to join through the crosswalk.
    """
    party_filter = field_def.get("filter", {})
    party = party_filter.get("party", "")
    vote_type = party_filter.get("vote_type", "zweitstimme")

    op_sql = _operator_to_sql(criterion.operator)
    value = criterion.value

    query = text(f"""
        SELECT DISTINCT gc.{key_col}
        FROM geo_crosswalk gc
        JOIN election_results er ON gc.wahlkreis_nr = er.wahlkreis_nr
        WHERE er.party = :party
          AND er.vote_type = :vote_type
          AND er.votes_share {op_sql} :val
    """)

    rows = session.execute(
        query, {"party": party, "vote_type": vote_type, "val": float(value)}
    ).scalars().all()
    return set(rows)


def _apply_data_criterion(
    session,
    criterion: TargetingCriterion,
    field_def: dict,
    key_col: str,
    table: str,
    resolution: OutputResolution,
) -> set[str]:
    """Apply a criterion from a data table (demographics, economics, etc.).

    Data tables store data at region_key + region_type level.
    We need to join with crosswalk to get the output resolution.
    """
    column = field_def["column"]
    op_sql = _operator_to_sql(criterion.operator)
    value = criterion.value

    # Determine which region_type to query based on what's available
    # Data might be at kreis level even if output is PLZ
    if resolution == OutputResolution.PLZ:
        join_col = "gemeinde_ags"
        region_types = ["plz", "gemeinde", "kreis"]
    elif resolution == OutputResolution.GEMEINDE:
        join_col = "gemeinde_ags"
        region_types = ["gemeinde", "kreis"]
    else:
        join_col = "kreis_ags"
        region_types = ["kreis"]

    # Try each resolution level, from finest to coarsest
    for region_type in region_types:
        if region_type == "plz":
            data_join = f"gc.plz = dt.region_key"
        elif region_type == "gemeinde":
            data_join = f"gc.gemeinde_ags = dt.region_key"
        else:
            data_join = f"gc.kreis_ags = dt.region_key"

        if criterion.operator == Operator.BETWEEN:
            if isinstance(value, (list, tuple)) and len(value) == 2:
                query = text(f"""
                    SELECT DISTINCT gc.{key_col}
                    FROM geo_crosswalk gc
                    JOIN {table} dt ON {data_join} AND dt.region_type = :rt
                    WHERE dt.{column} BETWEEN :val1 AND :val2
                """)
                rows = session.execute(
                    query, {"rt": region_type, "val1": float(value[0]), "val2": float(value[1])}
                ).scalars().all()
            else:
                continue
        else:
            query = text(f"""
                SELECT DISTINCT gc.{key_col}
                FROM geo_crosswalk gc
                JOIN {table} dt ON {data_join} AND dt.region_type = :rt
                WHERE dt.{column} {op_sql} :val
            """)
            rows = session.execute(
                query, {"rt": region_type, "val": float(value)}
            ).scalars().all()

        if rows:
            return set(rows)

    return set()


def _enrich_results(session, keys: set[str], key_col: str) -> list[TargetedRegion]:
    """Enrich a set of region keys with crosswalk metadata."""
    if not keys:
        return []

    # Fetch crosswalk data for all keys
    placeholders = ",".join(f":k{i}" for i in range(len(keys)))
    params = {f"k{i}": k for i, k in enumerate(keys)}

    if key_col == "plz":
        # For PLZ output: estimate per-PLZ population by dividing
        # Gemeinde population by the number of PLZ in that Gemeinde
        query = text(f"""
            SELECT gc.plz, gc.gemeinde_name, gc.kreis_name, gc.land_name,
                   gc.nuts3, gc.wahlkreis_name,
                   gc.population / NULLIF(plz_counts.plz_count, 0) as est_pop,
                   gc.lat, gc.lon, gc.plz as plz2, gc.gemeinde_ags
            FROM geo_crosswalk gc
            LEFT JOIN (
                SELECT gemeinde_ags, COUNT(DISTINCT plz) as plz_count
                FROM geo_crosswalk
                GROUP BY gemeinde_ags
            ) plz_counts ON gc.gemeinde_ags = plz_counts.gemeinde_ags
            WHERE gc.plz IN ({placeholders})
            ORDER BY gc.plz
        """)
    else:
        query = text(f"""
            SELECT DISTINCT {key_col}, gemeinde_name, kreis_name, land_name,
                   nuts3, wahlkreis_name, population, lat, lon, plz
            FROM geo_crosswalk
            WHERE {key_col} IN ({placeholders})
            ORDER BY {key_col}
        """)

    rows = session.execute(query, params).fetchall()

    # Aggregate by key (a PLZ might appear multiple times for different Gemeinden)
    region_map: dict[str, TargetedRegion] = {}
    for row in rows:
        key = row[0]
        if key not in region_map:
            region_map[key] = TargetedRegion(
                region_key=key,
                region_type=key_col,
                plz=row[9] if key_col != "plz" else key,
                gemeinde_name=row[1],
                kreis_name=row[2],
                land_name=row[3],
                nuts3=row[4],
                wahlkreis_name=row[5],
                population=row[6],
                lat=row[7],
                lon=row[8],
            )
        elif key_col == "plz":
            # For multi-Gemeinde PLZ: sum estimated populations
            if row[6] and region_map[key].population:
                region_map[key].population += row[6]

    return list(region_map.values())


def _operator_to_sql(op: Operator) -> str:
    """Convert an Operator enum to SQL operator string."""
    return {
        Operator.EQUALS: "=",
        Operator.NOT_EQUALS: "!=",
        Operator.GREATER_THAN: ">",
        Operator.LESS_THAN: "<",
        Operator.GREATER_EQUAL: ">=",
        Operator.LESS_EQUAL: "<=",
    }.get(op, "=")
