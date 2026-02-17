"""Generic CSV/Excel export module.

Exports the full targeting result with all available data columns.
"""

import io
import json

import pandas as pd

from app.export.base import BaseExporter


class GenericExporter(BaseExporter):
    """Export targeting data as generic CSV or Excel."""

    def generate_geo_targeting(self) -> str:
        """Generate a comprehensive CSV with all region data."""
        records = []
        for region in self.result.regions:
            record = {
                "PLZ": region.plz or region.region_key,
                "Gemeinde": region.gemeinde_name or "",
                "Kreis": region.kreis_name or "",
                "Bundesland": region.land_name or "",
                "NUTS3": region.nuts3 or "",
                "Wahlkreis": region.wahlkreis_name or "",
                "Bevölkerung": region.population or "",
                "Breitengrad": region.lat or "",
                "Längengrad": region.lon or "",
            }
            # Add any extra data values
            for key, val in region.data_values.items():
                record[key] = val
            records.append(record)

        df = pd.DataFrame(records)
        return df.to_csv(index=False, encoding="utf-8")

    def generate_audience_template(self) -> str:
        """Generate a generic audience template CSV."""
        return self.generate_geo_targeting()

    def generate_excel(self) -> bytes:
        """Generate an Excel file with the targeting results."""
        records = []
        for region in self.result.regions:
            records.append({
                "PLZ": region.plz or region.region_key,
                "Gemeinde": region.gemeinde_name or "",
                "Kreis": region.kreis_name or "",
                "Bundesland": region.land_name or "",
                "NUTS3": region.nuts3 or "",
                "Wahlkreis": region.wahlkreis_name or "",
                "Bevölkerung": region.population or "",
                "Breitengrad": region.lat or "",
                "Längengrad": region.lon or "",
            })

        df = pd.DataFrame(records)
        buffer = io.BytesIO()
        df.to_excel(buffer, index=False, engine="openpyxl")
        return buffer.getvalue()

    def get_platform_instructions(self) -> str:
        return """## Generischer Export – Hinweise

Diese Datei enthält alle ausgewählten Regionen mit verfügbaren Datenpunkten.

Spalten:
- PLZ: 5-stellige Postleitzahl
- Gemeinde: Name der Gemeinde
- Kreis: Name des Kreises / der kreisfreien Stadt
- Bundesland: Name des Bundeslandes
- NUTS3: NUTS-3-Regionscode (für EU-Statistik)
- Wahlkreis: Name des Bundestagswahlkreises
- Bevölkerung: Einwohnerzahl
- Breitengrad / Längengrad: Geografische Koordinaten

Die Daten können in beliebige Targeting-Plattformen importiert oder
für eigene Analysen verwendet werden.
"""

    def get_file_extension(self) -> str:
        return "csv"
