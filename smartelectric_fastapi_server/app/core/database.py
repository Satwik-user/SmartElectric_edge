"""
Database Connection Management - SQLite for Jetson Nano

Lightweight SQLite database configuration optimized for edge deployment.
"""

from sqlalchemy import create_engine, event, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool
from typing import Generator
import logging
from pathlib import Path

from app.config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# SQLite Engine Configuration for Jetson Nano
# ============================================================================

# Ensure data directory exists
data_dir = Path(settings.DATABASE_URL.replace("sqlite:///", "").replace("/smartelectric_edge.db", ""))
data_dir = Path(data_dir) if not data_dir.is_absolute() else data_dir
data_dir.mkdir(parents=True, exist_ok=True)

# Create SQLAlchemy engine for SQLite
engine = create_engine(
    settings.DATABASE_URL,
    connect_args={
        "check_same_thread": False,  # Required for FastAPI
        "timeout": 30,  # 30 second timeout
        "isolation_level": None  # Autocommit mode for better concurrency
    },
    poolclass=StaticPool,  # Static pool for SQLite (single file)
    echo=False  # Set to True for SQL query logging
)

# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for ORM models
Base = declarative_base()


# ============================================================================
# SQLite Optimization Events
# ============================================================================

@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_conn, connection_record):
    """
    Set SQLite pragmas for optimal performance on Jetson Nano.
    
    Optimizations:
    - WAL mode for better concurrency
    - Increased cache size
    - Foreign key enforcement
    - Synchronous mode for durability
    """
    cursor = dbapi_conn.cursor()
    
    try:
        # Enable Write-Ahead Logging (WAL) for better concurrency
        cursor.execute("PRAGMA journal_mode=WAL")
        
        # Set cache size to 10MB (10000 pages * 1KB)
        cursor.execute("PRAGMA cache_size=-10000")
        
        # Enable foreign keys
        cursor.execute("PRAGMA foreign_keys=ON")
        
        # Set synchronous to NORMAL (good balance for Jetson)
        cursor.execute("PRAGMA synchronous=NORMAL")
        
        # Set temp store to memory
        cursor.execute("PRAGMA temp_store=MEMORY")
        
        # Set mmap size (memory-mapped I/O) for better performance
        cursor.execute("PRAGMA mmap_size=268435456")  # 256MB
        
        logger.debug("SQLite pragmas configured")
        
    except Exception as e:
        logger.warning(f"Failed to set SQLite pragmas: {e}")
    finally:
        cursor.close()


@event.listens_for(engine, "connect")
def receive_connect(dbapi_conn, connection_record):
    """Log database connection"""
    logger.debug("SQLite database connection established")


# ============================================================================
# Dependency Injection
# ============================================================================

def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency for database sessions.
    
    Usage:
        @app.get("/items")
        def get_items(db: Session = Depends(get_db)):
            return db.query(Item).all()
    
    Yields:
        Session: SQLAlchemy database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============================================================================
# Database Initialization
# ============================================================================

def init_db():
    """
    Initialize SQLite database.
    
    - Create all tables
    - Create indexes
    - Set up triggers (if needed)
    - Optimize database
    """
    try:
        logger.info("Initializing SQLite database...")
        
        # Import all models to ensure they're registered
        from app.models.database import (
            SensorReadingDB,
            ApplianceReadingDB,
            PredictionDB,
            AnalysisDB,
            ApplianceControlLogDB,
            EdgeDeviceDB,
            AlertDB,
            AuditLogDB
        )
        
        # Create all tables
        Base.metadata.create_all(bind=engine)
        logger.info("✅ Database tables created")
        
        # Create additional indexes
        create_indexes()
        
        # Optimize database
        optimize_database()
        
        logger.info("✅ Database initialization complete")
        
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        raise


def create_tables():
    """Create all database tables"""
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("✅ All tables created")
    except Exception as e:
        logger.error(f"Failed to create tables: {e}")
        raise


def create_indexes():
    """
    Create additional indexes for optimal query performance.
    
    SQLite indexes for common queries on Jetson Nano.
    """
    try:
        with engine.connect() as conn:
            # Composite indexes for common queries
            indexes = [
                # Sensor readings
                "CREATE INDEX IF NOT EXISTS idx_sensor_device_time ON sensor_readings(device_id, timestamp DESC)",
                "CREATE INDEX IF NOT EXISTS idx_sensor_time ON sensor_readings(timestamp DESC)",
                
                # Predictions
                "CREATE INDEX IF NOT EXISTS idx_prediction_device_time ON predictions(device_id, timestamp_predicted_for DESC)",
                
                # Analysis
                "CREATE INDEX IF NOT EXISTS idx_analysis_device_time ON consumption_analysis(device_id, timestamp DESC)",
                
                # Alerts
                "CREATE INDEX IF NOT EXISTS idx_alert_severity_time ON alerts(severity, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_alert_acknowledged ON alerts(acknowledged, created_at DESC)",
                
                # Control logs
                "CREATE INDEX IF NOT EXISTS idx_control_appliance_time ON appliance_control_logs(appliance_id, requested_at DESC)",
            ]
            
            for idx_sql in indexes:
                try:
                    conn.execute(text(idx_sql))
                    logger.debug(f"Index created: {idx_sql.split('idx_')[1].split(' ')[0]}")
                except Exception as e:
                    logger.debug(f"Index may already exist: {e}")
            
            conn.commit()
            logger.info("✅ Database indexes created")
            
    except Exception as e:
        logger.warning(f"Index creation failed: {e}")


