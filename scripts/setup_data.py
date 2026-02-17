"""Initial data setup script.

Downloads and processes all required data sources, builds the crosswalk table,
and seeds the database. Run this once after installation.

Usage:
    python -m scripts.setup_data
"""

import asyncio
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings
from app.db.database import init_db, get_session
from app.db.tables import (
    GeoCrosswalk, DataSource, Demographics, Economics, Education,
    ElectionResults, TrendsData,
)
from app.api.data_routes import update_source_status

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


# ── Step 1: Build Crosswalk from OpenPLZ ───────────────────────────────

async def setup_crosswalk_from_openplz():
    """Build the crosswalk table using OpenPLZ API data."""
    from app.data_sources.openplz import fetch_all_localities
    from app.data_sources.bkg_geo import LAND_NAMES, _LAND_NUTS1_MAP

    logger.info("=== Building Crosswalk from OpenPLZ API ===")
    df = await fetch_all_localities()

    if df.empty:
        logger.error("No data from OpenPLZ API!")
        return

    logger.info(f"Processing {len(df)} locality records...")

    session = get_session()
    try:
        session.query(GeoCrosswalk).delete()
        session.commit()

        unique_pairs = df.drop_duplicates(subset=["plz", "gemeinde_ags"])
        logger.info(f"Unique PLZ-Gemeinde pairs: {len(unique_pairs)}")

        count = 0
        for _, row in unique_pairs.iterrows():
            plz = str(row["plz"]).strip()
            ags = str(row.get("gemeinde_ags", "")).strip()

            if not plz or not ags or len(plz) != 5:
                continue

            land_key = ags[:2] if len(ags) >= 2 else ""
            kreis_ags = ags[:5] if len(ags) >= 5 else ""
            regbez_key = ags[:4] if len(ags) >= 4 else ""

            nuts1_suffix = _LAND_NUTS1_MAP.get(land_key, "")
            nuts1 = f"DE{nuts1_suffix}" if nuts1_suffix else None
            nuts3 = f"DE{nuts1_suffix}{kreis_ags[2:4]}" if nuts1_suffix and len(kreis_ags) >= 4 else None

            gemeinde_name = row.get("gemeinde_name", "")
            gemeinde_type = row.get("gemeinde_type", "")

            if "kreisfrei" in gemeinde_type.lower():
                kreis_name = gemeinde_name
            else:
                kreis_name = ""

            entry = GeoCrosswalk(
                plz=plz,
                gemeinde_ags=ags,
                gemeinde_name=gemeinde_name,
                kreis_ags=kreis_ags,
                kreis_name=kreis_name,
                regbez_key=regbez_key,
                land_key=land_key,
                land_name=LAND_NAMES.get(land_key, row.get("land_name", "")),
                nuts1=nuts1,
                nuts3=nuts3,
            )
            session.add(entry)
            count += 1

            if count % 1000 == 0:
                session.commit()
                logger.info(f"  Inserted {count} records...")

        session.commit()
        logger.info(f"Crosswalk table built: {count} records")
        update_source_status("geo_crosswalk", "ok", count, "derived")
        update_source_status("plz_data", "ok", count, "api")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to build crosswalk: {e}")
        update_source_status("geo_crosswalk", "error", error_message=str(e))
        raise
    finally:
        session.close()


# ── Step 2a+2b: Enrich Crosswalk from Gemeindeverzeichnis ─────────────

