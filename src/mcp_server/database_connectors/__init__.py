"""
Database Connectors Module
==========================
Multi-database connector system for MCP Analytics Server.

Supported Databases:
- PostgreSQL (psycopg2)
- MySQL/MariaDB (pymysql)
- SQLite (built-in sqlite3)
- SQL Server (pyodbc, pymssql)
- Oracle (oracledb, cx_Oracle)

Usage:
    from src.mcp_server.database_connectors import (
        create_connector,
        connect,
        test_connection,
        get_supported_databases
    )
    
    # Create from DSN
    connector = create_connector("postgresql://user:pass@localhost:5432/mydb")
    connector.connect()
    
    # Execute query
    result = connector.execute_query("SELECT * FROM users")
    if result.success:
        print(f"Got {result.row_count} rows")
    
    # Using factory for multiple connections
    from src.mcp_server.database_connectors import ConnectorFactory
    
    factory = ConnectorFactory()
    factory.connect("prod", "postgresql://...")
    factory.connect("dev", "mysql://...")
    
    result = factory.execute_query("prod", "SELECT COUNT(*) FROM orders")

Architecture:
    BaseDatabaseConnector (abstract)
    ├── PostgreSQLConnector
    ├── MySQLConnector
    │   └── MariaDBConnector
    ├── SQLiteConnector
    ├── SQLServerConnector
    └── OracleConnector
    
    ConnectorFactory
    └── Manages multiple connections with auto-detection

Inspired by: https://github.com/bytebase/dbhub
"""

from .base import (
    BaseDatabaseConnector,
    ConnectionConfig,
    DatabaseType,
    QueryMode,
    QueryResult,
    TableInfo,
    DatabaseInfo
)

from .dsn_parser import (
    parse_dsn,
    build_dsn,
    validate_dsn,
    detect_db_type_from_dsn,
    mask_password_in_dsn,
    get_supported_schemes,
    build_connection_string_from_env
)

from .postgresql_connector import PostgreSQLConnector
from .mysql_connector import MySQLConnector, MariaDBConnector
from .sqlite_connector import SQLiteConnector
from .sqlserver_connector import SQLServerConnector
from .oracle_connector import OracleConnector

from .connector_factory import (
    ConnectorFactory,
    create_connector,
    connect,
    test_connection,
    get_supported_databases,
    get_factory,
    CONNECTOR_REGISTRY
)

__all__ = [
    # Base classes
    "BaseDatabaseConnector",
    "ConnectionConfig",
    "DatabaseType",
    "QueryMode",
    "QueryResult",
    "TableInfo",
    "DatabaseInfo",
    
    # DSN utilities
    "parse_dsn",
    "build_dsn",
    "validate_dsn",
    "detect_db_type_from_dsn",
    "mask_password_in_dsn",
    "get_supported_schemes",
    "build_connection_string_from_env",
    
    # Connectors
    "PostgreSQLConnector",
    "MySQLConnector",
    "MariaDBConnector",
    "SQLiteConnector",
    "SQLServerConnector",
    "OracleConnector",
    
    # Factory
    "ConnectorFactory",
    "create_connector",
    "connect",
    "test_connection",
    "get_supported_databases",
    "get_factory",
    "CONNECTOR_REGISTRY",
]

# Version
__version__ = "1.0.0"