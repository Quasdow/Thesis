"""
PostgreSQL Connector
====================
Database connector for PostgreSQL.

Uses: psycopg2 or psycopg (async)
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


class PostgreSQLConnector(BaseDatabaseConnector):
    """
    PostgreSQL database connector.
    
    Features:
    - Full SQL support
    - Schema exploration
    - JSON/JSONB support
    - Array types
    - Connection pooling ready
    """
    
    DB_TYPE = DatabaseType.POSTGRESQL
    DEFAULT_PORT = 5432
    DSN_SCHEMES = ["postgresql", "postgres", "psycopg2", "pg"]
    
    def __init__(
        self,
        config: ConnectionConfig,
        mode: QueryMode = QueryMode.READ_ONLY
    ):
        """Initialize PostgreSQL connector."""
        super().__init__(config, mode)
        self._cursor = None
    
    def connect(self) -> bool:
        """Establish PostgreSQL connection."""
        try:
            import psycopg2
            from psycopg2.extras import RealDictCursor
            
            conn_params = {
                "host": self.config.host,
                "port": self.config.port,
                "dbname": self.config.database,
                "user": self.config.username,
                "password": self.config.password,
                "connect_timeout": self.config.timeout
            }
            
            # Add SSL mode if specified
            if self.config.ssl_mode:
                conn_params["sslmode"] = self.config.ssl_mode
            
            # Add schema search path
            if self.config.schema:
                conn_params["options"] = f"-c search_path={self.config.schema}"
            
            logger.info(f"Connecting to PostgreSQL: {self.config.host}:{self.config.port}/{self.config.database}")
            
            self._connection = psycopg2.connect(**conn_params)
            self._connection.autocommit = True if self.mode == QueryMode.READ_ONLY else False
            self._cursor = self._connection.cursor(cursor_factory=RealDictCursor)
            self._connected = True
            
            logger.info(f"  [OK] PostgreSQL connected")
            return True
            
        except ImportError:
            logger.error("psycopg2 not installed. Install: pip install psycopg2-binary")
            raise
        except Exception as e:
            logger.error(f"  [X] PostgreSQL connection failed: {e}")
            self._connected = False
            raise
    
    def disconnect(self) -> None:
        """Close PostgreSQL connection."""
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        
        if self._connection:
            self._connection.close()
            self._connection = None
        
        self._connected = False
        logger.info("PostgreSQL disconnected")
    
    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute SQL query on PostgreSQL.
        
        Args:
            query: SQL query string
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
            
            # Add LIMIT if not present for SELECT queries
            query_upper = query.strip().upper()
            if query_upper.startswith("SELECT") and "LIMIT" not in query_upper:
                query = f"{query.rstrip(';')} LIMIT {limit}"
            
            logger.debug(f"Executing: {query[:100]}...")
            
            if params:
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
        """Get list of tables in PostgreSQL database."""
        schema = schema or self.config.schema or "public"
        
        query = """
            SELECT 
                t.table_name,
                t.table_schema,
                t.table_type,
                pg_catalog.obj_description(c.oid, 'pg_class') as comment,
                pg_total_relation_size(c.oid) as size_bytes
            FROM information_schema.tables t
            LEFT JOIN pg_catalog.pg_class c ON c.relname = t.table_name
            LEFT JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace AND n.nspname = t.table_schema
            WHERE t.table_schema = %s
            ORDER BY t.table_name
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
                table_type=row["table_type"],
                size_bytes=row.get("size_bytes"),
                comment=row.get("comment")
            ))
        
        return tables
    
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableInfo:
        """Get detailed schema for a PostgreSQL table."""
        schema = schema or self.config.schema or "public"
        
        # Get columns
        columns_query = """
            SELECT 
                c.column_name,
                c.data_type,
                c.is_nullable,
                c.column_default,
                c.character_maximum_length,
                c.numeric_precision,
                c.numeric_scale,
                pg_catalog.col_description(format('%%s.%%s', c.table_schema, c.table_name)::regclass::oid, c.ordinal_position) as comment
            FROM information_schema.columns c
            WHERE c.table_schema = %s AND c.table_name = %s
            ORDER BY c.ordinal_position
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
                    "max_length": row.get("character_maximum_length"),
                    "precision": row.get("numeric_precision"),
                    "scale": row.get("numeric_scale"),
                    "comment": row.get("comment")
                })
        
        # Get primary key
        pk_query = """
            SELECT a.attname
            FROM pg_index i
            JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY(i.indkey)
            WHERE i.indrelid = %s::regclass AND i.indisprimary
        """
        
        pk_result = self.execute_query(pk_query, (f"{schema}.{table_name}",))
        primary_key = [row["attname"] for row in pk_result.data or []] if pk_result.success else []
        
        # Get foreign keys
        fk_query = """
            SELECT
                kcu.column_name,
                ccu.table_schema AS foreign_table_schema,
                ccu.table_name AS foreign_table_name,
                ccu.column_name AS foreign_column_name
            FROM information_schema.table_constraints AS tc
            JOIN information_schema.key_column_usage AS kcu
                ON tc.constraint_name = kcu.constraint_name
            JOIN information_schema.constraint_column_usage AS ccu
                ON ccu.constraint_name = tc.constraint_name
            WHERE tc.constraint_type = 'FOREIGN KEY'
                AND tc.table_schema = %s
                AND tc.table_name = %s
        """
        
        fk_result = self.execute_query(fk_query, (schema, table_name))
        foreign_keys = []
        if fk_result.success and fk_result.data:
            for row in fk_result.data:
                foreign_keys.append({
                    "column": row["column_name"],
                    "references_table": f"{row['foreign_table_schema']}.{row['foreign_table_name']}",
                    "references_column": row["foreign_column_name"]
                })
        
        # Get indexes
        idx_query = """
            SELECT
                i.relname as index_name,
                a.attname as column_name,
                ix.indisunique as is_unique,
                ix.indisprimary as is_primary
            FROM pg_class t
            JOIN pg_index ix ON t.oid = ix.indrelid
            JOIN pg_class i ON i.oid = ix.indexrelid
            JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = ANY(ix.indkey)
            JOIN pg_namespace n ON n.oid = t.relnamespace
            WHERE t.relname = %s AND n.nspname = %s
        """
        
        idx_result = self.execute_query(idx_query, (table_name, schema))
        indexes = []
        if idx_result.success and idx_result.data:
            for row in idx_result.data:
                indexes.append({
                    "name": row["index_name"],
                    "column": row["column_name"],
                    "unique": row["is_unique"],
                    "primary": row["is_primary"]
                })
        
        # Get row count
        count_result = self.execute_query(f"SELECT COUNT(*) as cnt FROM {schema}.{table_name}")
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
        """Get PostgreSQL database metadata."""
        # Get version
        version_result = self.execute_query("SELECT version()")
        version = version_result.data[0]["version"] if version_result.success and version_result.data else "Unknown"
        
        # Get database size
        size_result = self.execute_query(
            "SELECT pg_database_size(current_database()) as size"
        )
        size_bytes = size_result.data[0]["size"] if size_result.success and size_result.data else None
        
        # Get server info
        server_info = {}
        info_queries = {
            "current_database": "SELECT current_database()",
            "current_user": "SELECT current_user",
            "server_encoding": "SHOW server_encoding",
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
            schema_name=self.config.schema or "public",
            server_info=server_info,
            tables=tables,
            size_bytes=size_bytes
        )
        
        return self._db_info