"""Bundesagentur für Arbeit API client.

Fetches employment, unemployment, and salary data.
- Entgeltatlas: Median salaries by occupation, region, gender, age
- Arbeitsmarkt: Employment/unemployment rates by region

API docs: https://statistik.arbeitsagentur.de/DE/Navigation/Service/API/API-Start-Nav.html
"""

import logging

import httpx
import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

ENTGELTATLAS_URL = settings.BA_ENTGELTATLAS_URL


async def fetch_entgeltatlas_regions() -> list[dict]:
    """Fetch available regions from the Entgeltatlas API."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(f"{ENTGELTATLAS_URL}/regionen")
        response.raise_for_status()
        return response.json()


async def fetch_salary_data(
    kldb: str = "0",
    region: str = "1",
    gender: str = "0",
    age: str = "0",
) -> dict | None:
    """Fetch salary data from the Entgeltatlas.

    Args:
        kldb: KldB occupation code ("0" = all occupations)
        region: Region code ("1" = Germany overall)
        gender: "0" = all, "1" = male, "2" = female
        age: "0" = all, age group codes
    """
    params = {
        "l": gender,
        "a": age,
        "r": region,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.get(
                f"{ENTGELTATLAS_URL}/entgelte/{kldb}",
                params=params,
            )
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as e:
            logger.warning(f"Failed to fetch salary data for KldB {kldb}: {e}")
            return None


async def fetch_unemployment_data() -> pd.DataFrame | None:
    """Fetch unemployment rates by region.

    Note: The BA statistics API is relatively new (Dec 2025).
    The exact endpoints may need adjustment based on current API state.
    """
    # The BA provides downloadable Excel/CSV files as an alternative
    # to the API for comprehensive regional unemployment data
    logger.info("Fetching unemployment data from BA...")

    # Fallback: Download the CSV/Excel file from the statistics portal
    download_url = (
        "https://statistik.arbeitsagentur.de/Statistikdaten/"
        "Detail/Aktuell/iiia4/alo-zeitreihe-dwo/alo-zeitreihe-dwo-d-0-xlsx.xlsx"
    )

    async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
        try:
            response = await client.get(download_url)
            response.raise_for_status()

            filepath = settings.RAW_DATA_DIR / "ba_arbeitslosigkeit.xlsx"
            filepath.parent.mkdir(parents=True, exist_ok=True)
            with open(filepath, "wb") as f:
                f.write(response.content)

            df = pd.read_excel(filepath, engine="openpyxl")
            logger.info(f"Fetched unemployment data: {len(df)} rows")
            return df
        except Exception as e:
            logger.warning(f"Failed to fetch unemployment data: {e}")
            return None
