"""Base export interface for ad platform targeting files."""

import hashlib
import re
from abc import ABC, abstractmethod

from app.models.targeting import TargetingResult


class BaseExporter(ABC):
    """Abstract base class for platform-specific exporters."""

    def __init__(self, result: TargetingResult):
        self.result = result

    @abstractmethod
    def generate_geo_targeting(self) -> str:
        """Generate a geo-targeting file (PLZ/region list).

        Returns the file content as a string.
        """
        pass

    @abstractmethod
    def generate_audience_template(self) -> str:
        """Generate a custom audience CSV template with geographic pre-filtering.

        Returns the CSV content as a string.
        """
        pass

    @abstractmethod
    def get_platform_instructions(self) -> str:
        """Return step-by-step instructions for uploading to the platform."""
        pass

    @abstractmethod
    def get_file_extension(self) -> str:
        """Return the file extension for the export file."""
        pass

    @staticmethod
    def sha256_hash(value: str) -> str:
        """Hash a value using SHA256 for ad platform custom audience upload."""
        normalized = value.strip().lower()
        return hashlib.sha256(normalized.encode("utf-8")).hexdigest()

    @staticmethod
    def format_phone_e164(phone: str, country_code: str = "49") -> str:
        """Convert a German phone number to E.164 format."""
        phone = re.sub(r"[^\d]", "", phone)
        if phone.startswith("0"):
            phone = country_code + phone[1:]
        elif not phone.startswith(country_code):
            phone = country_code + phone
        return "+" + phone

    def get_plz_list(self) -> list[str]:
        """Extract sorted, unique PLZ codes from the targeting result."""
        plz_set = set()
        for region in self.result.regions:
            if region.plz:
                plz_set.add(region.plz)
            elif region.region_type == "plz":
                plz_set.add(region.region_key)
        return sorted(plz_set)
