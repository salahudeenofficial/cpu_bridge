"""Database connection and session management"""
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session, scoped_session
from sqlalchemy.pool import QueuePool
from contextlib import contextmanager
from typing import Generator
import logging

from app.service.config import get_config

logger = logging.getLogger(__name__)


class Database:
    """Database connection manager"""
    
    def __init__(self):
        self.config = get_config()
        self.engine = None
        self.SessionLocal = None
        self._initialize()
    
    def _initialize(self):
        """Initialize database connection"""
        pg_config = self.config.get("postgresql", {})
        
        # Get connection string or build from components
        connection_string = pg_config.get("connection_string")
        
        # Handle postgresql+asyncpg:// format - convert to postgresql:// for SQLAlchemy
        if connection_string and isinstance(connection_string, str) and connection_string.startswith("postgresql+asyncpg://"):
            connection_string = connection_string.replace("postgresql+asyncpg://", "postgresql://")
            logger.info("Converted postgresql+asyncpg:// to postgresql:// for SQLAlchemy compatibility")
        
        # Always build from components if connection_string is empty/None/just whitespace
        # This handles the case where YAML has "${VAR:-}" which resolves to empty string
        # Also handle the case where it's the literal string "${POSTGRES_CONNECTION_STRING:-}"
        if (not connection_string or 
            (isinstance(connection_string, str) and 
             (not connection_string.strip() or connection_string.startswith("${")))):
            host = pg_config.get("host", "localhost")
            port = pg_config.get("port", 5432)
            database = pg_config.get("database", "vton_bridge")
            user = pg_config.get("user", "postgres")
            password = pg_config.get("password", "postgres")
            
            connection_string = f"postgresql://{user}:{password}@{host}:{port}/{database}"
            logger.info(f"Database connection string built: postgresql://{user}:***@{host}:{port}/{database}")
        else:
            logger.info(f"Using provided connection string (length: {len(connection_string)})")
        
        if not connection_string or (isinstance(connection_string, str) and not connection_string.strip()):
            raise ValueError(f"Database connection string cannot be empty. Got: {repr(connection_string)}")
        
        # SSL configuration - always explicitly set sslmode to disable unless enabled
        connect_args = {}
        ssl_config = pg_config.get("ssl", {})
        
        # Check if connection string already has sslmode parameter
        has_sslmode_in_url = "?sslmode=" in connection_string or "&sslmode=" in connection_string
        
        if ssl_config.get("enabled", False):
            connect_args["sslmode"] = ssl_config.get("sslmode", "require")
            if ssl_config.get("sslrootcert"):
                connect_args["sslrootcert"] = ssl_config["sslrootcert"]
            if ssl_config.get("sslcert"):
                connect_args["sslcert"] = ssl_config["sslcert"]
            if ssl_config.get("sslkey"):
                connect_args["sslkey"] = ssl_config["sslkey"]
        else:
            # Explicitly disable SSL when not enabled - this prevents psycopg2 from trying to use SSL
            connect_args["sslmode"] = "disable"
            
            # Also add to connection string if not already present
            if not has_sslmode_in_url:
                separator = "?" if "?" not in connection_string else "&"
                connection_string = f"{connection_string}{separator}sslmode=disable"
                logger.info("Added sslmode=disable to connection string")
        
        # Pool configuration
        pool_config = pg_config.get("pool", {})
        pool_size = pool_config.get("max_size", 20)
        max_overflow = pool_config.get("max_overflow", 10)
        pool_timeout = pool_config.get("pool_timeout_seconds", 30)
        pool_recycle = pool_config.get("pool_recycle_seconds", 3600)
        
        self.engine = create_engine(
            connection_string,
            poolclass=QueuePool,
            pool_size=pool_size,
            max_overflow=max_overflow,
            pool_timeout=pool_timeout,
            pool_recycle=pool_recycle,
            connect_args=connect_args,
            echo=False  # Set to True for SQL logging
        )
        
        # Create session factory
        self.SessionLocal = scoped_session(
            sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        )
        
        logger.info("Database connection initialized")
    
    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """Get database session context manager"""
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    
    def get_session_direct(self) -> Session:
        """Get database session directly (caller must manage lifecycle)"""
        return self.SessionLocal()
    
    def health_check(self) -> bool:
        """Check database connectivity"""
        try:
            from sqlalchemy import text
            with self.get_session() as session:
                session.execute(text("SELECT 1"))
            return True
        except Exception as e:
            logger.error(f"Database health check failed: {e}")
            return False


# Global database instance
_db: Database = None


def get_db() -> Database:
    """Get global database instance"""
    global _db
    if _db is None:
        _db = Database()
    return _db

