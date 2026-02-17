"""Eurostat NUTS region data fetcher.

Fetches NUTS classification data and regional statistics from Eurostat.
Critical for Meta Ads geo-targeting which uses NUTS regions for EU campaigns.

API: https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/
No authentication required.
"""

import json
import logging

import httpx
import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

EUROSTAT_API = settings.EUROSTAT_API_URL

# NUTS GeoJSON for Germany
NUTS_GEOJSON_URLS = {
    "nuts1": "https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2024/4326/20M/nutsrg_1.json",
    "nuts2": "https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2024/4326/20M/nutsrg_2.json",
    "nuts3": "https://raw.githubusercontent.com/eurostat/Nuts2json/master/pub/v2/2024/4326/20M/nutsrg_3.json",
}


async def fetch_nuts_geojson(level: str = "nuts3") -> dict | None:
    """Fetch NUTS region boundaries as GeoJSON.

    Args:
        level: NUTS level - "nuts1", "nuts2", or "nuts3"

    Returns:
        GeoJSON dict filtered to German regions (DE*)
    """
    url = NUTS_GEOJSON_URLS.get(level)
    if not url:
        logger.error(f"Unknown NUTS level: {level}")
        return None

    async with httpx.AsyncClient(timeout=60.0) as client:
        logger.info(f"Fetching {level} GeoJSON from Eurostat...")
        response = await client.get(url)
        response.raise_for_status()
        geojson = response.json()

    # Filter to German regions only
    de_features = [
        f for f in geojson["features"]
        if f["properties"].get("id", "").startswith("DE")
    ]
    geojson["features"] = de_features

    logger.info(f"Fetched {len(de_features)} German {level} regions")
    return geojson


async def fetch_eurostat_dataset(
    dataset_code: str,
    params: dict | None = None,
) -> pd.DataFrame | None:
    """Fetch a dataset from the Eurostat API.

    Args:
        dataset_code: Eurostat dataset code (e.g. "demo_r_pjangrp3")
        params: Additional query parameters (filters)

    Returns:
        DataFrame with the dataset
    """
    url = f"{EUROSTAT_API}/{dataset_code}"
    query_params = {"format": "JSON", "lang": "DE"}
    if params:
        query_params.update(params)

    async with httpx.AsyncClient(timeout=120.0) as client:
        logger.info(f"Fetching Eurostat dataset {dataset_code}...")
        response = await client.get(url, params=query_params)
        response.raise_for_status()
        data = response.json()

    # Eurostat JSON-stat format needs parsing
    try:
        df = _parse_jsonstat(data)
        logger.info(f"Fetched {dataset_code}: {len(df)} rows")
        return df
    except Exception as e:
        logger.error(f"Failed to parse Eurostat data: {e}")
        return None


def _parse_jsonstat(data: dict) -> pd.DataFrame:
    """Parse Eurostat JSON-stat format into a pandas DataFrame."""
    dimensions = data.get("dimension", {})
    values = data.get("value", {})
    size = data.get("size", [])

    # Build dimension labels
    dim_labels = {}
    dim_keys = list(dimensions.keys())

    for dim_name in dim_keys:
        dim = dimensions[dim_name]
        category = dim.get("category", {})
        index = category.get("index", {})
        label = category.get("label", {})
        dim_labels[dim_name] = {v: label.get(k, k) for k, v in index.items()}

    # Build records from flat value array
    records = []
    if isinstance(values, dict):
        for idx_str, value in values.items():
            idx = int(idx_str)
            record = {"value": value}
            remaining = idx
            for i in range(len(size) - 1, -1, -1):
                dim_idx = remaining % size[i]
                remaining //= size[i]
                dim_name = dim_keys[i]
                labels = dim_labels.get(dim_name, {})
                record[dim_name] = labels.get(dim_idx, str(dim_idx))
            records.append(record)

    return pd.DataFrame(records)