def enrich_from_gemeindeverzeichnis():
    """Enrich the crosswalk with Kreis names, population, and coordinates
    from the Destatis Gemeindeverzeichnis Excel file.

    Excel structure (sheet 'Onlineprodukt_Gemeinden30092025'):
    - Col 0: Satzart (10=Land, 40=Kreis, 50=Gemeindeverband, 60=Gemeinde)
    - Col 2: Land (2 digits)
    - Col 3: RB (1 digit)
    - Col 4: Kreis (2 digits)
    - Col 5: VB (4 digits)
    - Col 6: Gem (3 digits)
    - Col 7: Name
    - Col 8: Fläche km²
    - Col 9: Bevölkerung insgesamt
    - Col 13: PLZ
    - Col 14: Längengrad (German comma format, e.g. "9,43751")
    - Col 15: Breitengrad (German comma format, e.g. "54,78252")
    """
    import openpyxl

    xlsx_path = settings.RAW_DATA_DIR / "gemeindeverzeichnis.xlsx"
    if not xlsx_path.exists():
        logger.error(f"Gemeindeverzeichnis not found at {xlsx_path}")
        return

    logger.info("=== Enriching Crosswalk from Gemeindeverzeichnis ===")

    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    ws = wb["Onlineprodukt_Gemeinden30092025"]

    # Parse Kreis rows (Satzart 40) for Kreis names
    kreis_names = {}  # kreis_ags -> name
    # Parse Gemeinde rows (Satzart 60) for population, coordinates
    gemeinde_data = {}  # gemeinde_ags -> {population, lat, lon, area}

    for row in ws.iter_rows(min_row=7, values_only=True):
        satzart = str(row[0]).strip() if row[0] else ""

        if satzart == "40":
            # Kreis row
            land = str(row[2]).strip().zfill(2) if row[2] is not None else ""
            rb = str(row[3]).strip() if row[3] is not None else "0"
            kreis = str(row[4]).strip().zfill(2) if row[4] is not None else ""
            name = str(row[7]).strip() if row[7] else ""
            k_ags = f"{land}{rb}{kreis}"
            if len(k_ags) == 5 and name:
                kreis_names[k_ags] = name

        elif satzart == "60":
            # Gemeinde row
            land = str(row[2]).strip().zfill(2) if row[2] is not None else ""
            rb = str(row[3]).strip() if row[3] is not None else "0"
            kreis = str(row[4]).strip().zfill(2) if row[4] is not None else ""
            gem = str(row[6]).strip().zfill(3) if row[6] is not None else ""
            g_ags = f"{land}{rb}{kreis}{gem}"

            population = None
            if row[9] is not None:
                try:
                    population = int(row[9])
                except (ValueError, TypeError):
                    pass

            area = None
            if row[8] is not None:
                try:
                    area = float(row[8])
                except (ValueError, TypeError):
                    pass

            lon = None
            if row[14] is not None:
                try:
                    lon_str = str(row[14]).replace(",", ".")
                    lon = float(lon_str)
                except (ValueError, TypeError):
                    pass

            lat = None
            if row[15] is not None:
                try:
                    lat_str = str(row[15]).replace(",", ".")
                    lat = float(lat_str)
                except (ValueError, TypeError):
                    pass

            if len(g_ags) == 8:
                gemeinde_data[g_ags] = {
                    "population": population,
                    "lat": lat,
                    "lon": lon,
                    "area_km2": area,
                }

    wb.close()

    logger.info(f"Parsed {len(kreis_names)} Kreise, {len(gemeinde_data)} Gemeinden from Gemeindeverzeichnis")

    # Update crosswalk in database
    session = get_session()
    try:
        all_rows = session.query(GeoCrosswalk).all()
        updated_kreis = 0
        updated_pop = 0
        updated_coords = 0

        for row in all_rows:
            changed = False

            # Update Kreis name
            if row.kreis_ags and row.kreis_ags in kreis_names:
                if not row.kreis_name or row.kreis_name == "":
                    row.kreis_name = kreis_names[row.kreis_ags]
                    updated_kreis += 1
                    changed = True

            # Update population, coordinates, area from Gemeinde data
            if row.gemeinde_ags and row.gemeinde_ags in gemeinde_data:
                gd = gemeinde_data[row.gemeinde_ags]
                if gd["population"] is not None and row.population is None:
                    row.population = gd["population"]
                    updated_pop += 1
                    changed = True
                if gd["lat"] is not None and row.lat is None:
                    row.lat = gd["lat"]
                    row.lon = gd["lon"]
                    updated_coords += 1
                    changed = True
                if gd["area_km2"] is not None and row.area_km2 is None:
                    row.area_km2 = gd["area_km2"]
                    changed = True

        session.commit()
        logger.info(f"Enriched crosswalk: {updated_kreis} Kreis names, "
                     f"{updated_pop} populations, {updated_coords} coordinates")
        update_source_status("gemeindeverzeichnis", "ok", len(gemeinde_data), "file")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to enrich crosswalk: {e}")
        raise
    finally:
        session.close()


# ── Step 2c: Enrich Wahlkreis mapping ─────────────────────────────────

