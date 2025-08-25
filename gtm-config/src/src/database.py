from sqlalchemy import create_engine, inspect, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
import os
import logging

from dao import models
from utils.secrets_manager import SecretsManager

logger = logging.getLogger(__name__)


def get_database_url() -> str:
    """
    Get database URL from either Secrets Manager or environment variables
    Priority: Secrets Manager > Environment Variables
    """
    secret_name = os.getenv("DB_SECRET_NAME")
    use_secrets_manager = os.getenv("USE_SECRETS_MANAGER", "false").lower() == "true"

    if use_secrets_manager and secret_name:
        logger.info("Using AWS Secrets Manager for database credentials")
        secrets_manager = SecretsManager()
        credentials = secrets_manager.get_database_credentials(secret_name)

        if credentials:
            # Extract credentials from Secrets Manager
            db_host = credentials.get("host")
            db_port = credentials.get("port", 5432)
            db_name = credentials.get("database")
            db_user = credentials.get("username")
            db_password = credentials.get("password")
            db_driver = os.getenv("DB_DRIVER", "postgresql+psycopg2")

            # Ensure port is a valid integer
            try:
                db_port = int(db_port)
            except (ValueError, TypeError):
                logger.error(f"Invalid port value from Secrets Manager: {db_port}")
                db_port = 5432

            database_url = f"{db_driver}://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
            logger.info(f"Successfully retrieved database credentials from Secrets Manager")
            logger.debug(f"Database URL (masked): {db_driver}://{db_user}:***@{db_host}:{db_port}/{db_name}")
            return database_url
        else:
            logger.warning("Failed to retrieve credentials from Secrets Manager, falling back to environment variables")

    # Fallback to environment variables
    logger.info("Using environment variables for database credentials")
    db_host = os.getenv("DB_HOST")
    db_port = os.getenv("DB_PORT", "5432")
    db_name = os.getenv("DB_NAME")
    db_user = os.getenv("DB_USER")
    db_password = os.getenv("DB_PASSWORD")
    db_driver = os.getenv("DB_DRIVER", "postgresql+psycopg2")
    db_url = os.getenv("DATABASE_URL")

    # Ensure port is a valid integer
    try:
        db_port = int(db_port)
    except (ValueError, TypeError):
        logger.error(f"Invalid port value from environment: {db_port}")
        db_port = 5432

    if not all([db_host, db_name, db_user, db_password]) and not db_url:
        raise ValueError(
            "Missing required database configuration. Check environment variables or Secrets Manager configuration.")
    elif all([db_host, db_name, db_user, db_password]):
        database_url = f"{db_driver}://{db_user}:{db_password}@{db_host}:{db_port}/{db_name}"
        logger.debug(f"Database URL from env vars (masked): {db_driver}://{db_user}:***@{db_host}:{db_port}/{db_name}")
        return database_url
    elif db_url:
        return db_url


def create_missing_tables(engine):
    """
    Create only tables that don't exist in the database.
    Safe for production - never drops existing tables or data.
    """
    try:
        # Get list of existing tables
        inspector = inspect(engine)
        existing_tables = set(inspector.get_table_names())

        # Get list of tables defined in models
        model_tables = set(models.Base.metadata.tables.keys())

        # Find missing tables
        missing_tables = model_tables - existing_tables

        if missing_tables:
            logger.info(f"Creating missing tables: {list(missing_tables)}")

            # Create only the missing tables
            for table_name in missing_tables:
                table = models.Base.metadata.tables[table_name]
                table.create(bind=engine)
                logger.info(f"✓ Created table: {table_name}")

            logger.info(f"Successfully created {len(missing_tables)} missing tables")
        else:
            logger.info("✓ All required tables already exist")

    except Exception as e:
        logger.error(f"Failed to create missing tables: {e}")
        raise


