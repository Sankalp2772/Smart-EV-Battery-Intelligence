"""Database engine and session management."""

from typing import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from backend.app.core.config import settings
from backend.app.core.logging import logger


def get_engine(db_url: str = settings.DATABASE_URL):
    """
    Create and return a configured SQLAlchemy engine.
    If the configured primary database (e.g. PostgreSQL) is unreachable,
    automatically fallback to a local SQLite database for continuous operation.
    """
    connect_args = {}
    if db_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    try:
        primary_engine = create_engine(
            db_url,
            echo=False,
            connect_args=connect_args,
            pool_pre_ping=True,
        )
        # Probe connection to verify database server is actually reachable
        with primary_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info(f"Connected successfully to primary database: {primary_engine.url.render_as_string(hide_password=True)}")
        return primary_engine
    except Exception as exc:
        if not db_url.startswith("sqlite"):
            logger.warning(
                f"Primary database connection failed ({exc}). "
                "Automatically activating local SQLite fallback database: smart_ev_battery.db"
            )
            fallback_url = "sqlite:///./smart_ev_battery.db"
            return create_engine(
                fallback_url,
                echo=False,
                connect_args={"check_same_thread": False},
                pool_pre_ping=True,
            )
        raise exc


engine = get_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding an isolated database session."""
    db = SessionLocal()
    try:
        yield db
    except Exception as exc:
        db.rollback()
        logger.error(f"Database session rollback due to exception: {exc}")
        raise
    finally:
        db.close()

