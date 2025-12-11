"""
SQL Server Connector
====================
Database connector for Microsoft SQL Server.

Uses: pyodbc or pymssql
"""

import logging
from typing import Dict, Any, Optional, List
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


class SQLServerConnector(BaseDatabaseConnector):
    """
    Microsoft SQL Server database connector.
    
    Features:
    - Full T-SQL support
    - Schema exploration
    - Windows and SQL authentication
    - Multiple driver support (ODBC, pymssql)
    """
    
    DB_TYPE = DatabaseType.SQLSERVER
    DEFAULT_PORT = 1433
    DSN_SCHEMES = ["mssql", "mssql+pyodbc", "mssql+pymssql", "sqlserver"]
    
    def __init__(
        self,
        config: ConnectionConfig,
        mode: QueryMode = QueryMode.READ_ONLY
    ):
        """Initialize SQL Server connector."""
        super().__init__(config, mode)
        self._cursor = None
        self._driver = None
    
    def connect(self) -> bool:
        """Establish SQL Server connection."""
        # Try pyodbc first, then pymssql
        if self._try_pyodbc():
            return True
        
        if self._try_pymssql():
            return True
        
        raise ImportError(
            "No SQL Server driver available. Install one of:\n"
            "  pip install pyodbc (requires ODBC driver)\n"
            "  pip install pymssql"
        )
    
    def _try_pyodbc(self) -> bool:
        """Try connecting with pyodbc."""
        try:
            import pyodbc
            
            # Build connection string
            driver = self.config.options.get("driver", "ODBC Driver 17 for SQL Server")
            
            conn_str = (
                f"DRIVER={{{driver}}};"
                f"SERVER={self.config.host},{self.config.port};"
                f"DATABASE={self.config.database};"
            )
            
            # Add authentication
            if self.config.username:
                conn_str += f"UID={self.config.username};PWD={self.config.password};"
            else:
                conn_str += "Trusted_Connection=yes;"
            
            # Add timeout
            conn_str += f"Connection Timeout={self.config.timeout};"
            
            logger.info(f"Connecting to SQL Server (pyodbc): {self.config.host}:{self.config.port}/{self.config.database}")
            
            self._connection = pyodbc.connect(conn_str, autocommit=(self.mode == QueryMode.READ_ONLY))
            self._cursor = self._connection.cursor()
            self._connected = True
            self._driver = "pyodbc"
            
            logger.info(f"  [OK] SQL Server connected (pyodbc)")
            return True
            
        except ImportError:
            logger.debug("pyodbc not available")
            return False
        except Exception as e:
            logger.debug(f"pyodbc connection failed: {e}")
            return False
    
    def _try_pymssql(self) -> bool:
        """Try connecting with pymssql."""
        try:
            import pymssql
            
            logger.info(f"Connecting to SQL Server (pymssql): {self.config.host}:{self.config.port}/{self.config.database}")
            
            self._connection = pymssql.connect(
                server=self.config.host,
                port=self.config.port,
                database=self.config.database,
                user=self.config.username,
                password=self.config.password,
                timeout=self.config.timeout,
                as_dict=True
            )
            
            if self.mode == QueryMode.READ_ONLY:
                self._connection.autocommit(True)
            
            self._cursor = self._connection.cursor()
            self._connected = True
            self._driver = "pymssql"
            
            logger.info(f"  [OK] SQL Server connected (pymssql)")
            return True
            
        except ImportError:
            logger.debug("pymssql not available")
            return False
        except Exception as e:
            logger.debug(f"pymssql connection failed: {e}")
            return False
    
    def disconnect(self) -> None:
        """Close SQL Server connection."""
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        
        if self._connection:
            self._connection.close()
            self._connection = None
        
        self._connected = False
        self._driver = None
        logger.info("SQL Server disconnected")
    
    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute T-SQL query on SQL Server.
        
        Args:
            query: T-SQL query string
            params: Query parameters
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
            
            # Add TOP if not present for SELECT queries (SQL Server style)
            query_upper = query.strip().upper()
            if query_upper.startswith("SELECT") and "TOP" not in query_upper and "LIMIT" not in query_upper:
                # Insert TOP after SELECT
                query = query.replace("SELECT", f"SELECT TOP {limit}", 1)
            
            logger.debug(f"Executing: {query[:100]}...")
            
            if params:
                self._cursor.execute(query, params)
            else:
                self._cursor.execute(query)
            
            # Get results for SELECT queries
            if self.is_read_only_query(query):
                rows = self._cursor.fetchall()
                
                # Handle different cursor types
                if self._driver == "pymssql":
                    # pymssql with as_dict=True returns list of dicts
                    data = list(rows)
                    columns = list(rows[0].keys()) if rows else []
                else:
                    # pyodbc returns Row objects
                    columns = [desc[0] for desc in self._cursor.description] if self._cursor.description else []
                    data = [dict(zip(columns, row)) for row in rows]
                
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
        """Get list of tables in SQL Server database."""
        schema = schema or self.config.schema or "dbo"
        
        query = """
            SELECT 
                t.TABLE_NAME as table_name,
                t.TABLE_SCHEMA as table_schema,
                t.TABLE_TYPE as table_type,
                p.rows as row_count
            FROM INFORMATION_SCHEMA.TABLES t
            LEFT JOIN sys.partitions p ON p.object_id = OBJECT_ID(t.TABLE_SCHEMA + '.' + t.TABLE_NAME) AND p.index_id < 2
            WHERE t.TABLE_SCHEMA = ?
            ORDER BY t.TABLE_NAME
        """
        
        result = self.execute_query(query, (schema,))
        
        if not result.success:
            logger.error(f"Failed to get tables: {result.error}")
            return []
        
        tables = []
        for row in result.data or []:
            tables.append(TableInfo(
                name=row["table_name"],
                schema=row["table_schema"],
                table_type="TABLE" if row["table_type"] == "BASE TABLE" else row["table_type"],
                row_count=row.get("row_count")
            ))
        
        return tables
    
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableInfo:
        """Get detailed schema for a SQL Server table."""
        schema = schema or self.config.schema or "dbo"
        
        # Get columns
        columns_query = """
            SELECT 
                c.COLUMN_NAME as column_name,
                c.DATA_TYPE as data_type,
                c.IS_NULLABLE as is_nullable,
                c.COLUMN_DEFAULT as column_default,
                c.CHARACTER_MAXIMUM_LENGTH as max_length,
                c.NUMERIC_PRECISION as numeric_precision,
                c.NUMERIC_SCALE as numeric_scale
            FROM INFORMATION_SCHEMA.COLUMNS c
            WHERE c.TABLE_SCHEMA = ? AND c.TABLE_NAME = ?
            ORDER BY c.ORDINAL_POSITION
        """
        
        columns_result = self.execute_query(columns_query, (schema, table_name))
        
        columns = []
        if columns_result.success and columns_result.data:
            for row in columns_result.data:
                columns.append({
                    "name": row["column_name"],
                    "type": row["data_type"],
                    "nullable": row["is_nullable"] == "YES",
                    "default": row["column_default"],
                    "max_length": row.get("max_length"),
                    "precision": row.get("numeric_precision"),
                    "scale": row.get("numeric_scale")
                })
        
        # Get primary key
        pk_query = """
            SELECT c.COLUMN_NAME
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.CONSTRAINT_COLUMN_USAGE c 
                ON tc.CONSTRAINT_NAME = c.CONSTRAINT_NAME
            WHERE tc.TABLE_SCHEMA = ? 
                AND tc.TABLE_NAME = ? 
                AND tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
        """
        
        pk_result = self.execute_query(pk_query, (schema, table_name))
        primary_key = [row["COLUMN_NAME"] for row in pk_result.data or []] if pk_result.success else []
        
        # Get foreign keys
        fk_query = """
            SELECT 
                c.COLUMN_NAME as column_name,
                rc.TABLE_SCHEMA as ref_schema,
                rc.TABLE_NAME as ref_table,
                rc.COLUMN_NAME as ref_column
            FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE c
            JOIN INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS r 
                ON c.CONSTRAINT_NAME = r.CONSTRAINT_NAME
            JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE rc 
                ON r.UNIQUE_CONSTRAINT_NAME = rc.CONSTRAINT_NAME
            WHERE c.TABLE_SCHEMA = ? AND c.TABLE_NAME = ?
        """
        
        fk_result = self.execute_query(fk_query, (schema, table_name))
        foreign_keys = []
        if fk_result.success and fk_result.data:
            for row in fk_result.data:
                foreign_keys.append({
                    "column": row["column_name"],
                    "references_table": f"{row['ref_schema']}.{row['ref_table']}",
                    "references_column": row["ref_column"]
                })
        
        # Get indexes
        idx_query = """
            SELECT 
                i.name as index_name,
                c.name as column_name,
                i.is_unique
            FROM sys.indexes i
            JOIN sys.index_columns ic ON i.object_id = ic.object_id AND i.index_id = ic.index_id
            JOIN sys.columns c ON ic.object_id = c.object_id AND ic.column_id = c.column_id
            WHERE i.object_id = OBJECT_ID(? + '.' + ?)
        """
        
        idx_result = self.execute_query(idx_query, (schema, table_name))
        indexes = []
        if idx_result.success and idx_result.data:
            for row in idx_result.data:
                indexes.append({
                    "name": row["index_name"],
                    "column": row["column_name"],
                    "unique": row["is_unique"]
                })
        
        # Get row count
        count_result = self.execute_query(f"SELECT COUNT(*) as cnt FROM [{schema}].[{table_name}]")
        row_count = count_result.data[0]["cnt"] if count_result.success and count_result.data else None
        
        return TableInfo(
            name=table_name,
            schema=schema,
            columns=columns,
            primary_key=primary_key,
            foreign_keys=foreign_keys,
            indexes=indexes,
            row_count=row_count
        )
    
    def get_database_info(self) -> DatabaseInfo:
        """Get SQL Server database metadata."""
        # Get version
        version_result = self.execute_query("SELECT @@VERSION as version")
        version = version_result.data[0]["version"].split('\n')[0] if version_result.success and version_result.data else "Unknown"
        
        # Get database size
        size_query = """
            SELECT SUM(size * 8 * 1024) as size_bytes
            FROM sys.database_files
        """
        size_result = self.execute_query(size_query)
        size_bytes = size_result.data[0]["size_bytes"] if size_result.success and size_result.data else None
        
        # Get server info
        server_info = {
            "server_name": None,
            "edition": None,
            "collation": None
        }
        
        info_queries = {
            "server_name": "SELECT @@SERVERNAME",
            "edition": "SELECT SERVERPROPERTY('Edition')",
            "collation": "SELECT SERVERPROPERTY('Collation')"
        }
        
        for key, query in info_queries.items():
            result = self.execute_query(query)
            if result.success and result.data:
                server_info[key] = list(result.data[0].values())[0]
        
        # Get tables
        tables = self.get_tables()
        
        self._db_info = DatabaseInfo(
            db_type=self.DB_TYPE,
            version=version,
            database_name=self.config.database,
            schema_name=self.config.schema or "dbo",
            server_info=server_info,
            tables=tables,
            size_bytes=size_bytes,
            collation=server_info.get("collation")
        )
        
        return self._db_info