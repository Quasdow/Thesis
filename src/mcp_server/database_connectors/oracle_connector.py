"""
Oracle Connector
================
Database connector for Oracle Database.

Uses: cx_Oracle or oracledb (python-oracledb)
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


class OracleConnector(BaseDatabaseConnector):
    """
    Oracle database connector.
    
    Features:
    - Full Oracle SQL/PL-SQL support
    - Schema exploration
    - Thin and Thick client modes
    - TNS and Easy Connect support
    """
    
    DB_TYPE = DatabaseType.ORACLE
    DEFAULT_PORT = 1521
    DSN_SCHEMES = ["oracle", "oracle+cx_oracle", "oracle+oracledb"]
    
    def __init__(
        self,
        config: ConnectionConfig,
        mode: QueryMode = QueryMode.READ_ONLY
    ):
        """Initialize Oracle connector."""
        super().__init__(config, mode)
        self._cursor = None
        self._driver = None
    
    def connect(self) -> bool:
        """Establish Oracle connection."""
        # Try oracledb first (newer), then cx_Oracle
        if self._try_oracledb():
            return True
        
        if self._try_cx_oracle():
            return True
        
        raise ImportError(
            "No Oracle driver available. Install one of:\n"
            "  pip install oracledb (recommended, pure Python)\n"
            "  pip install cx_Oracle (requires Oracle Client)"
        )
    
    def _try_oracledb(self) -> bool:
        """Try connecting with python-oracledb."""
        try:
            import oracledb
            
            # Build DSN
            dsn = self._build_dsn()
            
            logger.info(f"Connecting to Oracle (oracledb): {self.config.host}:{self.config.port}")
            
            self._connection = oracledb.connect(
                user=self.config.username,
                password=self.config.password,
                dsn=dsn
            )
            
            if self.mode == QueryMode.READ_ONLY:
                self._connection.autocommit = True
            
            self._cursor = self._connection.cursor()
            self._connected = True
            self._driver = "oracledb"
            
            logger.info(f"  [OK] Oracle connected (oracledb)")
            return True
            
        except ImportError:
            logger.debug("oracledb not available")
            return False
        except Exception as e:
            logger.debug(f"oracledb connection failed: {e}")
            return False
    
    def _try_cx_oracle(self) -> bool:
        """Try connecting with cx_Oracle."""
        try:
            import cx_Oracle
            
            # Build DSN
            dsn = self._build_dsn()
            
            logger.info(f"Connecting to Oracle (cx_Oracle): {self.config.host}:{self.config.port}")
            
            self._connection = cx_Oracle.connect(
                user=self.config.username,
                password=self.config.password,
                dsn=dsn
            )
            
            if self.mode == QueryMode.READ_ONLY:
                self._connection.autocommit = True
            
            self._cursor = self._connection.cursor()
            self._connected = True
            self._driver = "cx_Oracle"
            
            logger.info(f"  [OK] Oracle connected (cx_Oracle)")
            return True
            
        except ImportError:
            logger.debug("cx_Oracle not available")
            return False
        except Exception as e:
            logger.debug(f"cx_Oracle connection failed: {e}")
            return False
    
    def _build_dsn(self) -> str:
        """Build Oracle DSN string."""
        # Check for service name vs SID
        service_name = self.config.options.get("service_name", self.config.database)
        sid = self.config.options.get("sid")
        
        if sid:
            # SID-based connection
            dsn = f"{self.config.host}:{self.config.port}:{sid}"
        else:
            # Service name (Easy Connect)
            dsn = f"{self.config.host}:{self.config.port}/{service_name}"
        
        return dsn
    
    def disconnect(self) -> None:
        """Close Oracle connection."""
        if self._cursor:
            self._cursor.close()
            self._cursor = None
        
        if self._connection:
            self._connection.close()
            self._connection = None
        
        self._connected = False
        self._driver = None
        logger.info("Oracle disconnected")
    
    def execute_query(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute Oracle SQL query.
        
        Args:
            query: SQL query string
            params: Query parameters (use :named placeholders)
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
            
            # Add FETCH FIRST for Oracle 12c+ or ROWNUM for older
            query_upper = query.strip().upper()
            if query_upper.startswith("SELECT") and "FETCH" not in query_upper and "ROWNUM" not in query_upper:
                # Use FETCH FIRST (Oracle 12c+)
                query = f"{query.rstrip(';')} FETCH FIRST {limit} ROWS ONLY"
            
            logger.debug(f"Executing: {query[:100]}...")
            
            if params:
                self._cursor.execute(query, params)
            else:
                self._cursor.execute(query)
            
            # Get results for SELECT queries
            if self.is_read_only_query(query):
                rows = self._cursor.fetchall()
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
        """Get list of tables in Oracle database."""
        schema = (schema or self.config.schema or self.config.username).upper()
        
        query = """
            SELECT 
                t.TABLE_NAME as table_name,
                t.OWNER as table_schema,
                'TABLE' as table_type,
                t.NUM_ROWS as row_count,
                s.BYTES as size_bytes,
                c.COMMENTS as comment
            FROM ALL_TABLES t
            LEFT JOIN ALL_TAB_COMMENTS c ON t.OWNER = c.OWNER AND t.TABLE_NAME = c.TABLE_NAME
            LEFT JOIN DBA_SEGMENTS s ON t.OWNER = s.OWNER AND t.TABLE_NAME = s.SEGMENT_NAME
            WHERE t.OWNER = :schema
            ORDER BY t.TABLE_NAME
        """
        
        result = self.execute_query(query, {"schema": schema})
        
        if not result.success:
            # Try without DBA_SEGMENTS (requires privileges)
            query_simple = """
                SELECT 
                    t.TABLE_NAME as table_name,
                    t.OWNER as table_schema,
                    'TABLE' as table_type,
                    t.NUM_ROWS as row_count
                FROM ALL_TABLES t
                WHERE t.OWNER = :schema
                ORDER BY t.TABLE_NAME
            """
            result = self.execute_query(query_simple, {"schema": schema})
        
        if not result.success:
            logger.error(f"Failed to get tables: {result.error}")
            return []
        
        tables = []
        for row in result.data or []:
            tables.append(TableInfo(
                name=row["table_name"],
                schema=row["table_schema"],
                table_type=row.get("table_type", "TABLE"),
                row_count=row.get("row_count"),
                size_bytes=row.get("size_bytes"),
                comment=row.get("comment")
            ))
        
        return tables
    
    def get_table_schema(self, table_name: str, schema: Optional[str] = None) -> TableInfo:
        """Get detailed schema for an Oracle table."""
        schema = (schema or self.config.schema or self.config.username).upper()
        table_name = table_name.upper()
        
        # Get columns
        columns_query = """
            SELECT 
                c.COLUMN_NAME as column_name,
                c.DATA_TYPE as data_type,
                c.NULLABLE as is_nullable,
                c.DATA_DEFAULT as column_default,
                c.DATA_LENGTH as max_length,
                c.DATA_PRECISION as numeric_precision,
                c.DATA_SCALE as numeric_scale,
                cc.COMMENTS as comment
            FROM ALL_TAB_COLUMNS c
            LEFT JOIN ALL_COL_COMMENTS cc 
                ON c.OWNER = cc.OWNER 
                AND c.TABLE_NAME = cc.TABLE_NAME 
                AND c.COLUMN_NAME = cc.COLUMN_NAME
            WHERE c.OWNER = :schema AND c.TABLE_NAME = :table_name
            ORDER BY c.COLUMN_ID
        """
        
        columns_result = self.execute_query(columns_query, {"schema": schema, "table_name": table_name})
        
        columns = []
        if columns_result.success and columns_result.data:
            for row in columns_result.data:
                columns.append({
                    "name": row["column_name"],
                    "type": row["data_type"],
                    "nullable": row["is_nullable"] == "Y",
                    "default": row["column_default"],
                    "max_length": row.get("max_length"),
                    "precision": row.get("numeric_precision"),
                    "scale": row.get("numeric_scale"),
                    "comment": row.get("comment")
                })
        
        # Get primary key
        pk_query = """
            SELECT cc.COLUMN_NAME
            FROM ALL_CONSTRAINTS c
            JOIN ALL_CONS_COLUMNS cc ON c.CONSTRAINT_NAME = cc.CONSTRAINT_NAME AND c.OWNER = cc.OWNER
            WHERE c.OWNER = :schema 
                AND c.TABLE_NAME = :table_name 
                AND c.CONSTRAINT_TYPE = 'P'
            ORDER BY cc.POSITION
        """
        
        pk_result = self.execute_query(pk_query, {"schema": schema, "table_name": table_name})
        primary_key = [row["COLUMN_NAME"] for row in pk_result.data or []] if pk_result.success else []
        
        # Get foreign keys
        fk_query = """
            SELECT 
                cc.COLUMN_NAME as column_name,
                rc.OWNER as ref_schema,
                rc.TABLE_NAME as ref_table,
                rcc.COLUMN_NAME as ref_column
            FROM ALL_CONSTRAINTS c
            JOIN ALL_CONS_COLUMNS cc ON c.CONSTRAINT_NAME = cc.CONSTRAINT_NAME AND c.OWNER = cc.OWNER
            JOIN ALL_CONSTRAINTS rc ON c.R_CONSTRAINT_NAME = rc.CONSTRAINT_NAME
            JOIN ALL_CONS_COLUMNS rcc ON rc.CONSTRAINT_NAME = rcc.CONSTRAINT_NAME AND rc.OWNER = rcc.OWNER
            WHERE c.OWNER = :schema 
                AND c.TABLE_NAME = :table_name 
                AND c.CONSTRAINT_TYPE = 'R'
        """
        
        fk_result = self.execute_query(fk_query, {"schema": schema, "table_name": table_name})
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
                i.INDEX_NAME as index_name,
                ic.COLUMN_NAME as column_name,
                i.UNIQUENESS as uniqueness
            FROM ALL_INDEXES i
            JOIN ALL_IND_COLUMNS ic ON i.INDEX_NAME = ic.INDEX_NAME AND i.OWNER = ic.INDEX_OWNER
            WHERE i.TABLE_OWNER = :schema AND i.TABLE_NAME = :table_name
            ORDER BY i.INDEX_NAME, ic.COLUMN_POSITION
        """
        
        idx_result = self.execute_query(idx_query, {"schema": schema, "table_name": table_name})
        indexes = []
        if idx_result.success and idx_result.data:
            for row in idx_result.data:
                indexes.append({
                    "name": row["index_name"],
                    "column": row["column_name"],
                    "unique": row["uniqueness"] == "UNIQUE"
                })
        
        # Get row count
        count_result = self.execute_query(f'SELECT COUNT(*) as cnt FROM "{schema}"."{table_name}"')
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
        """Get Oracle database metadata."""
        # Get version
        version_result = self.execute_query("SELECT * FROM V$VERSION WHERE BANNER LIKE 'Oracle%'")
        if version_result.success and version_result.data:
            version = version_result.data[0].get("BANNER", "Unknown")
        else:
            # Fallback
            version_result = self.execute_query("SELECT BANNER FROM V$VERSION FETCH FIRST 1 ROWS ONLY")
            version = version_result.data[0]["BANNER"] if version_result.success and version_result.data else "Unknown"
        
        # Get server info
        server_info = {
            "instance_name": None,
            "host_name": None,
            "db_name": None
        }
        
        instance_result = self.execute_query("SELECT INSTANCE_NAME, HOST_NAME FROM V$INSTANCE")
        if instance_result.success and instance_result.data:
            server_info["instance_name"] = instance_result.data[0].get("INSTANCE_NAME")
            server_info["host_name"] = instance_result.data[0].get("HOST_NAME")
        
        db_result = self.execute_query("SELECT NAME FROM V$DATABASE")
        if db_result.success and db_result.data:
            server_info["db_name"] = db_result.data[0].get("NAME")
        
        # Get NLS settings
        nls_result = self.execute_query("SELECT * FROM NLS_DATABASE_PARAMETERS WHERE PARAMETER IN ('NLS_CHARACTERSET', 'NLS_NCHAR_CHARACTERSET')")
        charset = None
        if nls_result.success and nls_result.data:
            for row in nls_result.data:
                if row.get("PARAMETER") == "NLS_CHARACTERSET":
                    charset = row.get("VALUE")
        
        # Get tables
        tables = self.get_tables()
        
        self._db_info = DatabaseInfo(
            db_type=self.DB_TYPE,
            version=version,
            database_name=self.config.database,
            schema_name=self.config.schema or self.config.username,
            server_info=server_info,
            tables=tables,
            charset=charset
        )
        
        return self._db_info