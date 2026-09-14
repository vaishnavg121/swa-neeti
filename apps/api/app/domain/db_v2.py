import sqlite3
from pathlib import Path
from app.core.config import get_settings

class StaleCaseRevisionError(Exception):
    """Raised when an optimistic concurrency check fails on case_revision."""
    pass


def get_v2_db_path() -> Path:
    settings = get_settings()
    data_dir = settings.swaneeti_data_dir / "cases"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "cases_v2.sqlite3"


def get_v2_connection(path: Path | None = None) -> sqlite3.Connection:
    if path is None:
        path = get_v2_db_path()
    
    # Enable foreign keys and WAL mode for better concurrency and integrity
    conn = sqlite3.connect(path, isolation_level=None, check_same_thread=False) # We manage transactions explicitly
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def apply_migrations(conn: sqlite3.Connection) -> None:
    # Ensure schema_migrations table exists
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    
    migrations_dir = Path(__file__).parent / "migrations"
    migration_files = sorted(migrations_dir.glob("*.sql"))
    
    with conn: # transaction for migrations
        for migration_file in migration_files:
            try:
                version = int(migration_file.name.split("_")[0])
                description = migration_file.name
            except ValueError:
                continue
                
            cursor = conn.execute("SELECT 1 FROM schema_migrations WHERE version = ?", (version,))
            if cursor.fetchone():
                continue # Already applied
                
            with open(migration_file, "r") as f:
                script = f.read()
                
            conn.executescript(script)
            conn.execute(
                "INSERT INTO schema_migrations (version, description) VALUES (?, ?)",
                (version, description)
            )
