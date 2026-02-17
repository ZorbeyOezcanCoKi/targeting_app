"""Streamlit main application."""

import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st

st.set_page_config(
    page_title="Targeting App",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("Targeting App")
st.markdown("""
Willkommen zur **Targeting App** -- dem Tool zum Erstellen von Zielgruppen
für politische und Marketing-Kampagnen in Deutschland.

### So funktioniert's:

1. **Datenstatus** -- Prüfe, welche Daten geladen sind
2. **Daten erkunden** -- Durchsuche verfügbare Daten nach Region
3. **Zielgruppe bauen** -- Definiere Kriterien (Demografie, Wahlen, Wirtschaft...)
4. **Vorschau** -- Visualisiere die Zielgruppe auf einer Karte
5. **Exportieren** -- Lade die Zielgruppe als PLZ-Liste oder CSV herunter
6. **Gespeicherte Gruppen** -- Verwalte deine Zielgruppen

Nutze die Seitenleiste, um zwischen den Seiten zu navigieren.
""")

# Initialize database on first run
from app.db.database import init_db
init_db()
