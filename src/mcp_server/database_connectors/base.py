"""
Base Database Connector
=======================
Abstract base class for all database connectors.

Inspired by: https://github.com/bytebase/dbhub
Provides unified interface for:
- Connection management
- Schema exploration
- Query execution
- Metadata extraction
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Union, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging
import time
import hashlib

logger = logging.getLogger(__name__)


class DatabaseType(Enum):
    """Supported database types."""
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    MARIADB = "mariadb"
    SQLITE = "sqlite"
    SQLSERVER = "sqlserver"
    ORACLE = "oracle"


class QueryMode(Enum):
    """Query execution mode."""
    READ_ONLY = "readonly"
    READ_WRITE = "readwrite"


@dataclass
class ConnectionConfig:
    """Database connection configuration."""
    db_type: DatabaseType
    host: str = "localhost"
    port: int = 5432
    database: str = ""
    username: str = ""
    password: str = ""
    
    # Optional settings
    ssl_mode: Optional[str] = None
    schema: Optional[str] = None
    charset: str = "utf8mb4"
    timeout: int = 30
    pool_size: int = 5
    
    # SQLite specific
    file_path: Optional[str] = None
    
    # Additional options
    options: Dict[str, Any] = field(default_factory=dict)
    
    def to_dsn(self) -> str:
        """Convert to DSN string."""
        if self.db_type == DatabaseType.SQLITE:
            return f"sqlite:///{self.file_path or self.database}"
        
        dsn_map = {
            DatabaseType.POSTGRESQL: "postgresql",
            DatabaseType.MYSQL: "mysql",
            DatabaseType.MARIADB: "mariadb",
            DatabaseType.SQLSERVER: "mssql+pyodbc",
            DatabaseType.ORACLE: "oracle+cx_oracle",
        }
        
        scheme = dsn_map.get(self.db_type, "postgresql")
        auth = f"{self.username}:{self.password}@" if self.username else ""
        host_port = f"{self.host}:{self.port}"
        
        dsn = f"{scheme}://{auth}{host_port}/{self.database}"
        
        # Add SSL mode for PostgreSQL
        if self.ssl_mode and self.db_type == DatabaseType.POSTGRESQL:
            dsn += f"?sslmode={self.ssl_mode}"
        
        return dsn
    
    def get_display_dsn(self) -> str:
        """Get DSN with password masked."""
        dsn = self.to_dsn()
        if self.password:
            dsn = dsn.replace(self.password, "****")
        return dsn


@dataclass
class QueryResult:
    """Result of a database query."""
    success: bool
    data: Optional[List[Dict[str, Any]]] = None
    columns: List[str] = field(default_factory=list)
    row_count: int = 0
    affected_rows: int = 0
    execution_time_seconds: float = 0.0
    error: Optional[str] = None
    query: str = ""
    warnings: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "row_count": self.row_count,
            "affected_rows": self.affected_rows,
            "columns": self.columns,
            "execution_time_seconds": self.execution_time_seconds,
            "error": self.error,
            "warnings": self.warnings,
            "data": self.data[:100] if self.data else None,  # Limit for display
            "data_truncated": len(self.data) > 100 if self.data else False
        }


@dataclass
class TableInfo:
    """Information about a database table."""
    name: str
    schema: Optional[str] = None
    catalog: Optional[str] = None
    table_type: str = "TABLE"  # TABLE, VIEW, etc.
    row_count: Optional[int] = None
    size_bytes: Optional[int] = None
    columns: List[Dict[str, Any]] = field(default_factory=list)
    primary_key: List[str] = field(default_factory=list)
    foreign_keys: List[Dict[str, Any]] = field(default_factory=list)
    indexes: List[Dict[str, Any]] = field(default_factory=list)
    comment: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "name": self.name,
            "schema": self.schema,
            "table_type": self.table_type,
            "row_count": self.row_count,
            "size_bytes": self.size_bytes,
            "column_count": len(self.columns),
            "columns": self.columns,
            "primary_key": self.primary_key,
            "foreign_keys": self.foreign_keys,
            "indexes": self.indexes,
            "comment": self.comment
        }


@dataclass
class DatabaseInfo:
    """Information about a database."""
    db_type: DatabaseType
    version: str
    database_name: str
    schema_name: Optional[str] = None
    server_info: Dict[str, Any] = field(default_factory=dict)
    tables: List[TableInfo] = field(default_factory=list)
    size_bytes: Optional[int] = None
    charset: Optional[str] = None
    collation: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "db_type": self.db_type.value,
            "version": self.version,
            "database_name": self.database_name,
            "schema_name": self.schema_name,
            "table_count": len(self.tables),
            "size_bytes": self.size_bytes,
            "charset": self.charset,
            "collation": self.collation,
            "server_info": self.server_info
        }


class BaseDatabaseConnector(ABC):
    """
    Abstract base class for database connectors.
    
    All database-specific connectors must inherit from this class
    and implement the abstract methods.
    """
    
    # Database type for this connector
    DB_TYPE: DatabaseType = None
    
    # Default port
    DEFAULT_PORT: int = 5432
    
    # Supported DSN schemes
    DSN_SCHEMES: List[str] = []
    
    def __init__(
        self,
        config: ConnectionConfig,
        mode: QueryMode = QueryMode.READ_ONLY
    ):
        """
        Initialize connector.
        
        Args:
            config: Connection configuration
            mode: Query execution mode (readonly/readwrite)
        """
        self.config = config
        self.mode = mode
        self._connection = None
        self._connected = False
        self._db_info: Optional[DatabaseInfo] = None
    
    @abstractmethod
    def connect(self) -> bool:
        """
        Establish database connection.
        
        Returns:
            True if connection successful
        """
        pass
    
    @abstractmethod
    def disconnect(self) -> None:
        """Close database connection."""
        pass
    
    @abstractmethod
    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute SQL query.
        
        Args:
            query: SQL query string
            params: Query parameters (for parameterized queries)
            limit: Maximum rows to return
            
        Returns:
            QueryResult with data and metadata
        """
        pass
    
    @abstractmethod
    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        """
        Get list of tables in database.
        
        Args:
            schema: Filter by schema name
            
        Returns:
            List of TableInfo objects
        """
        pass
    
    @abstractmethod
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableInfo:
        """
        Get detailed schema for a specific table.
        
        Args:
            table_name: Name of the table
            schema: Schema name (optional)
            
        Returns:
            TableInfo with columns, keys, indexes
        """
        pass
    
    @abstractmethod
    def get_database_info(self) -> DatabaseInfo:
        """
        Get database metadata.
        
        Returns:
            DatabaseInfo with version, tables, etc.
        """
        pass
    
    def is_connected(self) -> bool:
        """Check if connected to database."""
        return self._connected
    
    def test_connection(self) -> Tuple[bool, str]:
        """
        Test database connection.
        
        Returns:
            Tuple of (success, message)
        """
        try:
            if not self._connected:
                self.connect()
            
            # Execute simple test query
            result = self.execute_query("SELECT 1")
            
            if result.success:
                return True, f"Connected to {self.config.db_type.value}"
            else:
                return False, result.error or "Connection test failed"
                
        except Exception as e:
            return False, str(e)
    
    def is_read_only_query(self, query: str) -> bool:
        """
        Check if query is read-only.
        
        Args:
            query: SQL query string
            
        Returns:
            True if query is read-only (SELECT, SHOW, DESCRIBE, etc.)
        """
        query_upper = query.strip().upper()
        
        # Read-only statement prefixes
        readonly_prefixes = [
            "SELECT", "SHOW", "DESCRIBE", "DESC", "EXPLAIN",
            "WITH"  # CTEs starting with WITH are typically SELECT
        ]
        
        # Check if query starts with read-only prefix
        for prefix in readonly_prefixes:
            if query_upper.startswith(prefix):
                return True
        
        return False
    
    def validate_query(self, query: str) -> Tuple[bool, str]:
        """
        Validate query based on mode.
        
        Args:
            query: SQL query string
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        if self.mode == QueryMode.READ_ONLY:
            if not self.is_read_only_query(query):
                return False, "Only read-only queries allowed in read-only mode"
        
        # Check for dangerous patterns
        dangerous_patterns = [
            "DROP DATABASE",
            "DROP SCHEMA",
            "TRUNCATE",
            "DELETE FROM",  # Without WHERE
        ]
        
        query_upper = query.strip().upper()
        for pattern in dangerous_patterns:
            if pattern in query_upper:
                # Check if DELETE has WHERE clause
                if pattern == "DELETE FROM":
                    if "WHERE" not in query_upper:
                        return False, f"Dangerous query pattern detected: {pattern} without WHERE"
                else:
                    return False, f"Dangerous query pattern detected: {pattern}"
        
        return True, ""
    
    def get_connection_id(self) -> str:
        """
        Generate unique connection identifier.
        
        Returns:
            MD5 hash of connection config
        """
        config_str = f"{self.config.db_type.value}:{self.config.host}:{self.config.port}:{self.config.database}"
        return hashlib.md5(config_str.encode()).hexdigest()[:12]
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
    
    def __repr__(self) -> str:
        """String representation."""
        return f"{self.__class__.__name__}({self.config.get_display_dsn()})"