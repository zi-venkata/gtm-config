"""
Database session management utilities for background tasks
"""
from contextlib import asynccontextmanager
from sqlalchemy.orm import Session
from database import SessionLocal


@asynccontextmanager
async def get_db_session():
    """Async context manager for database sessions"""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def get_db_session_sync():
    """Synchronous database session manager for background tasks"""
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.rollback()
        raise


def close_db_session(db: Session):
    """Close database session safely"""
    if db:
        try:
            db.close()
        except Exception:
            pass