async def enrich_wahlkreise():
    """Download Wahlkreis-Gemeinde mapping from Bundeswahlleiterin
    and update the crosswalk table.
    """
    import httpx

    logger.info("=== Enriching Wahlkreis mapping ===")

    wk_gem_url = (
        "https://www.bundeswahlleiterin.de/dam/jcr/"
        "aa868597-0e60-476c-bd2b-279c1e9a142a/"
        "btw25_wkr_gemeinden_20241130_utf8.csv"
    )
    wk_names_url = (
        "https://www.bundeswahlleiterin.de/dam/jcr/"
        "17e066f6-a0af-42df-a5d2-365dc87769ab/"
        "btw25_wahlkreisnamen_utf8.csv"
    )

    wahl_dir = settings.RAW_DATA_DIR / "wahlergebnisse"
    wahl_dir.mkdir(parents=True, exist_ok=True)

    async with httpx.AsyncClient(timeout=60.0, follow_redirects=True) as client:
        # Download Wahlkreis-Gemeinde mapping
        wk_gem_path = wahl_dir / "btw25_wkr_gemeinden.csv"
        if not wk_gem_path.exists():
            try:
                resp = await client.get(wk_gem_url)
                resp.raise_for_status()
                wk_gem_path.write_bytes(resp.content)
                logger.info(f"Downloaded Wahlkreis-Gemeinde mapping ({len(resp.content)} bytes)")
            except Exception as e:
                logger.warning(f"Failed to download Wahlkreis-Gemeinde CSV: {e}")
                return

        # Download Wahlkreis names
        wk_names_path = wahl_dir / "btw25_wahlkreisnamen.csv"
        if not wk_names_path.exists():
            try:
                resp = await client.get(wk_names_url)
                resp.raise_for_status()
                wk_names_path.write_bytes(resp.content)
                logger.info(f"Downloaded Wahlkreis names ({len(resp.content)} bytes)")
            except Exception as e:
                logger.warning(f"Failed to download Wahlkreis names CSV: {e}")

    # Parse Wahlkreis names
    # CSV format: comment lines start with #, then header: WKR_NR;WKR_NAME;LAND_NR;LAND_NAME;LAND_ABK
    import pandas as pd
    wk_name_map = {}  # nr -> name
    if wk_names_path.exists():
        try:
            df_names = pd.read_csv(wk_names_path, sep=";", encoding="utf-8-sig", comment="#")
            logger.info(f"Wahlkreis names: {len(df_names)} rows, columns: {list(df_names.columns)}")
            for _, row in df_names.iterrows():
                try:
                    nr = int(row.iloc[0])
                    name = str(row.iloc[1]).strip()
                    wk_name_map[nr] = name
                except (ValueError, TypeError):
                    continue
            logger.info(f"Parsed {len(wk_name_map)} Wahlkreis names")
        except Exception as e:
            logger.warning(f"Failed to parse Wahlkreis names: {e}")

    # Parse Wahlkreis-Gemeinde mapping
    # CSV format: comment lines start with #, then header:
    # Wahlkreis-Nr;Wahlkreis-Bez;RGS_Land;RGS_RegBez;RGS_Kreis;RGS_GemVerband;RGS_Gemeinde;...
    if not wk_gem_path.exists():
        return

    try:
        df = pd.read_csv(wk_gem_path, sep=";", encoding="utf-8-sig", comment="#",
                         dtype=str, keep_default_na=False)
        logger.info(f"Wahlkreis-Gemeinde mapping: {len(df)} rows, columns: {list(df.columns)}")
    except Exception as e:
        logger.error(f"Failed to parse Wahlkreis-Gemeinde CSV: {e}")
        return

    # Build mapping: gemeinde_ags -> wahlkreis_nr
    # AGS = RGS_Land(2) + RGS_RegBez(1) + RGS_Kreis(2) + RGS_Gemeinde(3) = 8 digits
    ags_to_wk = {}
    for _, row in df.iterrows():
        try:
            wk_nr = int(row.iloc[0])  # Wahlkreis-Nr
            land = str(row.iloc[2]).strip().zfill(2)
            rb = str(row.iloc[3]).strip()
            kreis = str(row.iloc[4]).strip().zfill(2)
            gem = str(row.iloc[6]).strip().zfill(3)
            ags_val = f"{land}{rb}{kreis}{gem}"
            if len(ags_val) == 8:
                ags_to_wk[ags_val] = wk_nr
        except (ValueError, TypeError, IndexError):
            continue

    logger.info(f"Parsed {len(ags_to_wk)} Gemeinde-Wahlkreis mappings")

    # Update crosswalk
    session = get_session()
    try:
        all_rows = session.query(GeoCrosswalk).all()
        updated = 0
        for row in all_rows:
            if row.gemeinde_ags and row.gemeinde_ags in ags_to_wk:
                wk_nr = ags_to_wk[row.gemeinde_ags]
                row.wahlkreis_nr = wk_nr
                row.wahlkreis_name = wk_name_map.get(wk_nr, "")
                updated += 1

        session.commit()
        logger.info(f"Updated {updated} crosswalk rows with Wahlkreis data")
        update_source_status("wahlkreis_zuordnung", "ok", updated, "file")
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to update Wahlkreis data: {e}")
        raise
    finally:
        session.close()


# ── Step 2d: NUTS2 derivation ──────────────────────────────────────────

def enrich_nuts2():
    """Derive NUTS2 codes from NUTS3 (first 4 characters)."""
    logger.info("=== Deriving NUTS2 codes ===")
    session = get_session()
    try:
        rows = session.query(GeoCrosswalk).filter(
            GeoCrosswalk.nuts3.isnot(None),
            GeoCrosswalk.nuts2.is_(None),
        ).all()

        count = 0
        for row in rows:
            if row.nuts3 and len(row.nuts3) >= 4:
                row.nuts2 = row.nuts3[:4]
                count += 1

        session.commit()
        logger.info(f"Set NUTS2 for {count} rows")
    except Exception as e:
        session.rollback()
        logger.error(f"Failed to derive NUTS2: {e}")
    finally:
        session.close()


# ── Step 3: Election Results ───────────────────────────────────────────

