"""Bundeswahlleiterin Open Data parser for BTW 2025 election results.

Downloads and parses the official CSV files with election results
per Wahlkreis (constituency).

Source: https://www.bundeswahlleiterin.de/bundestagswahlen/2025/ergebnisse/opendata.html
License: Public domain (official election data)
"""

import logging
from pathlib import Path

import httpx
import pandas as pd

from app.config import settings

logger = logging.getLogger(__name__)

WAHL_DIR = settings.RAW_DATA_DIR / "wahlergebnisse"

# Key files from the Bundeswahlleiterin
FILES = {
    "kerg2": "btw25_kerg2.csv",  # Complete results with 2021 comparison
    "strukturdaten": "btw25_strukturdaten.csv",  # Structural data per Wahlkreis
}

# Base URL for BTW 2025 CSV files
BASE_CSV_URL = settings.BTW25_ERGEBNISSE_URL


async def download_election_files() -> dict[str, Path]:
    """Download BTW 2025 CSV files from Bundeswahlleiterin."""
    WAHL_DIR.mkdir(parents=True, exist_ok=True)
    downloaded = {}

    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        for key, filename in FILES.items():
            filepath = WAHL_DIR / filename
            if filepath.exists():
                logger.info(f"{filename} already downloaded, skipping.")
                downloaded[key] = filepath
                continue

            url = f"{BASE_CSV_URL}{filename}"
            logger.info(f"Downloading {filename} from {url}...")
            try:
                response = await client.get(url)
                response.raise_for_status()
                with open(filepath, "wb") as f:
                    f.write(response.content)
                downloaded[key] = filepath
                logger.info(f"Downloaded {filename}")
            except httpx.HTTPError as e:
                logger.warning(f"Failed to download {filename}: {e}")

    return downloaded


def parse_kerg2(filepath: Path) -> pd.DataFrame:
    """Parse the kerg2.csv election results file.

    The kerg2 file has a complex structure with metadata rows at the top.
    It contains results for all parties at Wahlkreis level, both
    Erststimme and Zweitstimme, with absolute numbers and percentages.

    Returns DataFrame with columns:
        wahlkreis_nr, wahlkreis_name, vote_type, party, votes_absolute, votes_share
    """
    # kerg2.csv typically has metadata in the first rows, semicolon-separated
    # Try to find the header row and parse accordingly
    try:
        # Read raw to inspect structure
        with open(filepath, "r", encoding="utf-8-sig") as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(filepath, "r", encoding="latin-1") as f:
            lines = f.readlines()

    # Find the header row (usually contains "Nr" or "Wahlkreis")
    header_idx = 0
    for i, line in enumerate(lines):
        if "Wahlkreis" in line or "Gebiet" in line or "Nr" in line.split(";")[0]:
            header_idx = i
            break

    logger.info(f"Parsing kerg2.csv, header at line {header_idx}")

    # Parse CSV from header row
    df = pd.read_csv(
        filepath,
        sep=";",
        skiprows=header_idx,
        encoding="utf-8-sig",
        low_memory=False,
    )

    logger.info(f"Parsed kerg2.csv: {len(df)} rows, columns: {list(df.columns[:10])}...")
    return df


def parse_strukturdaten(filepath: Path) -> pd.DataFrame:
    """Parse structural data per Wahlkreis (demographics, economics, etc.).

    Returns DataFrame with columns like:
        wahlkreis_nr, wahlkreis_name, bevoelkerung, flaeche,
        auslaenderanteil, arbeitslosenquote, etc.
    """
    try:
        df = pd.read_csv(filepath, sep=";", encoding="utf-8-sig", low_memory=False)
    except UnicodeDecodeError:
        df = pd.read_csv(filepath, sep=";", encoding="latin-1", low_memory=False)

    logger.info(f"Parsed strukturdaten.csv: {len(df)} rows")
    return df


def extract_party_results(kerg2_df: pd.DataFrame) -> list[dict]:
    """Extract structured party results from the parsed kerg2 DataFrame.

    Transforms the wide-format kerg2 data into a normalized list of records
    suitable for inserting into the election_results table.
    """
    results = []

    # The kerg2 format varies between elections. Common patterns:
    # Columns often include: Nr, Gebiet, gehört_zu, Wahlberechtigte, Wähler,
    # then pairs of columns for each party (Erststimme, Zweitstimme)

    # This is a simplified parser -- the exact column structure
    # needs to be adapted based on the actual file format
    logger.info(
        f"kerg2 columns: {list(kerg2_df.columns[:20])}"
    )

    return results
