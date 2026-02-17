"""OpenPLZ API client for PLZ <-> Gemeinde mapping.

API docs: https://openplzapi.org
No authentication required, free to use.

Strategy: Iterate through all 2-digit PLZ prefixes (01-99) and paginate
through each to get the complete PLZ-Gemeinde mapping for Germany.
"""

import logging

import httpx
import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

BASE_URL = settings.OPENPLZ_API_URL


async def fetch_all_localities() -> pd.DataFrame:
    """Fetch all German localities by iterating through PLZ prefixes.

    Returns a DataFrame with columns:
        plz, ort_name, gemeinde_name, gemeinde_ags, gemeinde_type,
        land_name, land_key
    """
    all_records = []
    page_size = 50

    async with httpx.AsyncClient(timeout=60.0) as client:
        # Iterate through all 2-digit PLZ prefixes (01-99)
        for prefix_num in range(1, 100):
            prefix = f"{prefix_num:02d}"
            page = 1

            while True:
                response = await client.get(
                    f"{BASE_URL}/Localities",
                    params={
                        "postalCode": prefix,
                        "page": page,
                        "pageSize": page_size,
                    },
                )
                response.raise_for_status()
                data = response.json()

                if not data:
                    break

                for item in data:
                    municipality = item.get("municipality", {})
                    federal_state = item.get("federalState", {})
                    record = {
                        "plz": item.get("postalCode", ""),
                        "ort_name": item.get("name", ""),
                        "gemeinde_name": municipality.get("name", ""),
                        "gemeinde_ags": municipality.get("key", ""),
                        "gemeinde_type": municipality.get("type", ""),
                        "land_name": federal_state.get("name", ""),
                        "land_key": federal_state.get("key", ""),
                    }
                    all_records.append(record)

                if len(data) < page_size:
                    break
                page += 1

            if prefix_num % 10 == 0:
                logger.info(
                    f"  Fetched PLZ prefix {prefix}: {len(all_records)} records so far"
                )

    df = pd.DataFrame(all_records)
    logger.info(f"Fetched {len(df)} locality records from OpenPLZ API")
    return df


async def fetch_streets_for_plz(plz: str) -> list[dict]:
    """Fetch all streets in a given PLZ area."""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"{BASE_URL}/Streets",
            params={"postalCode": plz, "page": 1, "pageSize": 50},
        )
        response.raise_for_status()
        return response.json()
