"""Export API routes for generating platform-specific targeting files."""

import json
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse, Response

from app.db.database import get_session
from app.db.tables import TargetingGroup as TargetingGroupDB
from app.db.tables import TargetingGroupResult
from app.export.generic_export import GenericExporter
from app.export.google_export import GoogleExporter
from app.export.meta_export import MetaExporter
from app.export.tiktok_export import TikTokExporter
from app.models.targeting import (
    ExportPlatform,
    TargetedRegion,
    TargetingGroupInput,
    TargetingResult,
)
from app.targeting.engine import execute_targeting

router = APIRouter()

EXPORTERS = {
    ExportPlatform.META: MetaExporter,
    ExportPlatform.TIKTOK: TikTokExporter,
    ExportPlatform.GOOGLE: GoogleExporter,
    ExportPlatform.GENERIC: GenericExporter,
}


@router.post("/{platform}/geo")
async def export_geo_targeting(
    platform: ExportPlatform,
    group: TargetingGroupInput,
):
    """Generate a geo-targeting export for the specified platform."""
    result = execute_targeting(group)
    exporter_class = EXPORTERS.get(platform)
    if not exporter_class:
        raise HTTPException(status_code=400, detail=f"Unknown platform: {platform}")

    exporter = exporter_class(result)
    content = exporter.generate_geo_targeting()
    ext = exporter.get_file_extension()
    filename = f"targeting_{platform.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"

    return PlainTextResponse(
        content=content,
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{platform}/audience")
async def export_audience_template(
    platform: ExportPlatform,
    group: TargetingGroupInput,
):
    """Generate a custom audience template for the specified platform."""
    result = execute_targeting(group)
    exporter_class = EXPORTERS.get(platform)
    if not exporter_class:
        raise HTTPException(status_code=400, detail=f"Unknown platform: {platform}")

    exporter = exporter_class(result)
    content = exporter.generate_audience_template()
    ext = exporter.get_file_extension()
    filename = f"audience_{platform.value}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{ext}"

    return PlainTextResponse(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{platform}/instructions")
async def get_platform_instructions(platform: ExportPlatform):
    """Get upload instructions for a specific platform."""
    exporter_class = EXPORTERS.get(platform)
    if not exporter_class:
        raise HTTPException(status_code=400, detail=f"Unknown platform: {platform}")

    # Create dummy result just to get instructions
    dummy = TargetingResult(
        group_name="", criteria_summary="", total_regions=0, total_population=0, regions=[]
    )
    exporter = exporter_class(dummy)
    return {"platform": platform.value, "instructions": exporter.get_platform_instructions()}


@router.post("/saved/{group_id}/{platform}/geo")
async def export_saved_group_geo(group_id: int, platform: ExportPlatform):
    """Export a saved targeting group as geo-targeting file."""
    session = get_session()
    try:
        group = session.query(TargetingGroupDB).filter_by(id=group_id).first()
        if not group:
            raise HTTPException(status_code=404, detail="Group not found")

        db_results = session.query(TargetingGroupResult).filter_by(group_id=group_id).all()

        result = TargetingResult(
            group_name=group.name,
            criteria_summary="",
            total_regions=len(db_results),
            total_population=group.total_population or 0,
            regions=[
                TargetedRegion(
                    region_key=r.region_key,
                    region_type=r.region_type,
                    plz=r.region_key if r.region_type == "plz" else None,
                    population=r.population,
                    data_values=json.loads(r.data_json) if r.data_json else {},
                )
                for r in db_results
            ],
        )

        exporter_class = EXPORTERS.get(platform)
        if not exporter_class:
            raise HTTPException(status_code=400, detail=f"Unknown platform: {platform}")

        exporter = exporter_class(result)
        content = exporter.generate_geo_targeting()
        ext = exporter.get_file_extension()
        filename = f"targeting_{group.name}_{platform.value}.{ext}"

        return PlainTextResponse(
            content=content,
            media_type="text/plain",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    finally:
        session.close()
