from enum import Enum
from typing import Any

from pydantic import BaseModel


class CriterionCategory(str, Enum):
    GEOGRAPHY = "geography"
    DEMOGRAPHICS = "demographics"
    ECONOMICS = "economics"
    EDUCATION = "education"
    ELECTION = "election"
    HOUSING = "housing"
    INTEREST = "interest"


class Operator(str, Enum):
    EQUALS = "equals"
    NOT_EQUALS = "not_equals"
    GREATER_THAN = "greater_than"
    LESS_THAN = "less_than"
    GREATER_EQUAL = "greater_equal"
    LESS_EQUAL = "less_equal"
    BETWEEN = "between"
    IN_LIST = "in_list"


class OutputResolution(str, Enum):
    PLZ = "plz"
    GEMEINDE = "gemeinde"
    KREIS = "kreis"


class TargetingCriterion(BaseModel):
    category: CriterionCategory
    field: str
    operator: Operator
    value: Any  # str, float, int, list depending on operator


class TargetingGroupInput(BaseModel):
    name: str
    description: str = ""
    criteria: list[TargetingCriterion]
    logic: str = "AND"  # AND or OR
    output_resolution: OutputResolution = OutputResolution.PLZ


class TargetedRegion(BaseModel):
    region_key: str
    region_type: str
    plz: str | None = None
    gemeinde_name: str | None = None
    kreis_name: str | None = None
    land_name: str | None = None
    nuts3: str | None = None
    wahlkreis_name: str | None = None
    population: int | None = None
    lat: float | None = None
    lon: float | None = None
    data_values: dict[str, Any] = {}


class TargetingResult(BaseModel):
    group_name: str
    criteria_summary: str
    total_regions: int
    total_population: int
    regions: list[TargetedRegion]


class ExportPlatform(str, Enum):
    META = "meta"
    TIKTOK = "tiktok"
    GOOGLE = "google"
    GENERIC = "generic"


class ExportConfig(BaseModel):
    platform: ExportPlatform
    export_type: str = "geo_targeting"  # geo_targeting or custom_audience
    include_metadata: bool = True
