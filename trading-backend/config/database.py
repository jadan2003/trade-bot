"""
Database Connection and Session Management
PostgreSQL connection pool, session factories, and utilities
"""
import os
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
import logging

logger = logging.getLogger(__name__)

# Database URL from environment
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://jibu_user:jibu_password@localhost:5432/jibu_trading"
)

# Enable SSL mode for production
if os.getenv("ENV") == "production":
    DATABASE_URL += "?sslmode=require"

# Create engine with connection pooling
engine = create_engine(
    DATABASE_URL,
    poolclass=QueuePool,
    pool_size=10,  # Number of connections to keep in pool
    max_overflow=20,  # Max overflow connections
    pool_recycle=3600,  # Recycle connections every hour
    pool_pre_ping=True,  # Test connections before using
    echo=os.getenv("SQL_ECHO", "false").lower() == "true",  # SQL logging
)

# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    expire_on_commit=False
)


def get_db() -> Session:
    """Dependency for FastAPI to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables"""
    from models.db_models import Base
    
    try:
        logger.info("Creating database tables...")
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Database tables created successfully")
    except Exception as e:
        logger.error(f"❌ Error creating database tables: {e}")
        raise


def health_check():
    """Check database connection health"""
    try:
        with engine.connect() as conn:
            result = conn.execute("SELECT 1")
            logger.info("✅ Database connection healthy")
            return True
    except Exception as e:
        logger.error(f"❌ Database connection failed: {e}")
        return False


@event.listens_for(engine, "connect")
def receive_connect(dbapi_conn, connection_record):
    """Enable foreign key constraints for SQLite (if used)"""
    if "sqlite" in DATABASE_URL:
        dbapi_conn.execute("PRAGMA foreign_keys=ON")


@event.listens_for(engine, "pool_connect")
def receive_pool_connect(dbapi_conn, connection_record):
    """Set connection timeout for PostgreSQL"""
    if "postgresql" in DATABASE_URL:
        try:
            dbapi_conn.set_isolation_level(0)  # Autocommit mode
        except Exception:
            pass
