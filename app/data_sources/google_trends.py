"""Google Trends data fetcher using pytrends.

Provides search interest data by German region as a proxy for interest-based targeting.
Rate-limited -- results should be cached aggressively.

Library: https://github.com/GeneralMills/pytrends
"""

import logging
import time

import pandas as pd

logger = logging.getLogger(__name__)

# German Bundesland codes for Google Trends (ISO 3166-2:DE)
DE_REGIONS = {
    "DE-BW": "Baden-Württemberg",
    "DE-BY": "Bayern",
    "DE-BE": "Berlin",
    "DE-BB": "Brandenburg",
    "DE-HB": "Bremen",
    "DE-HH": "Hamburg",
    "DE-HE": "Hessen",
    "DE-MV": "Mecklenburg-Vorpommern",
    "DE-NI": "Niedersachsen",
    "DE-NW": "Nordrhein-Westfalen",
    "DE-RP": "Rheinland-Pfalz",
    "DE-SL": "Saarland",
    "DE-SN": "Sachsen",
    "DE-ST": "Sachsen-Anhalt",
    "DE-SH": "Schleswig-Holstein",
    "DE-TH": "Thüringen",
}


def fetch_interest_by_region(
    keywords: list[str],
    timeframe: str = "today 12-m",
) -> pd.DataFrame | None:
    """Fetch Google Trends interest by German region.

    Args:
        keywords: List of search terms (max 5)
        timeframe: Time range (e.g. "today 12-m", "today 3-m")

    Returns:
        DataFrame with columns: keyword, region_key, region_name, interest_score
    """
    try:
        from pytrends.request import TrendReq
    except ImportError:
        logger.warning("pytrends not installed, Google Trends data unavailable")
        return None

    pytrends = TrendReq(hl="de-DE", tz=60)

    all_results = []
    for keyword in keywords[:5]:  # Google Trends allows max 5 keywords
        try:
            pytrends.build_payload([keyword], cat=0, timeframe=timeframe, geo="DE")
            time.sleep(2)  # Rate limiting

            regional = pytrends.interest_by_region(resolution="REGION")

            if regional is not None and not regional.empty:
                for region_name, row in regional.iterrows():
                    # Map German region name to ISO code
                    region_key = _name_to_iso(region_name)
                    all_results.append({
                        "keyword": keyword,
                        "region_key": region_key,
                        "region_name": region_name,
                        "interest_score": int(row[keyword]),
                        "timeframe": timeframe,
                    })

            logger.info(f"Fetched trends for '{keyword}': {len(regional)} regions")
        except Exception as e:
            logger.warning(f"Failed to fetch trends for '{keyword}': {e}")

    if all_results:
        return pd.DataFrame(all_results)
    return None


def _name_to_iso(name: str) -> str:
    """Map Google Trends German region name to ISO 3166-2 code."""
    for code, region_name in DE_REGIONS.items():
        if name.lower() == region_name.lower():
            return code
    return f"DE-{name[:2].upper()}"