async def setup_election_data():
    """Download and load BTW 2025 election results."""
    import httpx
    import pandas as pd

    logger.info("=== Loading Election Data ===")

    wahl_dir = settings.RAW_DATA_DIR / "wahlergebnisse"
    wahl_dir.mkdir(parents=True, exist_ok=True)

    # Try multiple possible URLs for kerg2
    kerg2_urls = [
        # Pattern from Bundeswahlleiterin opendata page
        "https://www.bundeswahlleiterin.de/bundestagswahlen/2025/ergebnisse/opendata/btw25/csv/kerg2.csv",
        "https://www.bundeswahlleiterin.de/bundestagswahlen/2025/ergebnisse/opendata/csv/kerg2.csv",
        # Direct dam URLs (common pattern)
        "https://www.bundeswahlleiterin.de/dam/jcr/content/bundestagswahlen/2025/ergebnisse/kerg2.csv",
    ]

    # Also try Strukturdaten (always available)
    strukturdaten_url = (
        "https://www.bundeswahlleiterin.de/dam/jcr/"
        "181f9e38-38db-4f64-991c-8141dfa0f2cb/"
        "btw2025_strukturdaten.csv"
    )

    kerg2_path = wahl_dir / "kerg2.csv"
    strukturdaten_path = wahl_dir / "btw2025_strukturdaten.csv"

    async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
        # Try to download kerg2
        if not kerg2_path.exists():
            for url in kerg2_urls:
                try:
                    logger.info(f"Trying kerg2 URL: {url}")
                    resp = await client.get(url)
                    resp.raise_for_status()
                    # Check it's actually CSV, not HTML
                    content = resp.content
                    if b"<html" in content[:500].lower():
                        logger.warning(f"URL returned HTML, not CSV: {url}")
                        continue
                    kerg2_path.write_bytes(content)
                    logger.info(f"Downloaded kerg2.csv ({len(content)} bytes)")
                    break
                except Exception as e:
                    logger.warning(f"Failed: {url} → {e}")

        # Download Strukturdaten
        if not strukturdaten_path.exists():
            try:
                resp = await client.get(strukturdaten_url)
                resp.raise_for_status()
                content = resp.content
                if b"<html" not in content[:500].lower():
                    strukturdaten_path.write_bytes(content)
                    logger.info(f"Downloaded Strukturdaten ({len(content)} bytes)")
            except Exception as e:
                logger.warning(f"Failed to download Strukturdaten: {e}")

    # Parse kerg2 if available
    if kerg2_path.exists():
        try:
            _load_kerg2_to_db(kerg2_path)
        except Exception as e:
            logger.error(f"Failed to parse kerg2: {e}")
            update_source_status("wahlergebnisse", "error", error_message=str(e))

    # Parse Strukturdaten if available (fallback / additional data)
    if strukturdaten_path.exists():
        try:
            _load_strukturdaten_to_db(strukturdaten_path)
        except Exception as e:
            logger.warning(f"Failed to parse Strukturdaten: {e}")


def _load_kerg2_to_db(filepath: Path):
    """Parse kerg2.csv and insert into election_results table.

    kerg2.csv is a LONG-format CSV with these columns (after 9 header lines):
    Wahlart;Wahltag;Gebietsart;Gebietsnummer;Gebietsname;UegGebietsart;
    UegGebietsnummer;Gruppenart;Gruppenname;Gruppenreihenfolge;Stimme;
    Anzahl;Prozent;VorpAnzahl;VorpProzent;DiffProzent;DiffProzentPkt;
    Bemerkung;Gewählt

    Each row = one data point. We want:
    - Gebietsart == "Wahlkreis" (skip Bund/Land)
    - Gruppenart == "Partei" (skip System-Gruppe)
    - Stimme: 1 = Erststimme, 2 = Zweitstimme
    """
    import pandas as pd

    logger.info(f"Parsing kerg2 from {filepath}...")

    # Find the header row (contains "Wahlart;Wahltag;Gebietsart")
    header_idx = 0
    for enc in ["utf-8-sig", "utf-8", "latin-1"]:
        try:
            with open(filepath, "r", encoding=enc) as f:
                for i, line in enumerate(f):
                    if line.startswith("Wahlart;"):
                        header_idx = i
                        break
            break
        except UnicodeDecodeError:
            continue

    logger.info(f"kerg2 header at line {header_idx}")

    # Parse CSV
    df = pd.read_csv(filepath, sep=";", skiprows=header_idx, encoding="utf-8-sig",
                      low_memory=False, dtype={"Gebietsnummer": str})
    logger.info(f"kerg2 parsed: {len(df)} rows, columns: {list(df.columns)}")

    # Filter: Wahlkreis-level, Partei only
    wk_mask = df["Gebietsart"] == "Wahlkreis"
    party_mask = df["Gruppenart"] == "Partei"
    filtered = df[wk_mask & party_mask].copy()
    logger.info(f"Filtered to {len(filtered)} Wahlkreis+Partei rows")

    session = get_session()
    try:
        session.query(ElectionResults).filter_by(election_year=2025).delete()
        session.commit()

        count = 0
        for _, row in filtered.iterrows():
            try:
                wk_nr = int(row["Gebietsnummer"])
            except (ValueError, TypeError):
                continue

            wk_name = str(row.get("Gebietsname", "")).strip()
            party = str(row.get("Gruppenname", "")).strip()
            stimme = row.get("Stimme")
            vote_type = "erststimme" if str(stimme) == "1" else "zweitstimme"

            # Parse vote count and share
            votes_abs = None
            votes_share = None
            votes_share_change = None

            try:
                val = row.get("Anzahl")
                if pd.notna(val):
                    votes_abs = int(float(str(val).replace(",", ".")))
            except (ValueError, TypeError):
                pass

            try:
                val = row.get("Prozent")
                if pd.notna(val):
                    votes_share = float(str(val).replace(",", "."))
            except (ValueError, TypeError):
                pass

            try:
                val = row.get("DiffProzentPkt")
                if pd.notna(val):
                    votes_share_change = float(str(val).replace(",", "."))
            except (ValueError, TypeError):
                pass

            entry = ElectionResults(
                wahlkreis_nr=wk_nr,
                wahlkreis_name=wk_name,
                election_year=2025,
                vote_type=vote_type,
                party=party,
                votes_absolute=votes_abs,
                votes_share=votes_share,
                votes_share_change=votes_share_change,
                data_source="bundeswahlleiterin_kerg2",
            )
            session.add(entry)
            count += 1

            if count % 5000 == 0:
                session.commit()

        session.commit()
        logger.info(f"Loaded {count} election result records")
        update_source_status("wahlergebnisse", "ok", count, "file")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load kerg2: {e}")
        update_source_status("wahlergebnisse", "error", error_message=str(e))
        raise
    finally:
        session.close()


