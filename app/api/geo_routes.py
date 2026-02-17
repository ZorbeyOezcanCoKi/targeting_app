"""Geographic lookup API routes."""

from fastapi import APIRouter, Query

from app.geo.crosswalk import (
    get_all_bundeslaender,
    get_all_kreise,
    get_crosswalk_stats,
    plz_to_gemeinden,
    search_regions,
)

router = APIRouter()


@router.get("/search")
async def geo_search(
    q: str = Query(..., min_length=1, description="Search query"),
    level: str | None = Query(None, description="Filter by level: plz, gemeinde, kreis, land, wahlkreis"),
):
    """Search for geographic regions by name or code."""
    results = search_regions(q, level)
    return {"results": results, "count": len(results)}


@router.get("/plz/{plz}")
async def get_plz_info(plz: str):
    """Get all data for a specific PLZ."""
    results = plz_to_gemeinden(plz)
    return {"plz": plz, "regions": results}


@router.get("/bundeslaender")
async def list_bundeslaender():
    """List all Bundesländer with summary stats."""
    return get_all_bundeslaender()


@router.get("/kreise")
async def list_kreise():
    """List all Kreise with summary stats."""
    return get_all_kreise()


@router.get("/stats")
async def crosswalk_stats():
    """Get statistics about the geographic crosswalk table."""
    return get_crosswalk_stats()
