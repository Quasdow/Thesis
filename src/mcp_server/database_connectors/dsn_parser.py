"""
DSN Parser
==========
Parse Database Source Name (DSN) strings into ConnectionConfig.

Supports various DSN formats:
- Standard: postgresql://user:pass@host:port/database
- SQLite: sqlite:///path/to/file.db
- With options: mysql://user:pass@host:port/database?charset=utf8mb4
"""

import re
from urllib.parse import urlparse, parse_qs, unquote
from typing import Optional, Dict, Any, Tuple
from pathlib import Path
import logging

from .base import ConnectionConfig, DatabaseType

logger = logging.getLogger(__name__)


# DSN scheme to database type mapping
SCHEME_TO_DB_TYPE: Dict[str, DatabaseType] = {
    # PostgreSQL
    "postgresql": DatabaseType.POSTGRESQL,
    "postgres": DatabaseType.POSTGRESQL,
    "psycopg2": DatabaseType.POSTGRESQL,
    "pg": DatabaseType.POSTGRESQL,
    
    # MySQL
    "mysql": DatabaseType.MYSQL,
    "mysql+pymysql": DatabaseType.MYSQL,
    "mysql+mysqldb": DatabaseType.MYSQL,
    "mysql+mysqlconnector": DatabaseType.MYSQL,
    
    # MariaDB
    "mariadb": DatabaseType.MARIADB,
    "mariadb+pymysql": DatabaseType.MARIADB,
    
    # SQLite
    "sqlite": DatabaseType.SQLITE,
    "sqlite3": DatabaseType.SQLITE,
    
    # SQL Server
    "mssql": DatabaseType.SQLSERVER,
    "mssql+pyodbc": DatabaseType.SQLSERVER,
    "mssql+pymssql": DatabaseType.SQLSERVER,
    "sqlserver": DatabaseType.SQLSERVER,
    
    # Oracle
    "oracle": DatabaseType.ORACLE,
    "oracle+cx_oracle": DatabaseType.ORACLE,
    "oracle+oracledb": DatabaseType.ORACLE,
}

# Default ports per database type
DEFAULT_PORTS: Dict[DatabaseType, int] = {
    DatabaseType.POSTGRESQL: 5432,
    DatabaseType.MYSQL: 3306,
    DatabaseType.MARIADB: 3306,
    DatabaseType.SQLITE: 0,  # No port
    DatabaseType.SQLSERVER: 1433,
    DatabaseType.ORACLE: 1521,
}


def parse_dsn(dsn: str) -> ConnectionConfig:
    """
    Parse DSN string into ConnectionConfig.
    
    Args:
        dsn: Database Source Name string
        
    Returns:
        ConnectionConfig object
        
    Raises:
        ValueError: If DSN format is invalid
        
    Examples:
        >>> parse_dsn("postgresql://user:pass@localhost:5432/mydb")
        >>> parse_dsn("mysql://root:secret@127.0.0.1/test?charset=utf8mb4")
        >>> parse_dsn("sqlite:///path/to/database.db")
        >>> parse_dsn("mssql+pyodbc://sa:pass@server/db?driver=ODBC+Driver+17")
    """
    if not dsn:
        raise ValueError("DSN string is empty")
    
    # Handle SQLite special case
    if dsn.startswith("sqlite"):
        return _parse_sqlite_dsn(dsn)
    
    try:
        parsed = urlparse(dsn)
    except Exception as e:
        raise ValueError(f"Invalid DSN format: {e}")
    
    # Get database type from scheme
    scheme = parsed.scheme.lower()
    if scheme not in SCHEME_TO_DB_TYPE:
        raise ValueError(f"Unsupported database scheme: {scheme}")
    
    db_type = SCHEME_TO_DB_TYPE[scheme]
    
    # Parse components
    host = parsed.hostname or "localhost"
    port = parsed.port or DEFAULT_PORTS.get(db_type, 5432)
    database = parsed.path.lstrip("/") if parsed.path else ""
    username = unquote(parsed.username) if parsed.username else ""
    password = unquote(parsed.password) if parsed.password else ""
    
    # Parse query parameters
    options = {}
    if parsed.query:
        query_params = parse_qs(parsed.query)
        for key, values in query_params.items():
            options[key] = values[0] if len(values) == 1 else values
    
    # Extract specific options
    ssl_mode = options.pop("sslmode", None)
    schema = options.pop("schema", None) or options.pop("search_path", None)
    charset = options.pop("charset", "utf8mb4")
    timeout = int(options.pop("timeout", options.pop("connect_timeout", 30)))
    
    return ConnectionConfig(
        db_type=db_type,
        host=host,
        port=port,
        database=database,
        username=username,
        password=password,
        ssl_mode=ssl_mode,
        schema=schema,
        charset=charset,
        timeout=timeout,
        options=options
    )


