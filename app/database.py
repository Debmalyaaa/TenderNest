"""Database connection, session factory and table creation."""
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import DATA_DIR, get_settings

database_url = get_settings().database_url
is_sqlite = database_url.startswith("sqlite")

connect_args = {}
if is_sqlite:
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

    # The default SQLite file lives in data/, which may not exist yet.
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)


def get_db() -> Iterator[Session]:
    """FastAPI dependency: one session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
