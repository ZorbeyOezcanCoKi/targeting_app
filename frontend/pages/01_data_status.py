"""Data Status Dashboard - Shows which data sources are loaded."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
import pandas as pd
from app.db.database import get_session
from app.db.tables import DataSource
from app.geo.crosswalk import get_crosswalk_stats

st.title("Datenstatus")
st.markdown("Übersicht aller Datenquellen und deren Ladestatus.")

# Crosswalk stats
try:
    stats = get_crosswalk_stats()
    if stats.get("total_rows", 0) > 0:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("PLZ", f"{stats.get('unique_plz', 0):,}")
        col2.metric("Gemeinden", f"{stats.get('unique_gemeinden', 0):,}")
        col3.metric("Kreise", f"{stats.get('unique_kreise', 0):,}")
        col4.metric("Bundesländer", f"{stats.get('unique_laender', 0):,}")
    else:
        st.warning("Geo-Crosswalk-Tabelle ist leer. Bitte führe das Setup-Skript aus:")
        st.code("python -m scripts.setup_data", language="bash")
except Exception as e:
    st.error(f"Datenbankfehler: {e}")
    st.info("Bitte führe zuerst das Setup-Skript aus:")
    st.code("python -m scripts.setup_data", language="bash")

st.divider()

# Data source status table
st.subheader("Datenquellen")

STATUS_ICONS = {
    "ok": "✅",
    "stale": "⚠️",
    "error": "❌",
    "not_loaded": "⬜",
}

SOURCE_LABELS = {
    "geo_crosswalk": "Geo-Crosswalk (PLZ↔Gemeinde↔Kreis↔NUTS)",
    "bkg_vg250": "BKG VG250 (Verwaltungsgrenzen)",
    "plz_data": "PLZ-Daten (OpenPLZ API)",
    "wahlergebnisse": "Wahlergebnisse (BTW 2025)",
    "genesis_demografie": "Demografie (GENESIS-Online)",
    "genesis_einkommen": "Einkommen (Regionaldatenbank)",
    "genesis_bildung": "Bildung (Regionaldatenbank)",
    "ba_arbeitsmarkt": "Arbeitsmarkt (Bundesagentur)",
    "eurostat_nuts": "NUTS-Regionen (Eurostat)",
    "google_trends": "Google Trends",
}

session = get_session()
try:
    sources = session.query(DataSource).all()
    source_dict = {s.source_name: s for s in sources}

    rows = []
    for name, label in SOURCE_LABELS.items():
        s = source_dict.get(name)
        status = s.status if s else "not_loaded"
        icon = STATUS_ICONS.get(status, "⬜")
        rows.append({
            "Status": f"{icon} {status}",
            "Quelle": label,
            "Zeilen": f"{s.row_count:,}" if s and s.row_count else "-",
            "Aktualisiert": s.last_updated.strftime("%d.%m.%Y %H:%M") if s and s.last_updated else "-",
            "Fehler": s.error_message or "" if s else "",
        })

    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
finally:
    session.close()

st.divider()
st.subheader("Setup")
st.markdown("""
Um die Daten erstmalig zu laden, führe folgendes Kommando aus:

```bash
python -m scripts.setup_data
```

Für API-basierte Daten (GENESIS, Entgeltatlas etc.) müssen
die Zugangsdaten in der `.env`-Datei konfiguriert sein.
""")