def recreate_all_tables(engine):
    """
    Drop and recreate all tables.
    WARNING: This destroys all data! Only use for development/testing.
    """
    logger.warning("🚨 RECREATING ALL TABLES - THIS WILL DESTROY ALL DATA! 🚨")

    try:
        with engine.connect() as conn:
            # Disable foreign key checks temporarily
            conn.execute(text("SET session_replication_role = replica;"))
            conn.commit()
            
            # Get all table names from the public schema
            result = conn.execute(text("""
                SELECT tablename FROM pg_tables 
                WHERE schemaname = 'public' 
                AND tablename NOT LIKE 'pg_%'
                AND tablename NOT LIKE 'sql_%'
            """))
            tables = [row[0] for row in result]
            
            logger.info(f"Found {len(tables)} tables to drop: {tables}")
            
            # Drop all tables with CASCADE
            for table in tables:
                try:
                    conn.execute(text(f'DROP TABLE IF EXISTS "{table}" CASCADE'))
                    logger.info(f"✓ Dropped table: {table}")
                except Exception as e:
                    logger.warning(f"Could not drop table {table}: {e}")
            
            conn.commit()
            
            # Re-enable foreign key checks
            conn.execute(text("SET session_replication_role = DEFAULT;"))
            conn.commit()
            
            # Create all tables
            models.Base.metadata.create_all(bind=engine)
            logger.warning("✓ Created all tables from scratch")
            
        logger.warning("🚨 Database recreated - all previous data lost! 🚨")

    except Exception as e:
        logger.error(f"Failed to recreate tables: {e}")
        # Try to re-enable foreign key checks even if there was an error
        try:
            with engine.connect() as conn:
                conn.execute(text("SET session_replication_role = DEFAULT;"))
                conn.commit()
        except:
            pass
        raise


def force_recreate_tables(engine):
    """
    Force recreate all tables by dropping the entire schema.
    This is the most reliable method for AWS environments.
    WARNING: This destroys all data! Only use for development/testing.
    """
    logger.warning("🚨 FORCE RECREATING ALL TABLES - THIS WILL DESTROY ALL DATA! 🚨")
    
    try:
        with engine.connect() as conn:
            # Drop the entire schema and recreate it
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
            conn.execute(text("GRANT ALL ON SCHEMA public TO postgres"))
            conn.execute(text("GRANT ALL ON SCHEMA public TO crawluser"))
            conn.commit()
            
            logger.info("✓ Dropped and recreated public schema")
            
            # Create all tables
            models.Base.metadata.create_all(bind=engine)
            logger.warning("✓ Created all tables from scratch")
            
        logger.warning("🚨 Database force recreated - all previous data lost! 🚨")
        
    except Exception as e:
        logger.error(f"Failed to force recreate tables: {e}")
        raise


def initialize_database():
    """
    Initialize database based on environment configuration.

    Environment Variables:
    - RECREATE_DATABASE=true: Drop and recreate all tables (DESTROYS DATA!)
    - FORCE_RECREATE_DATABASE=true: Force recreate tables by dropping schema (DESTROYS DATA!)
    - Default behavior: Only create missing tables (safe for production)
    """

    # Check if we should recreate the database (DANGEROUS!)
    recreate_db = os.getenv("RECREATE_DATABASE", "false").lower() == "true"
    force_recreate_db = os.getenv("FORCE_RECREATE_DATABASE", "false").lower() == "true"

    try:
        if force_recreate_db:
            logger.warning("FORCE_RECREATE_DATABASE=true detected")
            force_recreate_tables(engine)
        elif recreate_db:
            logger.warning("RECREATE_DATABASE=true detected")
            recreate_all_tables(engine)
        else:
            logger.info("Running safe database initialization (create missing tables only)")
            create_missing_tables(engine)

        logger.info("✅ Database initialization completed successfully")

    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        raise


def validate_database_connection():
    """Validate that database connection is working"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("✅ Database connection validated")
        return True
    except Exception as e:
        logger.error(f"❌ Database connection failed: {e}")
        return False


# Initialize database configuration
DATABASE_URL = get_database_url()

engine = create_engine(
    DATABASE_URL,
    # Production-ready connection settings
    pool_pre_ping=True,  # Validate connections before use
    pool_recycle=3600,  # Recycle connections every hour
    pool_size=10,  # Connection pool size
    max_overflow=20,  # Max overflow connections
    echo=os.getenv("DB_ECHO", "false").lower() == "true"  # Log SQL queries if needed
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# Validate connection and initialize database
if validate_database_connection():
    initialize_database()
else:
    raise Exception("Failed to connect to database")


def get_db():
    """Database dependency for FastAPI"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db_session():
    """Get database session for non-FastAPI code"""
    return SessionLocal()


def health_check() -> dict:
    """Database health check for monitoring/load balancer"""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {"status": "unhealthy", "database": "disconnected", "error": str(e)}