"""Geographic crosswalk engine.

Provides functions to resolve between geographic hierarchies:
PLZ <-> Gemeinde <-> Kreis <-> Bundesland <-> NUTS <-> Wahlkreis

This is the central translation layer of the entire app.
"""

import logging

import pandas as pd
from sqlalchemy import select, text

from app.db.database import get_session
from app.db.tables import GeoCrosswalk

logger = logging.getLogger(__name__)


def plz_to_gemeinden(plz: str) -> list[dict]:
    """Get all Gemeinden that a PLZ belongs to."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk).where(GeoCrosswalk.plz == plz)
        ).scalars().all()
        return [_row_to_dict(r) for r in rows]
    finally:
        session.close()


def gemeinde_to_plz(gemeinde_ags: str) -> list[str]:
    """Get all PLZ codes for a given Gemeinde."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.plz)
            .where(GeoCrosswalk.gemeinde_ags == gemeinde_ags)
            .distinct()
        ).scalars().all()
        return list(rows)
    finally:
        session.close()


def kreis_to_plz(kreis_ags: str) -> list[str]:
    """Get all PLZ codes for a given Kreis."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.plz)
            .where(GeoCrosswalk.kreis_ags == kreis_ags)
            .distinct()
        ).scalars().all()
        return list(rows)
    finally:
        session.close()


def land_to_plz(land_key: str) -> list[str]:
    """Get all PLZ codes for a Bundesland."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.plz)
            .where(GeoCrosswalk.land_key == land_key)
            .distinct()
        ).scalars().all()
        return list(rows)
    finally:
        session.close()


def wahlkreis_to_plz(wahlkreis_nr: int) -> list[str]:
    """Get all PLZ codes for a Wahlkreis."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.plz)
            .where(GeoCrosswalk.wahlkreis_nr == wahlkreis_nr)
            .distinct()
        ).scalars().all()
        return list(rows)
    finally:
        session.close()


def nuts3_to_plz(nuts3: str) -> list[str]:
    """Get all PLZ codes for a NUTS3 region."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.plz)
            .where(GeoCrosswalk.nuts3 == nuts3)
            .distinct()
        ).scalars().all()
        return list(rows)
    finally:
        session.close()


