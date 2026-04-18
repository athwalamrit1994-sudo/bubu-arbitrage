"""Database connection utilities."""

import os
from pathlib import Path
from typing import Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from src.db.models import Base, init_database

# Default database path
DEFAULT_DB_PATH = Path(__file__).parent.parent.parent / "data" / "arbitrage.db"


def get_database_url() -> str:
    """Get database URL from environment or default."""
    # Check environment variable
    db_url = os.getenv("DATABASE_URL")
    if db_url:
        return db_url
    
    # Default SQLite
    DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{DEFAULT_DB_PATH}"


def get_engine(db_url: Optional[str] = None):
    """Get database engine."""
    if db_url is None:
        db_url = get_database_url()
    
    # For SQLite, use check_same_thread=False
    if db_url.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False})
    
    return create_engine(db_url)


def get_session() -> Session:
    """Get a new database session."""
    engine = get_engine()
    SessionLocal = sessionmaker(bind=engine)
    return SessionLocal()


def init_db():
    """Initialize database (create tables)."""
    engine = get_engine()
    init_database(engine)
    return engine


class DatabaseManager:
    """Context manager for database sessions."""
    
    def __init__(self, db_url: Optional[str] = None):
        self.engine = get_engine(db_url)
        self.SessionLocal = sessionmaker(bind=self.engine)
        self.session: Optional[Session] = None
    
    def __enter__(self) -> Session:
        self.session = self.SessionLocal()
        return self.session
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            if exc_type:
                self.session.rollback()
            else:
                self.session.commit()
            self.session.close()
