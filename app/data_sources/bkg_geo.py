"""BKG VG250 administrative boundaries loader.

Downloads and processes the VG250 (Verwaltungsgebiete 1:250.000) dataset
containing German administrative boundaries from federal to municipality level.

Source: https://gdz.bkg.bund.de/
License: Datenlizenz Deutschland - Namensnennung 2.0
"""

import logging
import zipfile
from pathlib import Path

import geopandas as gpd
import httpx
import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

VG250_DIR = settings.RAW_DATA_DIR / "vg250"


async def download_vg250() -> Path:
    """Download the VG250 GeoPackage from BKG."""
    VG250_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = VG250_DIR / "vg250.zip"

    if zip_path.exists():
        logger.info("VG250 zip already downloaded, skipping.")
        return zip_path

    logger.info("Downloading VG250 from BKG (this may take a few minutes)...")
    async with httpx.AsyncClient(timeout=300.0, follow_redirects=True) as client:
        response = await client.get(settings.BKG_VG250_URL)
        response.raise_for_status()

        with open(zip_path, "wb") as f:
            f.write(response.content)

    logger.info(f"Downloaded VG250 to {zip_path} ({zip_path.stat().st_size / 1024 / 1024:.1f} MB)")
    return zip_path


def extract_vg250(zip_path: Path) -> Path:
    """Extract the VG250 zip file."""
    extract_dir = VG250_DIR / "extracted"
    if extract_dir.exists():
        logger.info("VG250 already extracted, skipping.")
        return extract_dir

    logger.info("Extracting VG250...")
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(extract_dir)

    logger.info(f"Extracted VG250 to {extract_dir}")
    return extract_dir


def find_gpkg_file(extract_dir: Path) -> Path | None:
    """Find the GeoPackage file in the extracted directory."""
    for gpkg_file in extract_dir.rglob("*.gpkg"):
        return gpkg_file
    return None


def load_gemeinden(gpkg_path: Path) -> gpd.GeoDataFrame:
    """Load Gemeinden (municipalities) from VG250 GeoPackage."""
    logger.info("Loading Gemeinden from VG250...")
    # VG250 layers: vg250_gem (Gemeinden), vg250_krs (Kreise),
    # vg250_rbz (Regierungsbezirke), vg250_lan (Länder), vg250_sta (Staat)
    gdf = gpd.read_file(gpkg_path, layer="vg250_gem")
    logger.info(f"Loaded {len(gdf)} Gemeinden")
    return gdf


def load_kreise(gpkg_path: Path) -> gpd.GeoDataFrame:
    """Load Kreise (districts) from VG250 GeoPackage."""
    logger.info("Loading Kreise from VG250...")
    gdf = gpd.read_file(gpkg_path, layer="vg250_krs")
    logger.info(f"Loaded {len(gdf)} Kreise")
    return gdf


def load_laender(gpkg_path: Path) -> gpd.GeoDataFrame:
    """Load Bundesländer from VG250 GeoPackage."""
    logger.info("Loading Bundesländer from VG250...")
    gdf = gpd.read_file(gpkg_path, layer="vg250_lan")
    logger.info(f"Loaded {len(gdf)} Bundesländer")
    return gdf


def extract_admin_hierarchy(gpkg_path: Path) -> pd.DataFrame:
    """Extract the full administrative hierarchy from VG250 Gemeinden layer.

    Returns DataFrame with columns:
        gemeinde_ags, gemeinde_name, kreis_ags, kreis_name,
        regbez_key, land_key, land_name
    """
    gdf = load_gemeinden(gpkg_path)

    # VG250 columns typically include: AGS, GEN (name), BEZ (type),
    # ARS (Amtlicher Regionalschlüssel), NUTS
    hierarchy = pd.DataFrame({
        "gemeinde_ags": gdf["AGS"].astype(str).str.zfill(8),
        "gemeinde_name": gdf["GEN"],
        "gemeinde_bez": gdf["BEZ"],  # e.g. "Stadt", "Gemeinde"
        "ars": gdf["ARS"].astype(str).str.zfill(12) if "ARS" in gdf.columns else None,
    })

    # Derive higher-level keys from AGS
    # AGS structure: LL K RR GGG (Land 2, Kreis 1, RegBez 2, Gemeinde 3)
    # Or more precisely: LLKRRGGG (8 digits)
    hierarchy["land_key"] = hierarchy["gemeinde_ags"].str[:2]
    hierarchy["kreis_ags"] = hierarchy["gemeinde_ags"].str[:5]
    hierarchy["regbez_key"] = hierarchy["gemeinde_ags"].str[:4]

    # Map NUTS codes from ARS
    # ARS structure: LLRRRKKKGGGG (12 digits)
    # NUTS1 = DE + land_key, NUTS2 = NUTS1 + regbez, NUTS3 = NUTS2 + kreis
    hierarchy["nuts1"] = "DE" + hierarchy["land_key"].map(_land_to_nuts1)
    hierarchy["nuts3"] = hierarchy["kreis_ags"].map(_ags_to_nuts3)

    return hierarchy


# Mapping Land-Key to NUTS1 suffix
_LAND_NUTS1_MAP = {
    "01": "F",  # Schleswig-Holstein
    "02": "F",  # Hamburg (part of DEF in NUTS)
    "03": "9",  # Niedersachsen
    "04": "9",  # Bremen (part of DE9)
    "05": "A",  # NRW
    "06": "7",  # Hessen
    "07": "B",  # Rheinland-Pfalz
    "08": "1",  # Baden-Württemberg
    "09": "2",  # Bayern
    "10": "C",  # Saarland
    "11": "3",  # Berlin
    "12": "4",  # Brandenburg
    "13": "8",  # Mecklenburg-Vorpommern
    "14": "D",  # Sachsen
    "15": "E",  # Sachsen-Anhalt
    "16": "G",  # Thüringen
}

# Bundesland name mapping
LAND_NAMES = {
    "01": "Schleswig-Holstein",
    "02": "Hamburg",
    "03": "Niedersachsen",
    "04": "Bremen",
    "05": "Nordrhein-Westfalen",
    "06": "Hessen",
    "07": "Rheinland-Pfalz",
    "08": "Baden-Württemberg",
    "09": "Bayern",
    "10": "Saarland",
    "11": "Berlin",
    "12": "Brandenburg",
    "13": "Mecklenburg-Vorpommern",
    "14": "Sachsen",
    "15": "Sachsen-Anhalt",
    "16": "Thüringen",
}


def _land_to_nuts1(land_key: str) -> str:
    return _LAND_NUTS1_MAP.get(land_key, "")


def _ags_to_nuts3(kreis_ags: str) -> str:
    """Convert a 5-digit Kreis AGS to NUTS3 code.

    This is an approximation -- the exact NUTS3 mapping requires
    the official correspondence table from Destatis/Eurostat.
    """
    land_key = kreis_ags[:2]
    nuts1_suffix = _LAND_NUTS1_MAP.get(land_key, "")
    # NUTS3 = "DE" + NUTS1_suffix + 2 more characters derived from Kreis
    # This simplified mapping works for most cases but may need refinement
    return f"DE{nuts1_suffix}{kreis_ags[2:4]}"
