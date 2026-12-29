"""Database connection, session factory and table creation."""
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATA_DIR, get_settings

database_url = get_settings().database_url
is_sqlite = database_url.startswith("sqlite")


def ensure_sqlite_dir() -> None:
    """Create the parent folder for file-based SQLite databases if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if not is_sqlite:
        return
    db_file = make_url(database_url).database
    if db_file and db_file != ":memory:":
        Path(db_file).parent.mkdir(parents=True, exist_ok=True)


connect_args = {}
if is_sqlite:
    ensure_sqlite_dir()
    # FastAPI handles requests on different threads; SQLite blocks that by default.
    # timeout=30: wait up to 30 s for another writer instead of failing at once.
    connect_args = {"check_same_thread": False, "timeout": 30}

engine = create_engine(database_url, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def set_sqlite_options(connection, connection_record) -> None:
    # WAL mode lets the UI read while the background pipeline writes,
    # so polling never hits "database is locked".
    cursor = connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.close()


if is_sqlite:
    # Run set_sqlite_options every time SQLAlchemy opens a new connection.
    event.listen(engine, "connect", set_sqlite_options)


class Base(DeclarativeBase):
    """Every table class inherits from this."""


def create_tables() -> None:
    # Import the models so Base knows about every table before creating them.
    import app.models  # noqa: F401

    # Ensure the database folder exists even if wiped on an ephemeral host.
    ensure_sqlite_dir()
    Base.metadata.create_all(bind=engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
