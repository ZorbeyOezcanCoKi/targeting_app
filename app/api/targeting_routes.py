"""Targeting API routes."""

import json
from datetime import datetime

from fastapi import APIRouter, HTTPException

from app.db.database import get_session
from app.db.tables import TargetingGroup as TargetingGroupDB
from app.db.tables import TargetingGroupResult
from app.models.targeting import TargetingGroupInput, TargetingResult
from app.targeting.criteria import CRITERIA_DEFINITIONS, get_all_categories
from app.targeting.engine import execute_targeting

router = APIRouter()


@router.get("/criteria")
async def list_criteria():
    """List all available targeting criteria categories and fields."""
    return CRITERIA_DEFINITIONS


@router.get("/categories")
async def list_categories():
    """List all targeting criterion categories."""
    return get_all_categories()


@router.post("/preview", response_model=TargetingResult)
async def preview_targeting(group: TargetingGroupInput):
    """Preview a targeting group without saving it."""
    result = execute_targeting(group)
    return result


@router.post("/save")
async def save_targeting_group(group: TargetingGroupInput):
    """Execute targeting and save the group + results to the database."""
    result = execute_targeting(group)

    session = get_session()
    try:
        db_group = TargetingGroupDB(
            name=group.name,
            description=group.description,
            criteria_json=json.dumps([c.model_dump() for c in group.criteria]),
            output_resolution=group.output_resolution.value,
            result_count=result.total_regions,
            total_population=result.total_population,
        )
        session.add(db_group)
        session.flush()

        for region in result.regions:
            db_result = TargetingGroupResult(
                group_id=db_group.id,
                region_key=region.region_key,
                region_type=region.region_type,
                population=region.population,
                data_json=json.dumps(region.data_values),
            )
            session.add(db_result)

        session.commit()
        return {"id": db_group.id, "name": db_group.name, "result_count": result.total_regions}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@router.get("/groups")
async def list_saved_groups():
    """List all saved targeting groups."""
    session = get_session()
    try:
        groups = session.query(TargetingGroupDB).order_by(
            TargetingGroupDB.created_at.desc()
        ).all()
        return [
            {
                "id": g.id,
                "name": g.name,
                "description": g.description,
                "result_count": g.result_count,
                "total_population": g.total_population,
                "output_resolution": g.output_resolution,
                "created_at": g.created_at.isoformat() if g.created_at else None,
            }
            for g in groups
        ]
    finally:
        session.close()


@router.get("/groups/{group_id}")
async def get_saved_group(group_id: int):
    """Get a saved targeting group with its results."""
    session = get_session()
    try:
        group = session.query(TargetingGroupDB).filter_by(id=group_id).first()
        if not group:
            raise HTTPException(status_code=404, detail="Targeting group not found")

        results = session.query(TargetingGroupResult).filter_by(group_id=group_id).all()

        return {
            "id": group.id,
            "name": group.name,
            "description": group.description,
            "criteria": json.loads(group.criteria_json),
            "output_resolution": group.output_resolution,
            "result_count": group.result_count,
            "total_population": group.total_population,
            "created_at": group.created_at.isoformat() if group.created_at else None,
            "regions": [
                {
                    "region_key": r.region_key,
                    "region_type": r.region_type,
                    "population": r.population,
                    "data": json.loads(r.data_json) if r.data_json else {},
                }
                for r in results
            ],
        }
    finally:
        session.close()


@router.delete("/groups/{group_id}")
async def delete_saved_group(group_id: int):
    """Delete a saved targeting group."""
    session = get_session()
    try:
        group = session.query(TargetingGroupDB).filter_by(id=group_id).first()
        if not group:
            raise HTTPException(status_code=404, detail="Targeting group not found")
        session.delete(group)
        session.commit()
        return {"deleted": True, "id": group_id}
    except Exception as e:
        session.rollback()
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()