def _load_strukturdaten_to_db(filepath: Path):
    """Parse BTW 2025 Strukturdaten per Wahlkreis and load into DB.

    Loads: unemployment rates, Ausländeranteil, Bildungsabschlüsse, GDP per capita.
    Data is at Wahlkreis level → mapped to Kreise via crosswalk.
    """
    import pandas as pd
    from collections import defaultdict

    logger.info(f"Parsing Strukturdaten from {filepath}...")

    # Find the real header row (starts with "Land;")
    header_idx = 0
    with open(filepath, "r", encoding="utf-8-sig") as f:
        for i, line in enumerate(f):
            if line.startswith("Land;"):
                header_idx = i
                break

    df = pd.read_csv(filepath, sep=";", skiprows=header_idx, encoding="utf-8-sig",
                      low_memory=False, dtype=str, keep_default_na=False)
    logger.info(f"Strukturdaten: {len(df)} rows")

    # Find column names by substring matching
    def find_col(substring, substring2=None):
        for c in df.columns:
            if substring in c and (substring2 is None or substring2 in c):
                return c
        return None

    wknr_col = find_col("Wahlkreis-Nr") or df.columns[1]
    unemp_col = find_col("Arbeitslosenquote", "insgesamt")
    foreign_col = find_col("Ausländer")
    gdp_col = find_col("Bruttoinlandsprodukt")
    # Education columns
    no_degree_col = find_col("ohne Hauptschulabschluss")
    hauptschule_col = find_col("mit Hauptschulabschluss")
    realschule_col = find_col("mit mittlerem Schulabschluss")
    abitur_col = find_col("Fachhochschulreife")

    logger.info(f"Columns found: unemp={unemp_col is not None}, foreign={foreign_col is not None}, "
                f"gdp={gdp_col is not None}, education={abitur_col is not None}")

    def parse_float(val):
        try:
            return float(str(val).replace(",", ".").strip())
        except (ValueError, TypeError):
            return None

    # Parse all Wahlkreis data (skip aggregate rows with Nr >= 900)
    wk_data = {}  # wahlkreis_nr -> dict of values
    for _, row in df.iterrows():
        try:
            wk_nr = int(row[wknr_col])
        except (ValueError, TypeError):
            continue
        if wk_nr >= 900:
            continue

        data = {}
        if unemp_col:
            data["unemployment_rate"] = parse_float(row[unemp_col])
        if foreign_col:
            data["foreign_share"] = parse_float(row[foreign_col])
        if gdp_col:
            data["gdp_per_capita"] = parse_float(row[gdp_col])
        if no_degree_col:
            data["no_degree_share"] = parse_float(row[no_degree_col])
        if hauptschule_col:
            data["hauptschule_share"] = parse_float(row[hauptschule_col])
        if realschule_col:
            data["realschule_share"] = parse_float(row[realschule_col])
        if abitur_col:
            data["abitur_share"] = parse_float(row[abitur_col])

        wk_data[wk_nr] = data

    logger.info(f"Parsed data for {len(wk_data)} Wahlkreise")

    # Map Wahlkreis -> Kreise via crosswalk
    session = get_session()
    try:
        # Build Kreis -> [Wahlkreis data] mapping
        kreis_values = defaultdict(list)
        crosswalk_rows = session.query(
            GeoCrosswalk.kreis_ags, GeoCrosswalk.wahlkreis_nr
        ).filter(
            GeoCrosswalk.wahlkreis_nr.isnot(None),
            GeoCrosswalk.kreis_ags.isnot(None),
        ).distinct().all()

        for kreis_ags, wk_nr in crosswalk_rows:
            if wk_nr in wk_data:
                kreis_values[kreis_ags].append(wk_data[wk_nr])

        logger.info(f"Mapped to {len(kreis_values)} Kreise")

        def avg_field(values_list, field):
            vals = [v[field] for v in values_list if v.get(field) is not None]
            return round(sum(vals) / len(vals), 1) if vals else None

        # === Update Economics (unemployment, GDP) ===
        econ_updated = 0
        econ_created = 0
        for kreis_ags, values in kreis_values.items():
            unemp = avg_field(values, "unemployment_rate")
            gdp = avg_field(values, "gdp_per_capita")

            existing = session.query(Economics).filter_by(
                region_key=kreis_ags, region_type="kreis"
            ).first()

            if existing:
                if unemp is not None:
                    existing.unemployment_rate = unemp
                if gdp is not None:
                    existing.gdp_per_capita = gdp
                econ_updated += 1
            else:
                entry = Economics(
                    region_key=kreis_ags,
                    region_type="kreis",
                    unemployment_rate=unemp,
                    gdp_per_capita=gdp,
                    data_source="bundeswahlleiterin_strukturdaten",
                    data_year=2024,
                )
                session.add(entry)
                econ_created += 1

        session.commit()
        logger.info(f"Economics: {econ_updated} updated, {econ_created} created")

        # === Update Demographics (Ausländeranteil) ===
        demo_updated = 0
        for kreis_ags, values in kreis_values.items():
            foreign = avg_field(values, "foreign_share")
            if foreign is None:
                continue

            existing = session.query(Demographics).filter_by(
                region_key=kreis_ags, region_type="kreis"
            ).first()

            if existing:
                existing.migration_background_share = foreign
                demo_updated += 1

        session.commit()
        logger.info(f"Demographics: {demo_updated} updated with Ausländeranteil")

        # === Load Education data ===
        session.query(Education).delete()
        session.commit()

        edu_count = 0
        for kreis_ags, values in kreis_values.items():
            no_deg = avg_field(values, "no_degree_share")
            haupt = avg_field(values, "hauptschule_share")
            real = avg_field(values, "realschule_share")
            abi = avg_field(values, "abitur_share")

            if abi is not None:
                entry = Education(
                    region_key=kreis_ags,
                    region_type="kreis",
                    no_degree_share=no_deg,
                    hauptschule_share=haupt,
                    realschule_share=real,
                    abitur_share=abi,
                    data_source="bundeswahlleiterin_strukturdaten",
                    data_year=2022,
                )
                session.add(entry)
                edu_count += 1

        session.commit()
        logger.info(f"Education: {edu_count} records loaded")
        update_source_status("strukturdaten", "ok",
                             econ_updated + econ_created + demo_updated + edu_count, "file")
        update_source_status("genesis_bildung", "ok", edu_count, "file")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load Strukturdaten: {e}")
        raise
    finally:
        session.close()


