"""
MySQL/MariaDB Connector
=======================
Database connector for MySQL and MariaDB.

Uses: pymysql or mysql-connector-python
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


class MySQLConnector(BaseDatabaseConnector):
    """
    MySQL/MariaDB database connector.
    
    Features:
    - Full MySQL/MariaDB SQL support
    - Schema exploration
    - Multiple authentication methods
    - SSL support
    """
    
    DB_TYPE = DatabaseType.MYSQL
    DEFAULT_PORT = 3306
    DSN_SCHEMES = ["mysql", "mysql+pymysql", "mysql+mysqldb", "mysql+mysqlconnector"]
    
    def __init__(
        self,
        config: ConnectionConfig,
        mode: QueryMode = QueryMode.READ_ONLY
    ):
        """Initialize MySQL connector."""
        super().__init__(config, mode)
        self._cursor = None
    
    def connect(self) -> bool:
        """Establish MySQL connection."""
        try:
            import pymysql
            from pymysql.cursors import DictCursor
            
            conn_params = {
                "host": self.config.host,
                "port": self.config.port,
                "database": self.config.database,
                "user": self.config.username,
                "password": self.config.password,
                "charset": self.config.charset or "utf8mb4",
                "connect_timeout": self.config.timeout,
                "cursorclass": DictCursor
            }
            
            # Add SSL if specified
            if self.config.ssl_mode:
                conn_params["ssl"] = {"ssl": True}
            
            logger.info(f"Connecting to MySQL: {self.config.host}:{self.config.port}/{self.config.database}")
            
            self._connection = pymysql.connect(**conn_params)
            self._connection.autocommit(True if self.mode == QueryMode.READ_ONLY else False)
            self._cursor = self._connection.cursor()
            self._connected = True
            
            logger.info(f"  [OK] MySQL connected")
            return True
            
        except ImportError:
            logger.error("pymysql not installed. Install: pip install pymysql")
            raise
        except Exception as e:
            logger.error(f"  [X] MySQL connection failed: {e}")
            self._connected = False
            raise
    
    def disconnect(self) -> None:
        """Close MySQL connection."""
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        
        if self._connection:
            self._connection.close()
            self._connection = None
        
        self._connected = False
        logger.info("MySQL disconnected")
    
    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute SQL query on MySQL.
        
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
        """Get list of tables in MySQL database."""
        database = schema or self.config.database
        
        query = """
            SELECT 
                TABLE_NAME as table_name,
                TABLE_SCHEMA as table_schema,
                TABLE_TYPE as table_type,
                TABLE_COMMENT as comment,
                DATA_LENGTH + INDEX_LENGTH as size_bytes,
                TABLE_ROWS as row_count
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
            ORDER BY TABLE_NAME
        """
        
        result = self.execute_query(query, (database,))
        
        if not result.success:
            logger.error(f"Failed to get tables: {result.error}")
            return []
        
        tables = []
        for row in result.data or []:
            tables.append(TableInfo(
                name=row["table_name"],
                schema=row["table_schema"],
                table_type="TABLE" if row["table_type"] == "BASE TABLE" else row["table_type"],
                size_bytes=row.get("size_bytes"),
                row_count=row.get("row_count"),
                comment=row.get("comment")
            ))
        
        return tables
    
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableInfo:
        """Get detailed schema for a MySQL table."""
        database = schema or self.config.database
        
        # Get columns
        columns_query = """
            SELECT 
                COLUMN_NAME as column_name,
                DATA_TYPE as data_type,
                COLUMN_TYPE as column_type,
                IS_NULLABLE as is_nullable,
                COLUMN_DEFAULT as column_default,
                CHARACTER_MAXIMUM_LENGTH as max_length,
                NUMERIC_PRECISION as numeric_precision,
                NUMERIC_SCALE as numeric_scale,
                COLUMN_KEY as column_key,
                EXTRA as extra,
                COLUMN_COMMENT as comment
            FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY ORDINAL_POSITION
        """
        
        columns_result = self.execute_query(columns_query, (database, table_name))
        
        columns = []
        if columns_result.success and columns_result.data:
            for row in columns_result.data:
                columns.append({
                    "name": row["column_name"],
                    "type": row["column_type"],
                    "data_type": row["data_type"],
                    "nullable": row["is_nullable"] == "YES",
                    "default": row["column_default"],
                    "max_length": row.get("max_length"),
                    "precision": row.get("numeric_precision"),
                    "scale": row.get("numeric_scale"),
                    "key": row.get("column_key"),
                    "extra": row.get("extra"),
                    "comment": row.get("comment")
                })
        
        # Get primary key
        primary_key = [col["name"] for col in columns if col.get("key") == "PRI"]
        
        # Get foreign keys
        fk_query = """
            SELECT 
                COLUMN_NAME as column_name,
                REFERENCED_TABLE_SCHEMA as ref_schema,
                REFERENCED_TABLE_NAME as ref_table,
                REFERENCED_COLUMN_NAME as ref_column
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = %s 
                AND TABLE_NAME = %s 
                AND REFERENCED_TABLE_NAME IS NOT NULL
        """
        
        fk_result = self.execute_query(fk_query, (database, table_name))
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
                INDEX_NAME as index_name,
                COLUMN_NAME as column_name,
                NON_UNIQUE as non_unique,
                INDEX_TYPE as index_type
            FROM information_schema.STATISTICS
            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
            ORDER BY INDEX_NAME, SEQ_IN_INDEX
        """
        
        idx_result = self.execute_query(idx_query, (database, table_name))
        indexes = []
        if idx_result.success and idx_result.data:
            for row in idx_result.data:
                indexes.append({
                    "name": row["index_name"],
                    "column": row["column_name"],
                    "unique": row["non_unique"] == 0,
                    "type": row["index_type"]
                })
        
        # Get row count
        count_result = self.execute_query(f"SELECT COUNT(*) as cnt FROM `{database}`.`{table_name}`")
        row_count = count_result.data[0]["cnt"] if count_result.success and count_result.data else None
        
        return TableInfo(
            name=table_name,
            schema=database,
            columns=columns,
            primary_key=primary_key,
            foreign_keys=foreign_keys,
            indexes=indexes,
            row_count=row_count
        )
    
    def get_database_info(self) -> DatabaseInfo:
        """Get MySQL database metadata."""
        # Get version
        version_result = self.execute_query("SELECT VERSION() as version")
        version = version_result.data[0]["version"] if version_result.success and version_result.data else "Unknown"
        
        # Get database size
        size_query = """
            SELECT SUM(DATA_LENGTH + INDEX_LENGTH) as size
            FROM information_schema.TABLES
            WHERE TABLE_SCHEMA = %s
        """
        size_result = self.execute_query(size_query, (self.config.database,))
        size_bytes = size_result.data[0]["size"] if size_result.success and size_result.data else None
        
        # Get charset and collation
        charset_result = self.execute_query(
            "SELECT DEFAULT_CHARACTER_SET_NAME as charset, DEFAULT_COLLATION_NAME as collation "
            "FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s",
            (self.config.database,)
        )
        
        charset = None
        collation = None
        if charset_result.success and charset_result.data:
            charset = charset_result.data[0].get("charset")
            collation = charset_result.data[0].get("collation")
        
        # Get server info
        server_info = {}
        info_queries = {
            "database": "SELECT DATABASE()",
            "user": "SELECT USER()",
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
            server_info=server_info,
            tables=tables,
            size_bytes=size_bytes,
            charset=charset,
            collation=collation
        )
        
        return self._db_info


class MariaDBConnector(MySQLConnector):
    """
    MariaDB database connector.
    
    Inherits from MySQLConnector as MariaDB is MySQL-compatible.
    """
    
    DB_TYPE = DatabaseType.MARIADB
    DSN_SCHEMES = ["mariadb", "mariadb+pymysql"]