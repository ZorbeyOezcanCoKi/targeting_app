"""Data source status and management routes."""

from datetime import datetime

from fastapi import APIRouter

from app.db.database import get_session
from app.db.tables import DataSource

router = APIRouter()


@router.get("/status")
async def data_status():
    """Get the status of all data sources."""
    session = get_session()
    try:
        sources = session.query(DataSource).all()
        if not sources:
            # Return default status if no sources tracked yet
            return {
                "sources": [
                    {"name": "geo_crosswalk", "status": "not_loaded", "type": "derived"},
                    {"name": "bkg_vg250", "status": "not_loaded", "type": "file"},
                    {"name": "plz_data", "status": "not_loaded", "type": "api"},
                    {"name": "wahlergebnisse", "status": "not_loaded", "type": "file"},
                    {"name": "genesis_demografie", "status": "not_loaded", "type": "api"},
                    {"name": "genesis_einkommen", "status": "not_loaded", "type": "api"},
                    {"name": "genesis_bildung", "status": "not_loaded", "type": "api"},
                    {"name": "ba_arbeitsmarkt", "status": "not_loaded", "type": "api"},
                    {"name": "eurostat_nuts", "status": "not_loaded", "type": "api"},
                    {"name": "google_trends", "status": "not_loaded", "type": "api"},
                ]
            }
        return {
            "sources": [
                {
                    "name": s.source_name,
                    "type": s.source_type,
                    "status": s.status,
                    "row_count": s.row_count,
                    "last_updated": s.last_updated.isoformat() if s.last_updated else None,
                    "error": s.error_message,
                }
                for s in sources
            ]
        }
    finally:
        session.close()


def update_source_status(
    source_name: str,
    status: str,
    row_count: int | None = None,
    source_type: str = "api",
    error_message: str | None = None,
):
    """Update or create a data source status record."""
    session = get_session()
    try:
        source = session.query(DataSource).filter_by(source_name=source_name).first()
        if source:
            source.status = status
            source.row_count = row_count
            source.last_updated = datetime.utcnow()
            source.error_message = error_message
        else:
            source = DataSource(
                source_name=source_name,
                source_type=source_type,
                status=status,
                row_count=row_count,
                last_updated=datetime.utcnow(),
                error_message=error_message,
            )
            session.add(source)
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()
