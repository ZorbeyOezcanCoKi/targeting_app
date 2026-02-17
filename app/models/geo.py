from pydantic import BaseModel


class PLZInfo(BaseModel):
    plz: str
    gemeinde_name: str | None = None
    kreis_name: str | None = None
    land_name: str | None = None
    nuts3: str | None = None
    wahlkreis_name: str | None = None
    lat: float | None = None
    lon: float | None = None
    population: int | None = None


class GeoSearchResult(BaseModel):
    level: str  # plz, gemeinde, kreis, land, wahlkreis
    key: str
    name: str
    population: int | None = None
    plz_count: int | None = None


class GeoHierarchy(BaseModel):
    plz: list[str] = []
    gemeinde_ags: str | None = None
    gemeinde_name: str | None = None
    kreis_ags: str | None = None
    kreis_name: str | None = None
    land_key: str | None = None
    land_name: str | None = None
    nuts1: str | None = None
    nuts2: str | None = None
    nuts3: str | None = None
    wahlkreis_nr: int | None = None
    wahlkreis_name: str | None = None
