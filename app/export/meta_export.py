"""Meta (Facebook/Instagram) export module.

Generates:
1. PLZ list for geo-targeting (paste into Ads Manager "Add Locations in Bulk")
2. Custom audience CSV template (SHA256 hashed PII fields)
3. NUTS region list for EU geo-targeting via Marketing API
"""

from app.export.base import BaseExporter
from app.models.targeting import TargetingResult


class MetaExporter(BaseExporter):
    """Export targeting data for Meta (Facebook/Instagram) Ads."""

    MAX_PLZ = 50_000  # Meta's limit for bulk location upload

    def generate_geo_targeting(self) -> str:
        """Generate PLZ list for Meta Ads Manager bulk location upload.

        Format: One PLZ per line, ready for copy-paste into
        Ads Manager -> Ad Set -> Location -> "Add Locations in Bulk"
        """
        plz_list = self.get_plz_list()

        if len(plz_list) > self.MAX_PLZ:
            plz_list = plz_list[: self.MAX_PLZ]

        return "\n".join(plz_list)

    def generate_audience_template(self) -> str:
        """Generate a custom audience CSV template.

        Headers match Meta's expected format:
        email, phone, fn, ln, ct, zip, country

        The ZIP, city, and country columns are pre-filled from targeting results.
        Email, phone, fn, ln are left empty for the user to fill from their CRM.
        """
        lines = ["email,phone,fn,ln,ct,zip,country"]

        for region in self.result.regions:
            plz = region.plz or region.region_key
            city = region.gemeinde_name or region.kreis_name or ""
            # Pre-fill geographic columns, leave PII empty
            lines.append(f",,,,{city},{plz},DE")

        return "\n".join(lines)

    def generate_nuts_targeting(self) -> str:
        """Generate a list of NUTS region codes for Meta Marketing API.

        Meta supports NUTS-based geo-targeting for European campaigns.
        """
        nuts_codes = set()
        for region in self.result.regions:
            if region.nuts3:
                nuts_codes.add(region.nuts3)

        return "\n".join(sorted(nuts_codes))

    def get_platform_instructions(self) -> str:
        return """## Meta (Facebook/Instagram) Ads Manager – Anleitung

### Geo-Targeting (PLZ-Liste):
1. Öffne den Meta Ads Manager: https://business.facebook.com/adsmanager
2. Erstelle eine neue Kampagne oder bearbeite eine bestehende
3. Gehe zu "Anzeigengruppe" → "Standorte"
4. Klicke auf "Standorte in großen Mengen hinzufügen"
5. Füge die PLZ-Liste ein (eine PLZ pro Zeile)
6. Wähle "Deutschland" als Land
7. Klicke auf "Hinzufügen"

### Custom Audience (CSV-Upload):
1. Gehe zu "Zielgruppen" → "Zielgruppe erstellen" → "Custom Audience"
2. Wähle "Kundenliste"
3. Lade die CSV-Datei hoch (nachdem du E-Mail/Telefon-Daten ergänzt hast)
4. Meta hasht die Daten automatisch (oder nutze die bereits gehashte Version)

### NUTS-Targeting (Marketing API):
Die NUTS-Codes können über die Marketing API für EU-Kampagnen verwendet werden.
Siehe: https://developers.facebook.com/docs/marketing-api/audiences/reference/targeting-search/
"""

    def get_file_extension(self) -> str:
        return "txt"
