"""Data Explorer - Browse available data by region."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
import pandas as pd
from app.geo.crosswalk import (
    search_regions,
    get_all_bundeslaender,
    get_all_kreise,
    plz_to_gemeinden,
)

st.title("Daten erkunden")

# Geographic level selector
level = st.selectbox(
    "Geografische Ebene",
    ["Bundesland", "Kreis", "PLZ", "Gemeinde", "Wahlkreis"],
)

level_map = {
    "Bundesland": "land",
    "Kreis": "kreis",
    "PLZ": "plz",
    "Gemeinde": "gemeinde",
    "Wahlkreis": "wahlkreis",
}

if level == "Bundesland":
    # Show all Bundesländer
    laender = get_all_bundeslaender()
    if laender:
        df = pd.DataFrame(laender)
        df.columns = ["Schlüssel", "Name", "NUTS1", "Bevölkerung", "PLZ", "Kreise"]
        st.dataframe(df, use_container_width=True, hide_index=True)
    else:
        st.info("Keine Daten geladen. Bitte führe das Setup-Skript aus.")

elif level == "Kreis":
    search = st.text_input("Kreis suchen", placeholder="z.B. Berlin, München, Köln...")
    kreise = get_all_kreise()
    if kreise:
        df = pd.DataFrame(kreise)
        if search:
            df = df[df["kreis_name"].str.contains(search, case=False, na=False)]
        df.columns = ["AGS", "Name", "Bundesland", "NUTS3", "Bevölkerung", "PLZ"]
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.info(f"{len(df)} Kreise gefunden")

elif level == "PLZ":
    plz_input = st.text_input("PLZ eingeben", placeholder="z.B. 10115")
    if plz_input and len(plz_input) == 5:
        results = plz_to_gemeinden(plz_input)
        if results:
            st.subheader(f"PLZ {plz_input}")
            for r in results:
                col1, col2 = st.columns(2)
                with col1:
                    st.markdown(f"**Gemeinde:** {r.get('gemeinde_name', '-')}")
                    st.markdown(f"**Kreis:** {r.get('kreis_name', '-')}")
                    st.markdown(f"**Bundesland:** {r.get('land_name', '-')}")
                with col2:
                    st.markdown(f"**NUTS3:** {r.get('nuts3', '-')}")
                    st.markdown(f"**Wahlkreis:** {r.get('wahlkreis_name', '-')}")
                    st.markdown(f"**Bevölkerung:** {r.get('population', '-')}")
                st.divider()
        else:
            st.warning(f"PLZ {plz_input} nicht gefunden.")

else:
    # Generic search
    search = st.text_input("Suche", placeholder="Name oder Code eingeben...")
    if search and len(search) >= 2:
        results = search_regions(search, level_map.get(level))
        if results:
            df = pd.DataFrame(results)
            display_cols = [c for c in ["plz", "gemeinde_name", "kreis_name", "land_name",
                                        "wahlkreis_name", "population"] if c in df.columns]
            st.dataframe(df[display_cols], use_container_width=True, hide_index=True)
            st.info(f"{len(results)} Ergebnisse")
        else:
            st.info("Keine Ergebnisse gefunden.")