# ── Step 4: Demographics from GENESIS ──────────────────────────────────

def setup_genesis_data():
    """Load demographic and economic data via pystatis.

    pystatis auto-detects the database (genesis/regio/zensus) from the table name.
    Credentials must be set in ~/.pystatis/config.ini (done during .env setup).
    """
    logger.info("=== Loading GENESIS Data ===")

    try:
        from pystatis import Table
    except ImportError:
        logger.warning("pystatis not installed, skipping GENESIS data")
        return

    _load_population_data()
    _load_income_data()


def _load_population_data():
    """Load population by age group at Kreis level.

    Table 12411-0017 returns long-format data with columns:
    - Stichtag, AGS__Code, AGS (name), Altersgruppen, Bevölkerungsstand__Anzahl
    """
    import pandas as pd
    from pystatis import Table

    logger.info("Fetching population by age (Kreis level) via pystatis...")

    try:
        t = Table(name="12411-0017")
        t.get_data(timeslices="1", regionalvariable="KREISE")
        df = t.data
    except Exception as e:
        logger.warning(f"Failed to fetch 12411-0017: {e}")
        update_source_status("genesis_demografie", "error", error_message=str(e))
        return

    if df is None or df.empty:
        logger.warning("No population data returned")
        return

    logger.info(f"Population data: {len(df)} rows, columns: {list(df.columns)}")

    # Expected columns: Stichtag, AGS__Code, AGS, Altersgruppen, Bevölkerungsstand__Anzahl
    ags_col = [c for c in df.columns if "code" in c.lower() or "schlüssel" in c.lower()]
    ags_col = ags_col[0] if ags_col else df.columns[1]
    age_col = [c for c in df.columns if "alter" in c.lower()]
    age_col = age_col[0] if age_col else df.columns[3]
    val_col = [c for c in df.columns if "anzahl" in c.lower() or "bevölkerung" in c.lower()]
    val_col = val_col[0] if val_col else df.columns[-1]

    logger.info(f"Using: ags={ags_col}, age={age_col}, val={val_col}")

    # Age group mapping to our schema
    AGE_MAPPING = {
        "Insgesamt": "total",
        "unter 3 Jahre": "0_17",
        "3 bis unter 6 Jahre": "0_17",
        "6 bis unter 10 Jahre": "0_17",
        "10 bis unter 15 Jahre": "0_17",
        "15 bis unter 18 Jahre": "0_17",
        "18 bis unter 20 Jahre": "18_24",
        "20 bis unter 25 Jahre": "18_24",
        "25 bis unter 30 Jahre": "25_34",
        "30 bis unter 35 Jahre": "25_34",
        "35 bis unter 40 Jahre": "35_44",
        "40 bis unter 45 Jahre": "35_44",
        "45 bis unter 50 Jahre": "45_54",
        "50 bis unter 55 Jahre": "45_54",
        "55 bis unter 60 Jahre": "55_64",
        "60 bis unter 65 Jahre": "55_64",
        "65 bis unter 75 Jahre": "65_plus",
        "75 Jahre und mehr": "65_plus",
    }

    session = get_session()
    try:
        session.query(Demographics).delete()
        session.commit()

        # Pivot: group by AGS, sum population by our age buckets
        kreise = df[ags_col].unique()
        count = 0
        for kreis_code in kreise:
            kreis_str = str(kreis_code).strip()
            if not kreis_str or len(kreis_str) != 5:
                continue

            subset = df[df[ags_col] == kreis_code]
            total_pop = None
            age_buckets = {"0_17": 0, "18_24": 0, "25_34": 0, "35_44": 0,
                           "45_54": 0, "55_64": 0, "65_plus": 0}

            for _, row in subset.iterrows():
                age_group = str(row[age_col]).strip()
                try:
                    val = int(float(str(row[val_col]).replace(",", ".")))
                except (ValueError, TypeError):
                    continue

                if age_group == "Insgesamt":
                    total_pop = val
                else:
                    bucket = AGE_MAPPING.get(age_group)
                    if bucket and bucket != "total":
                        age_buckets[bucket] += val

            if total_pop and total_pop > 0:
                entry = Demographics(
                    region_key=kreis_str,
                    region_type="kreis",
                    total_population=total_pop,
                    age_0_17_share=round(age_buckets["0_17"] / total_pop * 100, 2),
                    age_18_24_share=round(age_buckets["18_24"] / total_pop * 100, 2),
                    age_25_34_share=round(age_buckets["25_34"] / total_pop * 100, 2),
                    age_35_44_share=round(age_buckets["35_44"] / total_pop * 100, 2),
                    age_45_54_share=round(age_buckets["45_54"] / total_pop * 100, 2),
                    age_55_64_share=round(age_buckets["55_64"] / total_pop * 100, 2),
                    age_65_plus_share=round(age_buckets["65_plus"] / total_pop * 100, 2),
                    data_source="regionaldatenbank_12411-0017",
                    data_year=2024,
                )
                session.add(entry)
                count += 1

        session.commit()
        logger.info(f"Loaded {count} demographic records (Kreise with age breakdown)")
        update_source_status("genesis_demografie", "ok", count, "api")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load demographics: {e}")
        update_source_status("genesis_demografie", "error", error_message=str(e))
    finally:
        session.close()


