"""Export - Generate platform-specific targeting files."""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st
from datetime import datetime

from app.export.meta_export import MetaExporter
from app.export.tiktok_export import TikTokExporter
from app.export.google_export import GoogleExporter
from app.export.generic_export import GenericExporter

st.title("Export")

if "targeting_result" not in st.session_state or st.session_state.targeting_result is None:
    st.info("Erstelle zuerst eine Zielgruppe auf der **Zielgruppe bauen**-Seite.")
    st.stop()

result = st.session_state.targeting_result

st.markdown(f"**Zielgruppe:** {result.group_name} ({result.total_regions:,} Regionen)")

st.divider()

# Platform selection
platform = st.selectbox(
    "Plattform",
    ["Meta (Facebook/Instagram)", "TikTok", "Google Ads", "Generisch (CSV)"],
)

export_type = st.radio(
    "Export-Typ",
    ["Geo-Targeting (PLZ-Liste)", "Custom-Audience-Template"],
    horizontal=True,
)

EXPORTERS = {
    "Meta (Facebook/Instagram)": MetaExporter,
    "TikTok": TikTokExporter,
    "Google Ads": GoogleExporter,
    "Generisch (CSV)": GenericExporter,
}

exporter = EXPORTERS[platform](result)

st.divider()

# Generate export
if export_type == "Geo-Targeting (PLZ-Liste)":
    content = exporter.generate_geo_targeting()
    filename = f"targeting_{platform.split()[0].lower()}_{datetime.now().strftime('%Y%m%d')}.{exporter.get_file_extension()}"
else:
    content = exporter.generate_audience_template()
    filename = f"audience_{platform.split()[0].lower()}_{datetime.now().strftime('%Y%m%d')}.csv"

# Preview
st.subheader("Vorschau")
lines = content.split("\n")
preview_lines = lines[:20]
st.code("\n".join(preview_lines), language="csv")
if len(lines) > 20:
    st.caption(f"Zeige 20 von {len(lines)} Zeilen")

# Download button
st.download_button(
    label=f"Download {filename}",
    data=content,
    file_name=filename,
    mime="text/csv" if filename.endswith(".csv") else "text/plain",
    type="primary",
    use_container_width=True,
)

# Excel export for generic
if platform == "Generisch (CSV)" and isinstance(exporter, GenericExporter):
    excel_data = exporter.generate_excel()
    st.download_button(
        label="Download als Excel",
        data=excel_data,
        file_name=f"targeting_{datetime.now().strftime('%Y%m%d')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )

st.divider()

# Platform instructions
st.subheader("Anleitung")
st.markdown(exporter.get_platform_instructions())
