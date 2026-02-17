"""GENESIS-Online (Destatis) data fetcher using pystatis.

Fetches demographic, economic, and education data from GENESIS-Online
and Regionaldatenbank Deutschland.

API: https://www-genesis.destatis.de/genesisWS/rest/2020/
Python wrapper: https://github.com/CorrelAid/pystatis
"""

import logging

import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

# Key GENESIS table codes for targeting
GENESIS_TABLES = {
    # Demographics
    "12411-0015": "Population by age groups and sex (Gemeinde level)",
    "12411-0012": "Population by age groups and sex (Kreis level)",
    "12211-0102": "Population by migration background (Kreis level)",
    # Households
    "12612-0003": "Private households by size (Gemeinde level)",
    # Income
    "63121-0001": "Available income per capita (Kreis level)",
    # Education
    "21111-0010": "Schools by type (Kreis level)",
}


def setup_pystatis():
    """Configure pystatis credentials for GENESIS databases."""
    try:
        import pystatis

        # Set up credentials for all three databases
        if settings.GENESIS_USERNAME:
            pystatis.setup_credentials(
                db="genesis",
                username=settings.GENESIS_USERNAME,
                password=settings.GENESIS_PASSWORD,
            )
        if settings.REGIONALDATENBANK_USERNAME:
            pystatis.setup_credentials(
                db="regio",
                username=settings.REGIONALDATENBANK_USERNAME,
                password=settings.REGIONALDATENBANK_PASSWORD,
            )
        if settings.ZENSUS_USERNAME:
            pystatis.setup_credentials(
                db="zensus",
                username=settings.ZENSUS_USERNAME,
                password=settings.ZENSUS_PASSWORD,
            )
        logger.info("pystatis credentials configured")
    except ImportError:
        logger.warning("pystatis not installed, GENESIS data fetching unavailable")
    except Exception as e:
        logger.warning(f"Failed to configure pystatis: {e}")


def fetch_table(table_code: str, db: str = "genesis") -> pd.DataFrame | None:
    """Fetch a GENESIS table and return as pandas DataFrame.

    Args:
        table_code: The GENESIS table code (e.g. "12411-0015")
        db: Database to query - "genesis", "regio", or "zensus"

    Returns:
        DataFrame with the table data, or None if fetch failed
    """
    try:
        from pystatis import Table

        logger.info(f"Fetching table {table_code} from {db}...")
        table = Table(name=table_code, db_name=db)
        table.get_data()
        df = table.data

        if df is not None:
            logger.info(f"Fetched {table_code}: {len(df)} rows, {len(df.columns)} columns")
        return df
    except Exception as e:
        logger.error(f"Failed to fetch table {table_code}: {e}")
        return None


def fetch_population_by_age_kreis() -> pd.DataFrame | None:
    """Fetch population by age group at Kreis level."""
    return fetch_table("12411-0012", db="regio")


def fetch_population_by_age_gemeinde() -> pd.DataFrame | None:
    """Fetch population by age group at Gemeinde level."""
    return fetch_table("12411-0015", db="regio")


def fetch_migration_background() -> pd.DataFrame | None:
    """Fetch population by migration background at Kreis level."""
    return fetch_table("12211-0102", db="genesis")


def fetch_households() -> pd.DataFrame | None:
    """Fetch private household data at Gemeinde level."""
    return fetch_table("12612-0003", db="regio")


def fetch_income_per_capita() -> pd.DataFrame | None:
    """Fetch available income per capita at Kreis level."""
    return fetch_table("63121-0001", db="regio")


def list_available_tables(search_term: str, db: str = "genesis") -> pd.DataFrame | None:
    """Search for available tables in GENESIS."""
    try:
        from pystatis import Find

        results = Find(search_term, db_name=db)
        return results.tables
    except Exception as e:
        logger.error(f"Failed to search tables: {e}")
        return None
