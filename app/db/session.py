"""Database connection and session management."""

from typing import Generator
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool

from app.config import settings
from app.models.database import Base


# Create database engine with connection pooling
engine = create_engine(
    str(settings.database_url),
    poolclass=QueuePool,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow,
    pool_pre_ping=True,  # Verify connections before using
    echo=settings.log_level == "DEBUG",
)


# Configure session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency function to get database session.
    Ensures proper session lifecycle management.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)


def close_db() -> None:
    """Dispose database connections."""
    engine.dispose()


# Event listener for connection pool logging (optional, for debugging)
@event.listens_for(engine, "connect")
def receive_connect(dbapi_conn, connection_record):
    """Log database connections in debug mode."""
    if settings.log_level == "DEBUG":
        print(f"Database connection established: {id(dbapi_conn)}")


@event.listens_for(engine, "close")
def receive_close(dbapi_conn, connection_record):
    """Log database disconnections in debug mode."""
    if settings.log_level == "DEBUG":
        print(f"Database connection closed: {id(dbapi_conn)}")
