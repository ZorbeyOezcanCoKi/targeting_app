"""Preview & Visualization - Show targeting results on a map."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
import pandas as pd

st.title("Vorschau & Karte")

if "targeting_result" not in st.session_state or st.session_state.targeting_result is None:
    st.info("Erstelle zuerst eine Zielgruppe auf der **Zielgruppe bauen**-Seite.")
    st.stop()

result = st.session_state.targeting_result

# Summary metrics
st.subheader(f"Zielgruppe: {result.group_name}")

col1, col2, col3 = st.columns(3)
col1.metric("Regionen", f"{result.total_regions:,}")
col2.metric("Geschätzte Bevölkerung", f"{result.total_population:,}")
col3.metric("Kriterien", len(result.criteria_summary.split(" UND ")))

st.markdown(f"**Kriterien:** {result.criteria_summary}")

st.divider()

# Map visualization
st.subheader("Karte")

# Build map data from regions that have coordinates
map_data = []
for r in result.regions:
    if r.lat and r.lon:
        map_data.append({
            "lat": r.lat,
            "lon": r.lon,
            "name": r.plz or r.region_key,
            "population": r.population or 0,
        })

if map_data:
    map_df = pd.DataFrame(map_data)
    st.map(map_df, latitude="lat", longitude="lon")
    st.caption(f"{len(map_data)} Regionen mit Koordinaten auf der Karte")
else:
    st.info(
        "Keine Koordinaten verfügbar. Koordinaten werden beim Setup "
        "aus PLZ-Centroiden geladen."
    )

st.divider()

# Distribution charts
st.subheader("Verteilung")

# Bundesland distribution
regions_df = pd.DataFrame([
    {
        "PLZ": r.plz or r.region_key,
        "Gemeinde": r.gemeinde_name or "",
        "Kreis": r.kreis_name or "",
        "Bundesland": r.land_name or "",
        "Bevölkerung": r.population or 0,
    }
    for r in result.regions
])

if not regions_df.empty and "Bundesland" in regions_df.columns:
    land_counts = regions_df.groupby("Bundesland").agg(
        Regionen=("PLZ", "count"),
        Bevölkerung=("Bevölkerung", "sum"),
    ).sort_values("Regionen", ascending=False)

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**Regionen pro Bundesland**")
        st.bar_chart(land_counts["Regionen"])
    with col2:
        st.markdown("**Bevölkerung pro Bundesland**")
        st.bar_chart(land_counts["Bevölkerung"])

st.divider()

# Full data table
st.subheader("Alle Regionen")
st.dataframe(regions_df, use_container_width=True, hide_index=True)
