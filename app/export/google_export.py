"""Google Ads export module.

Generates:
1. PLZ list for geo-targeting
2. Customer Match CSV template
"""

from app.export.base import BaseExporter


class GoogleExporter(BaseExporter):
    """Export targeting data for Google Ads."""

    def generate_geo_targeting(self) -> str:
        """Generate PLZ list for Google Ads location targeting.

        Format: CSV with postal codes, compatible with Google Ads Editor
        bulk import and the GeoTargetConstantService.
        """
        lines = ["Postal Code,Country"]
        for plz in self.get_plz_list():
            lines.append(f"{plz},DE")
        return "\n".join(lines)

    def generate_audience_template(self) -> str:
        """Generate a Customer Match CSV template for Google Ads.

        Headers must be in English. UTF-8 encoding.
        Phone numbers in E.164 format.
        """
        lines = ["Email,Phone,First Name,Last Name,Country,Zip"]

        for region in self.result.regions:
            plz = region.plz or region.region_key
            # Pre-fill Zip and Country, leave PII empty
            lines.append(f",,,,DE,{plz}")

        return "\n".join(lines)

    def get_platform_instructions(self) -> str:
        return """## Google Ads – Anleitung

### Geo-Targeting (PLZ-Liste):
1. Öffne Google Ads: https://ads.google.com/
2. Wähle eine Kampagne → "Standorte"
3. Klicke auf "Erweiterte Suche" → "Standorte im Bulk hinzufügen"
4. Füge die PLZ-Liste ein oder lade die CSV-Datei hoch
5. Wähle "Deutschland" als Land

### Customer Match (CSV-Upload):
1. Gehe zu "Tools und Einstellungen" → "Zielgruppenverwaltung"
2. Klicke auf "+" → "Kundenliste"
3. Lade die CSV-Datei hoch (nachdem du E-Mail/Telefon-Daten ergänzt hast)
4. Mindestens 100 aktive Nutzer erforderlich
5. Kodierung: UTF-8
6. Telefonnummern im E.164-Format (+49...)
7. Verarbeitungszeit: bis zu 48 Stunden

Hinweis: Google hasht die Daten automatisch oder akzeptiert SHA256-gehashte Daten.
"""

    def get_file_extension(self) -> str:
        return "csv"
