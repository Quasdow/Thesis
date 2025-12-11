"""
SQLite Connector
================
Database connector for SQLite.

Uses: Built-in sqlite3 module (no external dependencies!)
"""

import sqlite3
import logging
from typing import Dict, Any, Optional, List
from pathlib import Path
import time

from .base import (
    BaseDatabaseConnector,
    ConnectionConfig,
    DatabaseType,
    QueryMode,
    QueryResult,
    TableInfo,
    DatabaseInfo
)

logger = logging.getLogger(__name__)


class SQLiteConnector(BaseDatabaseConnector):
    """
    SQLite database connector.
    
    Features:
    - Zero dependencies (built-in sqlite3)
    - File-based and in-memory databases
    - Full SQL support
    - Schema exploration
    """
    
    DB_TYPE = DatabaseType.SQLITE
    DEFAULT_PORT = 0  # No port for SQLite
    DSN_SCHEMES = ["sqlite", "sqlite3"]
    
    def __init__(
        self,
        config: ConnectionConfig,
        mode: QueryMode = QueryMode.READ_ONLY
    ):
        """Initialize SQLite connector."""
        super().__init__(config, mode)
        self._cursor = None
    
    def connect(self) -> bool:
        """Establish SQLite connection."""
        try:
            # Determine database path
            db_path = self.config.file_path or self.config.database
            
            if db_path == ":memory:":
                logger.info("Connecting to SQLite in-memory database")
            else:
                path = Path(db_path)
                if not path.exists() and self.mode == QueryMode.READ_ONLY:
                    raise FileNotFoundError(f"SQLite database not found: {db_path}")
                logger.info(f"Connecting to SQLite: {db_path}")
            
            # Connect with row factory for dict-like access
            self._connection = sqlite3.connect(
                db_path,
                timeout=self.config.timeout,
                check_same_thread=False
            )
            
            # Enable row factory for dict-like results
            self._connection.row_factory = sqlite3.Row
            
            # Set isolation level
            if self.mode == QueryMode.READ_ONLY:
                self._connection.isolation_level = None  # Autocommit
            
            self._cursor = self._connection.cursor()
            self._connected = True
            
            # Enable foreign keys
            self._cursor.execute("PRAGMA foreign_keys = ON")
            
            logger.info(f"  [OK] SQLite connected")
            return True
            
        except Exception as e:
            logger.error(f"  [X] SQLite connection failed: {e}")
            self._connected = False
            raise
    
    def disconnect(self) -> None:
        """Close SQLite connection."""
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        
        if self._connection:
            self._connection.close()
            self._connection = None
        
        self._connected = False
        logger.info("SQLite disconnected")
    
    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute SQL query on SQLite.
        
        Args:
            query: SQL query string
            params: Query parameters (use ? placeholders or :named)
            limit: Maximum rows to return
            
        Returns:
            QueryResult with data
        """
        start_time = time.time()
        
        # Validate query
        is_valid, error_msg = self.validate_query(query)
        if not is_valid:
            return QueryResult(
                success=False,
                error=error_msg,
                query=query,
                execution_time_seconds=time.time() - start_time
            )
        
        try:
            if not self._connected:
                self.connect()
            
            # Add LIMIT if not present for SELECT queries (but not PRAGMA)
            query_upper = query.strip().upper()
            if query_upper.startswith("SELECT") and "LIMIT" not in query_upper:
                query = f"{query.rstrip(';')} LIMIT {limit}"
            
            logger.debug(f"Executing: {query[:100]}...")
            
            # Execute with or without params
            if params:
                # SQLite supports :named or ? placeholders
                if isinstance(params, dict):
                    self._cursor.execute(query, params)
                else:
                    self._cursor.execute(query, params)
            else:
                self._cursor.execute(query)
            
            # Get results for SELECT queries
            if self.is_read_only_query(query):
                rows = self._cursor.fetchall()
                columns = [desc[0] for desc in self._cursor.description] if self._cursor.description else []
                data = [dict(row) for row in rows]
                
                return QueryResult(
                    success=True,
                    data=data,
                    columns=columns,
                    row_count=len(data),
                    execution_time_seconds=time.time() - start_time,
                    query=query
                )
            else:
                # For write queries
                affected = self._cursor.rowcount
                if self.mode == QueryMode.READ_WRITE:
                    self._connection.commit()
                
                return QueryResult(
                    success=True,
                    affected_rows=affected,
                    execution_time_seconds=time.time() - start_time,
                    query=query
                )
                
        except Exception as e:
            logger.error(f"Query failed: {e}")
            if self._connection and self.mode == QueryMode.READ_WRITE:
                self._connection.rollback()
            
            return QueryResult(
                success=False,
                error=str(e),
                query=query,
                execution_time_seconds=time.time() - start_time
            )
    
    def get_tables(self, schema: Optional[str] = None) -> List[TableInfo]:
        """Get list of tables in SQLite database."""
        query = """
            SELECT 
                name as table_name,
                type as table_type
            FROM sqlite_master
            WHERE type IN ('table', 'view')
                AND name NOT LIKE 'sqlite_%'
            ORDER BY name
        """
        
        result = self.execute_query(query)
        
        if not result.success:
            logger.error(f"Failed to get tables: {result.error}")
            return []
        
        tables = []
        for row in result.data or []:
            # Get row count
            count_result = self.execute_query(f"SELECT COUNT(*) as cnt FROM [{row['table_name']}]")
            row_count = count_result.data[0]["cnt"] if count_result.success and count_result.data else None
            
            tables.append(TableInfo(
                name=row["table_name"],
                table_type=row["table_type"].upper(),
                row_count=row_count
            ))
        
        return tables
    
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableInfo:
        """Get detailed schema for a SQLite table."""
        # Get columns using PRAGMA - note: PRAGMA returns lowercase column names
        # but also supports accessing by index: cid, name, type, notnull, dflt_value, pk
        pragma_result = self.execute_query(f"PRAGMA table_info({table_name})")
        
        columns = []
        primary_key = []
        
        if pragma_result.success and pragma_result.data:
            for row in pragma_result.data:
                # PRAGMA table_info returns: cid, name, type, notnull, dflt_value, pk
                # Handle both dict-style and case variations
                col_name = row.get("name") or row.get("NAME") or row.get(1)
                col_type = row.get("type") or row.get("TYPE") or row.get(2)
                col_notnull = row.get("notnull") or row.get("NOTNULL") or row.get(3) or 0
                col_default = row.get("dflt_value") or row.get("DFLT_VALUE") or row.get(4)
                col_pk = row.get("pk") or row.get("PK") or row.get(5) or 0
                
                col_info = {
                    "name": col_name,
                    "type": col_type,
                    "nullable": col_notnull == 0,
                    "default": col_default,
                    "primary_key": col_pk > 0
                }
                columns.append(col_info)
                
                if col_pk > 0:
                    primary_key.append(col_name)
        
        # Get foreign keys - PRAGMA foreign_key_list returns: id, seq, table, from, to, on_update, on_delete, match
        fk_result = self.execute_query(f"PRAGMA foreign_key_list({table_name})")
        foreign_keys = []
        if fk_result.success and fk_result.data:
            for row in fk_result.data:
                fk_from = row.get("from") or row.get("FROM") or row.get(3)
                fk_table = row.get("table") or row.get("TABLE") or row.get(2)
                fk_to = row.get("to") or row.get("TO") or row.get(4)
                if fk_from and fk_table:
                    foreign_keys.append({
                        "column": fk_from,
                        "references_table": fk_table,
                        "references_column": fk_to
                    })
        
        # Get indexes - PRAGMA index_list returns: seq, name, unique, origin, partial
        idx_list_result = self.execute_query(f"PRAGMA index_list({table_name})")
        indexes = []
        if idx_list_result.success and idx_list_result.data:
            for idx in idx_list_result.data:
                idx_name = idx.get("name") or idx.get("NAME") or idx.get(1)
                idx_unique = idx.get("unique") or idx.get("UNIQUE") or idx.get(2) or 0
                
                if idx_name:
                    # PRAGMA index_info returns: seqno, cid, name
                    idx_info_result = self.execute_query(f"PRAGMA index_info({idx_name})")
                    if idx_info_result.success and idx_info_result.data:
                        for col in idx_info_result.data:
                            col_name = col.get("name") or col.get("NAME") or col.get(2)
                            if col_name:
                                indexes.append({
                                    "name": idx_name,
                                    "column": col_name,
                                    "unique": idx_unique == 1
                                })
        
        # Get row count
        count_result = self.execute_query(f"SELECT COUNT(*) as cnt FROM [{table_name}]")
        row_count = count_result.data[0]["cnt"] if count_result.success and count_result.data else None
        
        return TableInfo(
            name=table_name,
            columns=columns,
            primary_key=primary_key,
            foreign_keys=foreign_keys,
            indexes=indexes,
            row_count=row_count
        )
    
    def get_database_info(self) -> DatabaseInfo:
        """Get SQLite database metadata."""
        # Get SQLite version
        version_result = self.execute_query("SELECT sqlite_version() as version")
        version = f"SQLite {version_result.data[0]['version']}" if version_result.success and version_result.data else "Unknown"
        
        # Get database path
        db_path = self.config.file_path or self.config.database
        
        # Get file size (if file-based)
        size_bytes = None
        if db_path and db_path != ":memory:":
            path = Path(db_path)
            if path.exists():
                size_bytes = path.stat().st_size
        
        # Get server info
        server_info = {
            "file_path": db_path,
            "journal_mode": None,
            "page_size": None
        }
        
        # Get journal mode
        journal_result = self.execute_query("PRAGMA journal_mode")
        if journal_result.success and journal_result.data:
            server_info["journal_mode"] = list(journal_result.data[0].values())[0]
        
        # Get page size
        page_result = self.execute_query("PRAGMA page_size")
        if page_result.success and page_result.data:
            server_info["page_size"] = list(page_result.data[0].values())[0]
        
        # Get tables
        tables = self.get_tables()
        
        self._db_info = DatabaseInfo(
            db_type=self.DB_TYPE,
            version=version,
            database_name=Path(db_path).stem if db_path != ":memory:" else "memory",
            server_info=server_info,
            tables=tables,
            size_bytes=size_bytes
        )
        
        return self._db_info
    
    def create_in_memory_copy(self, source_path: str) -> 'SQLiteConnector':
        """
        Create an in-memory copy of a file database.
        
        Useful for fast read-only access.
        
        Args:
            source_path: Path to source database file
            
        Returns:
            New SQLiteConnector with in-memory database
        """
        # Create in-memory connection
        memory_config = ConnectionConfig(
            db_type=DatabaseType.SQLITE,
            file_path=":memory:"
        )
        memory_connector = SQLiteConnector(memory_config, QueryMode.READ_WRITE)
        memory_connector.connect()
        
        # Copy from source
        source_conn = sqlite3.connect(source_path)
        source_conn.backup(memory_connector._connection)
        source_conn.close()
        
        # Switch to read-only mode
        memory_connector.mode = QueryMode.READ_ONLY
        
        return memory_connector