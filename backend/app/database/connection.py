
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL


# Ensure the SQLite database directory exists.
if DATABASE_URL.startswith("sqlite:///"):
    database_path = DATABASE_URL.replace("sqlite:///", "", 1)
    if database_path != ":memory:":
        Path(database_path).parent.mkdir(parents=True, exist_ok=True)


# SQLite requires this option for FastAPI's threaded request handling.
connect_args = (
    {"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {}
)

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def get_db():
    """Provide a database session and close it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def run_migrations():
    """Apply safe, incremental database schema migrations."""
    if not DATABASE_URL.startswith("sqlite"):
        return

    inspector = inspect(engine)

    if "research_threads" not in inspector.get_table_names():
        return

    columns = {
        column["name"]
        for column in inspector.get_columns("research_threads")
    }

    if "user_id" not in columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "ALTER TABLE research_threads "
                    "ADD COLUMN user_id INTEGER REFERENCES users(id)"
                )
            )


def init_db():
    """Create tables and apply incremental schema migrations."""
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    run_migrations()
