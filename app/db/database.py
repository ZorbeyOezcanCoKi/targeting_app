from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.db.tables import Base


def get_db_path() -> Path:
    """Get the absolute path to the SQLite database file."""
    db_path = settings.DATA_DIR / "targeting_app.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def get_engine():
    """Create and return a SQLAlchemy engine."""
    db_path = get_db_path()
    engine = create_engine(
        f"sqlite:///{db_path}",
        echo=False,
        connect_args={"check_same_thread": False},
    )
    return engine


def init_db():
    """Create all tables in the database."""
    engine = get_engine()
    Base.metadata.create_all(engine)
    return engine


def get_session():
    """Create and return a new database session."""
    engine = get_engine()
    Session = sessionmaker(bind=engine)
    return Session()
