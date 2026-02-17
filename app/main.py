"""FastAPI application entry point."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.data_routes import router as data_router
from app.api.export_routes import router as export_router
from app.api.geo_routes import router as geo_router
from app.api.targeting_routes import router as targeting_router
from app.db.database import init_db

app = FastAPI(
    title="Targeting App",
    description="German targeting app for political and marketing campaigns",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(geo_router, prefix="/api/geo", tags=["Geography"])
app.include_router(targeting_router, prefix="/api/targeting", tags=["Targeting"])
app.include_router(export_router, prefix="/api/export", tags=["Export"])
app.include_router(data_router, prefix="/api/data", tags=["Data"])


@app.on_event("startup")
async def startup():
    init_db()


@app.get("/")
async def root():
    return {"message": "Targeting App API", "version": "0.1.0"}
