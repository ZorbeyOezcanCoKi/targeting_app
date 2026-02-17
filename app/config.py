from pathlib import Path

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Project paths
    BASE_DIR: Path = Path(__file__).resolve().parent.parent
    DATA_DIR: Path = BASE_DIR / "data"
    RAW_DATA_DIR: Path = DATA_DIR / "raw"
    PROCESSED_DATA_DIR: Path = DATA_DIR / "processed"
    CACHE_DIR: Path = DATA_DIR / "cache"
    EXPORTS_DIR: Path = DATA_DIR / "exports"

    # Database
    DATABASE_URL: str = "sqlite:///data/targeting_app.db"

    # GENESIS-Online (Destatis)
    GENESIS_USERNAME: str = ""
    GENESIS_PASSWORD: str = ""

    # Regionaldatenbank
    REGIONALDATENBANK_USERNAME: str = ""
    REGIONALDATENBANK_PASSWORD: str = ""

    # Zensus 2022
    ZENSUS_USERNAME: str = ""
    ZENSUS_PASSWORD: str = ""

    # Bundesagentur für Arbeit
    BA_API_CLIENT_ID: str = ""
    BA_API_CLIENT_SECRET: str = ""

    # API URLs
    GENESIS_API_URL: str = "https://www-genesis.destatis.de/genesisWS/rest/2020"
    REGIONALDATENBANK_API_URL: str = "https://www.regionalstatistik.de/genesisws/rest/2020"
    ZENSUS_API_URL: str = "https://ergebnisse.zensus2022.de/api/rest/2020"
    EUROSTAT_API_URL: str = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
    OPENPLZ_API_URL: str = "https://openplzapi.org/de"
    BA_ENTGELTATLAS_URL: str = "https://rest.arbeitsagentur.de/infosysbub/entgeltatlas/pc/v1"

    # BKG VG250 Download
    BKG_VG250_URL: str = (
        "https://daten.gdz.bkg.bund.de/produkte/vg/vg250_ebenen_0101/"
        "aktuell/vg250_01-01.utm32s.gpkg.ebenen.zip"
    )

    # Bundeswahlleiterin
    BTW25_ERGEBNISSE_URL: str = (
        "https://www.bundeswahlleiterin.de/bundestagswahlen/2025/ergebnisse/opendata/btw25/csv/"
    )

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}


settings = Settings()
