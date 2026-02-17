from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class GeoCrosswalk(Base):
    """Maps between all geographic hierarchies: PLZ <-> Gemeinde <-> Kreis <-> NUTS <-> Wahlkreis"""

    __tablename__ = "geo_crosswalk"

    id = Column(Integer, primary_key=True)
    plz = Column(String(5), nullable=False, index=True)
    gemeinde_ags = Column(String(8), nullable=False, index=True)
    gemeinde_name = Column(String(200))
    kreis_ags = Column(String(5), index=True)
    kreis_name = Column(String(200))
    regbez_key = Column(String(4))
    regbez_name = Column(String(200))
    land_key = Column(String(2))
    land_name = Column(String(100))
    nuts1 = Column(String(5), index=True)
    nuts2 = Column(String(5), index=True)
    nuts3 = Column(String(5), index=True)
    wahlkreis_nr = Column(Integer, index=True)
    wahlkreis_name = Column(String(200))
    lat = Column(Float)
    lon = Column(Float)
    population = Column(Integer)
    area_km2 = Column(Float)

    __table_args__ = (
        Index("idx_crosswalk_plz_ags", "plz", "gemeinde_ags", unique=True),
    )


class Demographics(Base):
    """Demographic data per geographic region"""

    __tablename__ = "demographics"

    id = Column(Integer, primary_key=True)
    region_key = Column(String(8), nullable=False)
    region_type = Column(String(20), nullable=False)  # plz, gemeinde, kreis
    total_population = Column(Integer)
    male_share = Column(Float)
    female_share = Column(Float)
    age_0_17_share = Column(Float)
    age_18_24_share = Column(Float)
    age_25_34_share = Column(Float)
    age_35_44_share = Column(Float)
    age_45_54_share = Column(Float)
    age_55_64_share = Column(Float)
    age_65_plus_share = Column(Float)
    migration_background_share = Column(Float)
    avg_household_size = Column(Float)
    data_source = Column(String(100))
    data_year = Column(Integer)
    updated_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_demo_region", "region_key", "region_type"),
    )


class Economics(Base):
    """Economic data per region"""

    __tablename__ = "economics"

    id = Column(Integer, primary_key=True)
    region_key = Column(String(8), nullable=False)
    region_type = Column(String(20), nullable=False)
    avg_income_eur = Column(Float)
    median_income_eur = Column(Float)
    unemployment_rate = Column(Float)
    employment_rate = Column(Float)
    gdp_per_capita = Column(Float)
    data_source = Column(String(100))
    data_year = Column(Integer)
    updated_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_econ_region", "region_key", "region_type"),
    )


class Education(Base):
    """Education level data per region"""

    __tablename__ = "education"

    id = Column(Integer, primary_key=True)
    region_key = Column(String(8), nullable=False)
    region_type = Column(String(20), nullable=False)
    no_degree_share = Column(Float)
    hauptschule_share = Column(Float)
    realschule_share = Column(Float)
    abitur_share = Column(Float)
    university_share = Column(Float)
    vocational_share = Column(Float)
    data_source = Column(String(100))
    data_year = Column(Integer)
    updated_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_edu_region", "region_key", "region_type"),
    )


class ElectionResults(Base):
    """Election results per Wahlkreis"""

    __tablename__ = "election_results"

    id = Column(Integer, primary_key=True)
    wahlkreis_nr = Column(Integer, nullable=False)
    wahlkreis_name = Column(String(200))
    election_year = Column(Integer, nullable=False)
    vote_type = Column(String(20))  # erststimme, zweitstimme
    party = Column(String(50), nullable=False)
    votes_absolute = Column(Integer)
    votes_share = Column(Float)
    votes_share_change = Column(Float)  # vs previous election
    data_source = Column(String(100))

    __table_args__ = (
        Index("idx_election_wk", "wahlkreis_nr", "election_year", "vote_type"),
    )


class SalaryData(Base):
    """Salary data from Entgeltatlas"""

    __tablename__ = "salary_data"

    id = Column(Integer, primary_key=True)
    region_key = Column(String(20))
    region_name = Column(String(200))
    occupation_kldb = Column(String(10))
    occupation_name = Column(String(300))
    level = Column(String(50))  # helfer, fachkraft, spezialist, experte
    gender = Column(String(20))  # gesamt, maennlich, weiblich
    age_group = Column(String(50))
    median_salary_eur = Column(Float)
    q1_salary_eur = Column(Float)
    q3_salary_eur = Column(Float)
    data_source = Column(String(100))
    updated_at = Column(DateTime, default=datetime.utcnow)


class Housing(Base):
    """Housing data from Zensus"""

    __tablename__ = "housing"

    id = Column(Integer, primary_key=True)
    region_key = Column(String(8), nullable=False)
    region_type = Column(String(20), nullable=False)
    owner_occupied_share = Column(Float)
    renter_share = Column(Float)
    avg_living_space_sqm = Column(Float)
    buildings_before_1950_share = Column(Float)
    buildings_after_2000_share = Column(Float)
    single_family_home_share = Column(Float)
    apartment_building_share = Column(Float)
    data_source = Column(String(100))
    data_year = Column(Integer)
    updated_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("idx_housing_region", "region_key", "region_type"),
    )


class TrendsData(Base):
    """Google Trends interest data"""

    __tablename__ = "trends_data"

    id = Column(Integer, primary_key=True)
    keyword = Column(String(200), nullable=False)
    region_key = Column(String(10), nullable=False)  # ISO 3166-2 e.g. DE-BE
    region_name = Column(String(200))
    interest_score = Column(Integer)  # 0-100
    timeframe = Column(String(50))
    fetched_at = Column(DateTime, default=datetime.utcnow)


class TargetingGroup(Base):
    """Saved targeting groups"""

    __tablename__ = "targeting_groups"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    description = Column(Text)
    criteria_json = Column(Text, nullable=False)  # JSON serialized criteria
    output_resolution = Column(String(20), default="plz")
    result_count = Column(Integer)
    total_population = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    results = relationship("TargetingGroupResult", back_populates="group", cascade="all, delete")


class TargetingGroupResult(Base):
    """Stored results (PLZ/region list) for saved targeting groups"""

    __tablename__ = "targeting_group_results"

    id = Column(Integer, primary_key=True)
    group_id = Column(Integer, ForeignKey("targeting_groups.id"), nullable=False)
    region_key = Column(String(8), nullable=False)
    region_type = Column(String(20), nullable=False)
    population = Column(Integer)
    data_json = Column(Text)  # JSON with all data values for this region

    group = relationship("TargetingGroup", back_populates="results")


class DataSource(Base):
    """Tracking table for data source status"""

    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True)
    source_name = Column(String(100), nullable=False, unique=True)
    source_type = Column(String(20))  # file, api, derived
    last_updated = Column(DateTime)
    row_count = Column(Integer)
    status = Column(String(20))  # ok, stale, error, not_loaded
    error_message = Column(Text)