def plz_to_wahlkreis(plz: str) -> list[int]:
    """Get Wahlkreis numbers for a PLZ."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.wahlkreis_nr)
            .where(GeoCrosswalk.plz == plz)
            .distinct()
        ).scalars().all()
        return [r for r in rows if r is not None]
    finally:
        session.close()


def search_regions(query: str, level: str | None = None) -> list[dict]:
    """Search for geographic regions by name.

    Args:
        query: Search string (partial match)
        level: Optional filter by level (plz, gemeinde, kreis, land, wahlkreis)

    Returns:
        List of matching regions with their hierarchy info
    """
    session = get_session()
    try:
        q = select(GeoCrosswalk)

        if level == "plz":
            q = q.where(GeoCrosswalk.plz.like(f"{query}%"))
        elif level == "gemeinde":
            q = q.where(GeoCrosswalk.gemeinde_name.ilike(f"%{query}%"))
        elif level == "kreis":
            q = q.where(GeoCrosswalk.kreis_name.ilike(f"%{query}%"))
        elif level == "land":
            q = q.where(GeoCrosswalk.land_name.ilike(f"%{query}%"))
        elif level == "wahlkreis":
            q = q.where(GeoCrosswalk.wahlkreis_name.ilike(f"%{query}%"))
        else:
            # Search across all levels
            q = q.where(
                GeoCrosswalk.gemeinde_name.ilike(f"%{query}%")
                | GeoCrosswalk.kreis_name.ilike(f"%{query}%")
                | GeoCrosswalk.land_name.ilike(f"%{query}%")
                | GeoCrosswalk.plz.like(f"{query}%")
                | GeoCrosswalk.wahlkreis_name.ilike(f"%{query}%")
            )

        q = q.limit(100)
        rows = session.execute(q).scalars().all()
        return [_row_to_dict(r) for r in rows]
    finally:
        session.close()


def get_all_plz() -> list[str]:
    """Get all unique PLZ codes."""
    session = get_session()
    try:
        rows = session.execute(
            select(GeoCrosswalk.plz).distinct().order_by(GeoCrosswalk.plz)
        ).scalars().all()
        return list(rows)
    finally:
        session.close()


def get_all_kreise() -> list[dict]:
    """Get all unique Kreise with their info."""
    session = get_session()
    try:
        rows = session.execute(
            text("""
                SELECT DISTINCT kreis_ags, kreis_name, land_name, nuts3,
                       SUM(population) as total_pop, COUNT(DISTINCT plz) as plz_count
                FROM geo_crosswalk
                WHERE kreis_ags IS NOT NULL
                GROUP BY kreis_ags, kreis_name, land_name, nuts3
                ORDER BY kreis_name
            """)
        ).fetchall()
        return [
            {
                "kreis_ags": r[0],
                "kreis_name": r[1],
                "land_name": r[2],
                "nuts3": r[3],
                "population": r[4],
                "plz_count": r[5],
            }
            for r in rows
        ]
    finally:
        session.close()


def get_all_bundeslaender() -> list[dict]:
    """Get all Bundesländer with their info."""
    session = get_session()
    try:
        rows = session.execute(
            text("""
                SELECT DISTINCT land_key, land_name, nuts1,
                       SUM(population) as total_pop, COUNT(DISTINCT plz) as plz_count,
                       COUNT(DISTINCT kreis_ags) as kreis_count
                FROM geo_crosswalk
                WHERE land_key IS NOT NULL
                GROUP BY land_key, land_name, nuts1
                ORDER BY land_name
            """)
        ).fetchall()
        return [
            {
                "land_key": r[0],
                "land_name": r[1],
                "nuts1": r[2],
                "population": r[3],
                "plz_count": r[4],
                "kreis_count": r[5],
            }
            for r in rows
        ]
    finally:
        session.close()


def get_crosswalk_stats() -> dict:
    """Get statistics about the crosswalk table."""
    session = get_session()
    try:
        stats = {}
        stats["total_rows"] = session.execute(
            text("SELECT COUNT(*) FROM geo_crosswalk")
        ).scalar()
        stats["unique_plz"] = session.execute(
            text("SELECT COUNT(DISTINCT plz) FROM geo_crosswalk")
        ).scalar()
        stats["unique_gemeinden"] = session.execute(
            text("SELECT COUNT(DISTINCT gemeinde_ags) FROM geo_crosswalk")
        ).scalar()
        stats["unique_kreise"] = session.execute(
            text("SELECT COUNT(DISTINCT kreis_ags) FROM geo_crosswalk")
        ).scalar()
        stats["unique_laender"] = session.execute(
            text("SELECT COUNT(DISTINCT land_key) FROM geo_crosswalk")
        ).scalar()
        stats["unique_wahlkreise"] = session.execute(
            text("SELECT COUNT(DISTINCT wahlkreis_nr) FROM geo_crosswalk WHERE wahlkreis_nr IS NOT NULL")
        ).scalar()
        return stats
    finally:
        session.close()


def _row_to_dict(row: GeoCrosswalk) -> dict:
    """Convert a GeoCrosswalk row to a dictionary."""
    return {
        "plz": row.plz,
        "gemeinde_ags": row.gemeinde_ags,
        "gemeinde_name": row.gemeinde_name,
        "kreis_ags": row.kreis_ags,
        "kreis_name": row.kreis_name,
        "regbez_key": row.regbez_key,
        "land_key": row.land_key,
        "land_name": row.land_name,
        "nuts1": row.nuts1,
        "nuts2": row.nuts2,
        "nuts3": row.nuts3,
        "wahlkreis_nr": row.wahlkreis_nr,
        "wahlkreis_name": row.wahlkreis_name,
        "lat": row.lat,
        "lon": row.lon,
        "population": row.population,
    }
