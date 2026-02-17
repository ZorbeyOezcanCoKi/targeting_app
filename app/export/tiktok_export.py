"""TikTok Ads export module.

Generates:
1. PLZ list for geo-targeting
2. Custom audience CSV template
"""

from app.export.base import BaseExporter


class TikTokExporter(BaseExporter):
    """Export targeting data for TikTok Ads."""

    MIN_AUDIENCE_SIZE = 1_000  # TikTok requires minimum 1,000 entries

    def generate_geo_targeting(self) -> str:
        """Generate PLZ list for TikTok Ads Manager location targeting."""
        plz_list = self.get_plz_list()
        return "\n".join(plz_list)

    def generate_audience_template(self) -> str:
        """Generate a custom audience CSV template for TikTok.

        TikTok accepts: Email, Phone, or MAID (one type per file).
        The template provides the geographic pre-filter.
        """
        lines = ["Email"]  # Header

        for region in self.result.regions:
            # Empty email placeholder -- user fills in from CRM
            lines.append("")

        return "\n".join(lines)

    def get_platform_instructions(self) -> str:
        return """## TikTok Ads Manager – Anleitung

### Geo-Targeting (PLZ-Liste):
1. Öffne den TikTok Ads Manager: https://ads.tiktok.com/
2. Erstelle eine neue Kampagne oder bearbeite eine bestehende
3. Gehe zu "Anzeigengruppe" → "Standort"
4. Wähle "Benutzerdefiniert" und gib die PLZ-Codes ein
5. Wähle "Deutschland" als Land

### Custom Audience (CSV-Upload):
1. Gehe zu "Assets" → "Zielgruppen" → "Custom Audience erstellen"
2. Wähle "Kundendatei"
3. Lade die CSV/TXT-Datei hoch (mit E-Mail- oder Telefon-Daten)
4. Mindestens 1.000 Einträge erforderlich
5. Verarbeitungszeit: 24-48 Stunden

Hinweis: TikTok hasht die Daten automatisch (SHA256/MD5).
"""

    def get_file_extension(self) -> str:
        return "txt"