def _load_income_data():
    """Load income data at Kreis level from Regionaldatenbank.

    Table 82000-07-01-4: Verfügbares Einkommen der privaten Haushalte (Kreis-Ebene)
    """
    import pandas as pd
    from pystatis import Table

    logger.info("Fetching income data via pystatis...")

    try:
        t = Table(name="82000-07-01-4")
        t.get_data(timeslices="1")
        df = t.data
    except Exception as e:
        logger.warning(f"Failed to fetch income table: {e}")
        update_source_status("genesis_einkommen", "error", error_message=str(e))
        return

    if df is None or df.empty:
        logger.warning("No income data returned")
        return

    logger.info(f"Income data: {len(df)} rows, columns: {list(df.columns)}")
    logger.info(f"Sample:\n{df.head(3)}")

    # Identify AGS and value columns
    ags_col = [c for c in df.columns if "code" in c.lower() or "schlüssel" in c.lower()]
    ags_col = ags_col[0] if ags_col else df.columns[1]
    val_cols = [c for c in df.columns if "einkommen" in c.lower() or "verfügbar" in c.lower() or "eur" in c.lower()]

    session = get_session()
    try:
        count = 0
        for _, row in df.iterrows():
            region_key = str(row[ags_col]).strip()
            if not region_key or len(region_key) != 5:
                continue

            income = None
            for vc in val_cols:
                try:
                    income = float(str(row[vc]).replace(",", "."))
                    break
                except (ValueError, TypeError):
                    continue

            if income is not None:
                entry = Economics(
                    region_key=region_key,
                    region_type="kreis",
                    avg_income_eur=income,
                    data_source="regionaldatenbank_82000-07-01-4",
                    data_year=2022,
                )
                session.add(entry)
                count += 1

        session.commit()
        logger.info(f"Loaded {count} economics records")
        update_source_status("genesis_einkommen", "ok", count, "api")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load income data: {e}")
        update_source_status("genesis_einkommen", "error", error_message=str(e))
    finally:
        session.close()


# ── Step 5: Employment data from BA ────────────────────────────────────

async def setup_ba_data():
    """Load unemployment data from Bundesagentur für Arbeit."""
    from app.data_sources.bundesagentur import fetch_unemployment_data

    logger.info("=== Loading BA Employment Data ===")
    try:
        df = await fetch_unemployment_data()
        if df is not None and not df.empty:
            logger.info(f"BA unemployment data: {len(df)} rows")
            logger.info(f"Columns: {list(df.columns[:10])}")
            update_source_status("ba_arbeitsmarkt", "ok", len(df), "api")
        else:
            logger.warning("No unemployment data received from BA")
            update_source_status("ba_arbeitsmarkt", "error",
                                 error_message="No data received")
    except Exception as e:
        logger.error(f"Failed to load BA data: {e}")
        update_source_status("ba_arbeitsmarkt", "error", error_message=str(e))


# ── Step 6: Google Trends ──────────────────────────────────────────────