def _parse_sqlite_dsn(dsn: str) -> ConnectionConfig:
    """
    Parse SQLite DSN.
    
    Formats:
        sqlite:///path/to/file.db
        sqlite:///./relative/path.db
        sqlite:///:memory:
    """
    # Remove scheme
    path = dsn.replace("sqlite:///", "").replace("sqlite://", "")
    
    # Handle in-memory database
    if path == ":memory:" or path == "":
        file_path = ":memory:"
    else:
        file_path = path
    
    return ConnectionConfig(
        db_type=DatabaseType.SQLITE,
        host="",
        port=0,
        database=Path(file_path).stem if file_path != ":memory:" else "memory",
        file_path=file_path
    )


def build_dsn(config: ConnectionConfig) -> str:
    """
    Build DSN string from ConnectionConfig.
    
    Args:
        config: Connection configuration
        
    Returns:
        DSN string
    """
    return config.to_dsn()


def validate_dsn(dsn: str) -> Tuple[bool, str, Optional[ConnectionConfig]]:
    """
    Validate DSN string.
    
    Args:
        dsn: DSN string to validate
        
    Returns:
        Tuple of (is_valid, error_message, parsed_config)
    """
    try:
        config = parse_dsn(dsn)
        return True, "", config
    except ValueError as e:
        return False, str(e), None
    except Exception as e:
        return False, f"Unexpected error: {e}", None


def detect_db_type_from_dsn(dsn: str) -> Optional[DatabaseType]:
    """
    Detect database type from DSN string.
    
    Args:
        dsn: DSN string
        
    Returns:
        DatabaseType or None if unknown
    """
    try:
        if dsn.startswith("sqlite"):
            return DatabaseType.SQLITE
        
        parsed = urlparse(dsn)
        scheme = parsed.scheme.lower()
        return SCHEME_TO_DB_TYPE.get(scheme)
    except Exception:
        return None


def get_supported_schemes() -> Dict[str, DatabaseType]:
    """
    Get all supported DSN schemes.
    
    Returns:
        Dict mapping schemes to database types
    """
    return SCHEME_TO_DB_TYPE.copy()


def mask_password_in_dsn(dsn: str) -> str:
    """
    Mask password in DSN string for logging.
    
    Args:
        dsn: DSN string
        
    Returns:
        DSN with password replaced by ****
    """
    try:
        parsed = urlparse(dsn)
        if parsed.password:
            masked = dsn.replace(f":{parsed.password}@", ":****@")
            return masked
        return dsn
    except Exception:
        return dsn


def build_connection_string_from_env(
    db_type: str,
    host: Optional[str] = None,
    port: Optional[int] = None,
    database: Optional[str] = None,
    username: Optional[str] = None,
    password: Optional[str] = None,
    **kwargs
) -> str:
    """
    Build connection string from individual parameters.
    
    Useful for building DSN from environment variables.
    
    Args:
        db_type: Database type (postgresql, mysql, etc.)
        host: Host address
        port: Port number
        database: Database name
        username: Username
        password: Password
        **kwargs: Additional options (ssl_mode, charset, etc.)
        
    Returns:
        DSN string
    """
    db_type_lower = db_type.lower()
    
    # Map to scheme
    scheme_map = {
        "postgresql": "postgresql",
        "postgres": "postgresql",
        "mysql": "mysql",
        "mariadb": "mariadb",
        "sqlite": "sqlite",
        "sqlserver": "mssql+pyodbc",
        "mssql": "mssql+pyodbc",
        "oracle": "oracle",
    }
    
    scheme = scheme_map.get(db_type_lower, db_type_lower)
    
    # Handle SQLite
    if scheme == "sqlite":
        file_path = database or kwargs.get("file_path", ":memory:")
        return f"sqlite:///{file_path}"
    
    # Build standard DSN
    host = host or "localhost"
    port = port or DEFAULT_PORTS.get(SCHEME_TO_DB_TYPE.get(scheme), 5432)
    
    dsn = f"{scheme}://"
    
    if username:
        dsn += username
        if password:
            dsn += f":{password}"
        dsn += "@"
    
    dsn += f"{host}:{port}"
    
    if database:
        dsn += f"/{database}"
    
    # Add options as query params
    if kwargs:
        params = "&".join(f"{k}={v}" for k, v in kwargs.items() if v is not None)
        if params:
            dsn += f"?{params}"
    
    return dsn