# ============================================================================
# Database Health & Maintenance
# ============================================================================

def check_db_connection() -> bool:
    """
    Check if database connection is healthy.
    
    Returns:
        bool: True if connection is healthy
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Database connection check failed: {e}")
        return False


def get_db_stats() -> dict:
    """
    Get database statistics.
    
    Returns:
        dict: Database statistics including size, table counts, etc.
    """
    try:
        with engine.connect() as conn:
            # Get database file size
            db_path = settings.DATABASE_URL.replace("sqlite:///", "")
            import os
            if os.path.exists(db_path):
                size_bytes = os.path.getsize(db_path)
                size_mb = size_bytes / 1024 / 1024
            else:
                size_bytes = 0
                size_mb = 0
            
            # Get table counts
            from app.models.database import (
                SensorReadingDB,
                ApplianceControlLogDB,
                PredictionDB,
                AlertDB
            )
            
            db_session = SessionLocal()
            try:
                sensor_count = db_session.query(SensorReadingDB).count()
                control_count = db_session.query(ApplianceControlLogDB).count()
                prediction_count = db_session.query(PredictionDB).count()
                alert_count = db_session.query(AlertDB).count()
            finally:
                db_session.close()
            
            return {
                "connected": True,
                "type": "sqlite",
                "path": db_path,
                "size_bytes": size_bytes,
                "size_mb": round(size_mb, 2),
                "tables": {
                    "sensor_readings": sensor_count,
                    "control_logs": control_count,
                    "predictions": prediction_count,
                    "alerts": alert_count
                },
                "max_buffer": settings.BUFFER_MAX_RECORDS,
                "buffer_usage_percent": round((sensor_count / settings.BUFFER_MAX_RECORDS) * 100, 1) if settings.BUFFER_MAX_RECORDS > 0 else 0
            }
            
    except Exception as e:
        logger.error(f"Failed to get database stats: {e}")
        return {"connected": False, "error": str(e)}


def optimize_database():
    """
    Optimize SQLite database.
    
    Runs VACUUM and ANALYZE to:
    - Reclaim unused space
    - Update query optimizer statistics
    - Defragment database file
    
    Should be run periodically (e.g., daily) on Jetson.
    """
    try:
        with engine.connect() as conn:
            # VACUUM reclaims space and defragments
            conn.execute(text("VACUUM"))
            logger.info("✅ Database VACUUM completed")
            
            # ANALYZE updates query optimizer statistics
            conn.execute(text("ANALYZE"))
            logger.info("✅ Database ANALYZE completed")
            
    except Exception as e:
        logger.error(f"Database optimization failed: {e}")


def cleanup_old_data(days: int = 30):
    """
    Delete data older than specified days.
    
    Important for Jetson to prevent database bloat.
    
    Args:
        days: Number of days to keep
    
    Returns:
        dict: Cleanup statistics
    """
    try:
        from datetime import datetime, timedelta
        from app.models.database import SensorReadingDB, PredictionDB, AuditLogDB
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        db = SessionLocal()
        try:
            # Delete old sensor readings
            sensor_deleted = db.query(SensorReadingDB).filter(
                SensorReadingDB.timestamp < cutoff_date
            ).delete()
            
            # Delete old predictions
            prediction_deleted = db.query(PredictionDB).filter(
                PredictionDB.created_at < cutoff_date
            ).delete()
            
            # Delete old audit logs
            audit_deleted = db.query(AuditLogDB).filter(
                AuditLogDB.timestamp < cutoff_date
            ).delete()
            
            db.commit()
            
            # Optimize after deletion
            optimize_database()
            
            logger.info(
                f"✅ Cleanup completed: "
                f"{sensor_deleted} sensors, "
                f"{prediction_deleted} predictions, "
                f"{audit_deleted} audit logs deleted"
            )
            
            return {
                "status": "success",
                "sensor_readings": sensor_deleted,
                "predictions": prediction_deleted,
                "audit_logs": audit_deleted,
                "cutoff_date": cutoff_date.isoformat()
            }
            
        finally:
            db.close()
        
    except Exception as e:
        logger.error(f"Cleanup failed: {e}")
        raise


def backup_database(backup_path: str = None):
    """
    Backup SQLite database.
    
    Args:
        backup_path: Path for backup file (optional)
    
    Returns:
        str: Backup file path
    """
    import shutil
    from datetime import datetime
    
    try:
        db_path = settings.DATABASE_URL.replace("sqlite:///", "")
        
        if backup_path is None:
            backup_dir = Path("data/backups")
            backup_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = f"data/backups/smartelectric_edge_{timestamp}.db"
        
        # Copy database file
        shutil.copy2(db_path, backup_path)
        
        logger.info(f"✅ Database backed up to: {backup_path}")
        return backup_path
        
    except Exception as e:
        logger.error(f"Backup failed: {e}")
        raise


# ============================================================================
# Context Managers
# ============================================================================

class DatabaseSession:
    """
    Context manager for database sessions.
    
    Usage:
        with DatabaseSession() as db:
            readings = db.query(SensorReadingDB).all()
    """
    
    def __enter__(self) -> Session:
        self.db = SessionLocal()
        return self.db
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            self.db.rollback()
        self.db.close()


# ============================================================================
# Logging
# ============================================================================

db_path = settings.DATABASE_URL.replace("sqlite:///", "")
logger.info(f"SQLite database configured: {db_path}")
logger.info("Database optimizations: WAL mode, 10MB cache, memory temp store")