def setup_trends_data():
    """Load Google Trends interest data for targeting-relevant keywords."""
    from app.data_sources.google_trends import fetch_interest_by_region

    logger.info("=== Loading Google Trends Data ===")

    # Keywords relevant for political/demographic targeting
    keyword_groups = [
        ["CDU", "SPD", "AfD", "Grüne", "FDP"],
        ["Miete", "Eigentum", "Wohnung"],
        ["Nachhaltigkeit", "Klimaschutz"],
        ["Inflation", "Arbeitslosigkeit"],
    ]

    session = get_session()
    try:
        # Clear old trends
        session.query(TrendsData).delete()
        session.commit()

        total_count = 0
        for keywords in keyword_groups:
            logger.info(f"Fetching trends for: {keywords}")
            try:
                df = fetch_interest_by_region(keywords)
                if df is not None and not df.empty:
                    for _, row in df.iterrows():
                        entry = TrendsData(
                            keyword=row["keyword"],
                            region_key=row["region_key"],
                            region_name=row["region_name"],
                            interest_score=row["interest_score"],
                            timeframe=row.get("timeframe", "today 12-m"),
                        )
                        session.add(entry)
                        total_count += 1
                    session.commit()
                    logger.info(f"  Loaded {len(df)} trend records")
                else:
                    logger.warning(f"  No data for {keywords}")
            except Exception as e:
                logger.warning(f"  Failed for {keywords}: {e}")
                session.rollback()

        logger.info(f"Total trends loaded: {total_count}")
        update_source_status("google_trends", "ok", total_count, "api")

    except Exception as e:
        session.rollback()
        logger.error(f"Failed to load trends: {e}")
        update_source_status("google_trends", "error", error_message=str(e))
    finally:
        session.close()


# ── Main Pipeline ──────────────────────────────────────────────────────

async def main():
    """Run the full data setup pipeline."""
    logger.info("=" * 60)
    logger.info("TARGETING APP - DATA SETUP")
    logger.info("=" * 60)

    # Ensure directories exist
    for d in [settings.RAW_DATA_DIR, settings.PROCESSED_DATA_DIR,
              settings.CACHE_DIR, settings.EXPORTS_DIR]:
        d.mkdir(parents=True, exist_ok=True)

    # Initialize database
    logger.info("Initializing database...")
    init_db()

    # Step 1: Build crosswalk from OpenPLZ (skip if already loaded)
    session = get_session()
    existing_rows = session.query(GeoCrosswalk).count()
    session.close()

    if existing_rows == 0:
        await setup_crosswalk_from_openplz()
    else:
        logger.info(f"Crosswalk already has {existing_rows} rows, skipping OpenPLZ fetch.")

    # Step 2a+2b: Enrich with Gemeindeverzeichnis (Kreis names, population, coordinates)
    enrich_from_gemeindeverzeichnis()

    # Step 2c: Enrich Wahlkreis mapping
    await enrich_wahlkreise()

    # Step 2d: Derive NUTS2
    enrich_nuts2()

    # Step 3: Election data
    await setup_election_data()

    # Step 4: GENESIS demographics + economics
    setup_genesis_data()

    # Step 5: BA employment data
    await setup_ba_data()

    # Step 6: Google Trends
    setup_trends_data()

    # Print summary
    from app.geo.crosswalk import get_crosswalk_stats
    stats = get_crosswalk_stats()
    logger.info("=" * 60)
    logger.info("SETUP COMPLETE")
    logger.info(f"  PLZ:          {stats.get('unique_plz', 0):,}")
    logger.info(f"  Gemeinden:    {stats.get('unique_gemeinden', 0):,}")
    logger.info(f"  Kreise:       {stats.get('unique_kreise', 0):,}")
    logger.info(f"  Bundesländer: {stats.get('unique_laender', 0):,}")
    logger.info(f"  Wahlkreise:   {stats.get('unique_wahlkreise', 0):,}")
    logger.info("=" * 60)

    # Check enrichment stats
    session = get_session()
    try:
        with_pop = session.query(GeoCrosswalk).filter(GeoCrosswalk.population.isnot(None)).count()
        with_coords = session.query(GeoCrosswalk).filter(GeoCrosswalk.lat.isnot(None)).count()
        with_kreis = session.query(GeoCrosswalk).filter(
            GeoCrosswalk.kreis_name.isnot(None),
            GeoCrosswalk.kreis_name != "",
        ).count()
        with_nuts2 = session.query(GeoCrosswalk).filter(GeoCrosswalk.nuts2.isnot(None)).count()
        with_wk = session.query(GeoCrosswalk).filter(GeoCrosswalk.wahlkreis_nr.isnot(None)).count()

        total = session.query(GeoCrosswalk).count()
        logger.info(f"  Kreis-Name:   {with_kreis:,} / {total:,}")
        logger.info(f"  Bevölkerung:  {with_pop:,} / {total:,}")
        logger.info(f"  Koordinaten:  {with_coords:,} / {total:,}")
        logger.info(f"  NUTS2:        {with_nuts2:,} / {total:,}")
        logger.info(f"  Wahlkreis:    {with_wk:,} / {total:,}")

        # Count data tables
        from app.db.tables import Demographics, Economics, ElectionResults, TrendsData
        demo_count = session.query(Demographics).count()
        econ_count = session.query(Economics).count()
        election_count = session.query(ElectionResults).count()
        trends_count = session.query(TrendsData).count()
        logger.info(f"  Demographics: {demo_count:,} rows")
        logger.info(f"  Economics:    {econ_count:,} rows")
        logger.info(f"  Elections:    {election_count:,} rows")
        logger.info(f"  Trends:       {trends_count:,} rows")
    finally:
        session.close()

    logger.info("=" * 60)
    logger.info("Next: Run 'streamlit run frontend/app.py' to start the app")


if __name__ == "__main__":
    asyncio.run(main())
