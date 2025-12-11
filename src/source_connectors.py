"""
Source Connector Factory - FIXED VERSION

Purpose: Create and manage connectors for different data source types
- Factory pattern for connector creation
- Unified interface for all connectors
- Lazy loading and connection pooling
- Error handling and retry logic
- PATH RESOLUTION: Convert relative paths to absolute

Author: MCP Analytics Server
Version: 2.4.1 (Fixed path resolution)
"""

import os
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional, Any, Union, Protocol
from abc import ABC, abstractmethod
from dataclasses import dataclass
import logging
from datetime import datetime

# Try relative import first, then absolute import for flexibility
try:
    from .source_registry import (
        SourceRegistry, 
        SourceType, 
        SourceStatus,
        SourceInfo,
        get_registry
    )
except ImportError:
    from source_registry import (
        SourceRegistry, 
        SourceType, 
        SourceStatus,
        SourceInfo,
        get_registry
    )

logger = logging.getLogger(__name__)

# PROJECT ROOT for path resolution
# Try to detect from common locations
def _detect_project_root() -> Path:
    """Detect project root directory"""
    # Check environment variable first
    if 'MCP_PROJECT_ROOT' in os.environ:
        return Path(os.environ['MCP_PROJECT_ROOT'])
    
    # Try to find by looking for common project markers
    current = Path.cwd()
    markers = ['src', 'data', 'notebooks', 'pyproject.toml', 'setup.py']
    
    for parent in [current] + list(current.parents):
        if any((parent / marker).exists() for marker in markers):
            return parent
    
    return current

PROJECT_ROOT = _detect_project_root()


def resolve_path(path: str) -> str:
    """
    Resolve a path to absolute path.
    
    - If already absolute, return as-is
    - If relative, resolve against PROJECT_ROOT
    """
    p = Path(path)
    if p.is_absolute():
        return str(p)
    else:
        resolved = PROJECT_ROOT / path
        return str(resolved)


class DataConnector(ABC):
    """Abstract base class for all data connectors"""
    
    @abstractmethod
    def connect(self) -> bool:
        """Establish connection to the data source"""
        pass
    
    @abstractmethod
    def disconnect(self) -> bool:
        """Close connection to the data source"""
        pass
    
    @abstractmethod
    def is_connected(self) -> bool:
        """Check if connected"""
        pass
    
    @abstractmethod
    def get_schema(self) -> Dict[str, Any]:
        """Get schema information"""
        pass
    
    @abstractmethod
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        """Execute a query and return results"""
        pass
    
    @abstractmethod
    def get_tables(self) -> List[str]:
        """Get list of available tables/files"""
        pass


class CSVConnector(DataConnector):
    """Connector for CSV file sources"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        # FIXED: Resolve path to absolute
        raw_path = params.get('base_path') or params.get('path', '')
        self.base_path = resolve_path(raw_path)
        self.files = params.get('files', {})
        self.encoding = params.get('encoding', 'utf-8')
        self.delimiter = params.get('delimiter', ',')
        self._connected = False
        self._cached_schemas: Dict[str, Dict] = {}
        
        logger.debug(f"CSVConnector initialized: {self.base_path}")
    
    def connect(self) -> bool:
        """Verify CSV files exist"""
        try:
            if self.files:
                # Multiple files mode
                found = 0
                for name, filename in self.files.items():
                    path = os.path.join(self.base_path, filename)
                    if os.path.exists(path):
                        found += 1
                    else:
                        logger.warning(f"CSV file not found: {path}")
                
                if found > 0:
                    self._connected = True
                    logger.info(f"Connected to CSV source: {found}/{len(self.files)} files found")
                    return True
                return False
            else:
                # Single file mode
                if os.path.exists(self.base_path):
                    self._connected = True
                    logger.info(f"Connected to CSV file: {self.base_path}")
                    return True
                elif os.path.isdir(os.path.dirname(self.base_path)):
                    # Check if directory exists
                    csv_files = [f for f in os.listdir(os.path.dirname(self.base_path)) 
                                 if f.endswith('.csv')]
                    if csv_files:
                        self._connected = True
                        return True
                
                logger.warning(f"CSV path not found: {self.base_path}")
                return False
        except Exception as e:
            logger.error(f"CSV connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        self._connected = False
        self._cached_schemas.clear()
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        """Get list of available CSV files"""
        if self.files:
            return list(self.files.keys())
        elif os.path.isdir(self.base_path):
            return [f[:-4] for f in os.listdir(self.base_path) if f.endswith('.csv')]
        elif os.path.isfile(self.base_path):
            return [Path(self.base_path).stem]
        else:
            # Try parent directory
            parent = os.path.dirname(self.base_path)
            if os.path.isdir(parent):
                return [f[:-4] for f in os.listdir(parent) if f.endswith('.csv')]
            return []
    
    def get_schema(self) -> Dict[str, Any]:
        """Get schema for all CSV files"""
        schemas = {}
        for table in self.get_tables():
            try:
                df = self._load_table(table, nrows=5)
                schemas[table] = {
                    "columns": list(df.columns),
                    "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                    "row_count": "unknown",  # Would need full load
                    "sample": df.head(3).to_dict('records')
                }
            except Exception as e:
                schemas[table] = {"error": str(e)}
        return schemas
    
    def _get_file_path(self, table: str) -> str:
        """Get file path for a table"""
        if self.files and table in self.files:
            return os.path.join(self.base_path, self.files[table])
        elif os.path.isdir(self.base_path):
            # Check for exact match first
            csv_path = os.path.join(self.base_path, f"{table}.csv")
            if os.path.exists(csv_path):
                return csv_path
            # Check for dataset suffix
            csv_path = os.path.join(self.base_path, f"{table}_dataset.csv")
            if os.path.exists(csv_path):
                return csv_path
            # Try any CSV containing the table name
            for f in os.listdir(self.base_path):
                if f.endswith('.csv') and table.lower() in f.lower():
                    return os.path.join(self.base_path, f)
            return os.path.join(self.base_path, f"{table}.csv")
        else:
            return self.base_path
    
    def _load_table(self, table: str, nrows: Optional[int] = None) -> pd.DataFrame:
        """Load a table as DataFrame"""
        path = self._get_file_path(table)
        logger.debug(f"Loading CSV: {path}")
        
        if not os.path.exists(path):
            raise FileNotFoundError(f"CSV file not found: {path}")
        
        return pd.read_csv(
            path, 
            encoding=self.encoding, 
            delimiter=self.delimiter,
            nrows=nrows
        )
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        """
        Execute a query on CSV data.
        
        Supported query_params:
        - table: Table name to query
        - columns: List of columns to select
        - filters: Dict of column -> value filters
        - limit: Max rows to return
        - groupby: Columns to group by
        - agg: Aggregation functions
        """
        tables = self.get_tables()
        table = query_params.get('table', tables[0] if tables else None)
        if not table:
            raise ValueError("No table specified and no default available")
        
        # Load data
        limit = query_params.get('limit')
        df = self._load_table(table, nrows=limit if not query_params.get('groupby') else None)
        
        # Select columns
        columns = query_params.get('columns')
        if columns:
            df = df[[c for c in columns if c in df.columns]]
        
        # Apply filters
        filters = query_params.get('filters', {})
        for col, value in filters.items():
            if col in df.columns:
                if isinstance(value, list):
                    df = df[df[col].isin(value)]
                else:
                    df = df[df[col] == value]
        
        # Group by
        groupby = query_params.get('groupby')
        agg = query_params.get('agg', {})
        if groupby:
            if agg:
                df = df.groupby(groupby).agg(agg).reset_index()
            else:
                df = df.groupby(groupby).size().reset_index(name='count')
        
        # Apply limit if not already applied
        if limit and not query_params.get('groupby'):
            df = df.head(limit)
        
        return df


class ParquetConnector(DataConnector):
    """Connector for Parquet file sources"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        # FIXED: Resolve path to absolute
        raw_path = params.get('path', '')
        self.path = resolve_path(raw_path)
        self._connected = False
        self._data = None
    
    def connect(self) -> bool:
        try:
            if os.path.exists(self.path):
                self._connected = True
                logger.info(f"Connected to Parquet: {self.path}")
                return True
            logger.warning(f"Parquet path not found: {self.path}")
            return False
        except Exception as e:
            logger.error(f"Parquet connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        self._connected = False
        self._data = None
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        if os.path.isdir(self.path):
            # Partitioned parquet
            return ['data']  # Treat as single table
        return [Path(self.path).stem]
    
    def get_schema(self) -> Dict[str, Any]:
        try:
            if os.path.isdir(self.path):
                df = pd.read_parquet(self.path, columns=None)
            else:
                df = pd.read_parquet(self.path)
            
            return {
                "columns": list(df.columns),
                "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                "row_count": len(df),
                "sample": df.head(3).to_dict('records')
            }
        except Exception as e:
            return {"error": str(e)}
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        columns = query_params.get('columns')
        limit = query_params.get('limit')
        
        # Read parquet
        if os.path.isdir(self.path):
            df = pd.read_parquet(self.path, columns=columns)
        else:
            df = pd.read_parquet(self.path, columns=columns)
        
        # Apply limit
        if limit:
            df = df.head(limit)
        
        return df


class ExcelConnector(DataConnector):
    """Connector for Excel file sources"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        # FIXED: Resolve path to absolute
        raw_path = params.get('path', '')
        self.path = resolve_path(raw_path)
        self.sheet_name = params.get('sheet_name', None)  # None = all sheets
        self._connected = False
    
    def connect(self) -> bool:
        try:
            if os.path.exists(self.path):
                self._connected = True
                logger.info(f"Connected to Excel: {self.path}")
                return True
            logger.warning(f"Excel path not found: {self.path}")
            return False
        except Exception as e:
            logger.error(f"Excel connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        self._connected = False
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        try:
            xl = pd.ExcelFile(self.path)
            return xl.sheet_names
        except:
            return []
    
    def get_schema(self) -> Dict[str, Any]:
        schemas = {}
        for sheet in self.get_tables():
            try:
                df = pd.read_excel(self.path, sheet_name=sheet, nrows=5)
                schemas[sheet] = {
                    "columns": list(df.columns),
                    "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                    "sample": df.head(3).to_dict('records')
                }
            except Exception as e:
                schemas[sheet] = {"error": str(e)}
        return schemas
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        sheet = query_params.get('table') or query_params.get('sheet') or self.sheet_name or 0
        limit = query_params.get('limit')
        
        df = pd.read_excel(self.path, sheet_name=sheet, nrows=limit)
        
        columns = query_params.get('columns')
        if columns:
            df = df[[c for c in columns if c in df.columns]]
        
        return df


class XMLConnector(DataConnector):
    """Connector for XML file sources"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        # FIXED: Resolve path to absolute
        raw_path = params.get('path', '')
        self.path = resolve_path(raw_path)
        self.xpath = params.get('xpath', None)
        self._connected = False
    
    def connect(self) -> bool:
        try:
            if os.path.exists(self.path):
                self._connected = True
                return True
            return False
        except Exception as e:
            logger.error(f"XML connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        self._connected = False
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        return [Path(self.path).stem]
    
    def get_schema(self) -> Dict[str, Any]:
        try:
            df = pd.read_xml(self.path)
            return {
                "columns": list(df.columns),
                "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                "row_count": len(df),
                "sample": df.head(3).to_dict('records')
            }
        except Exception as e:
            return {"error": str(e)}
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        xpath = query_params.get('xpath') or self.xpath
        df = pd.read_xml(self.path, xpath=xpath) if xpath else pd.read_xml(self.path)
        
        columns = query_params.get('columns')
        if columns:
            df = df[[c for c in columns if c in df.columns]]
        
        limit = query_params.get('limit')
        if limit:
            df = df.head(limit)
        
        return df


class PostgreSQLConnector(DataConnector):
    """Connector for PostgreSQL database"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        self.host = params.get('host', 'localhost')
        self.port = params.get('port', 5432)
        self.database = params.get('database', '')
        self.username = params.get('username', '')
        self.password = params.get('password', '')
        self.tables = params.get('tables', [])
        self._engine = None
        self._connected = False
        
        # Resolve environment variables
        self.host = self._resolve_env(self.host)
        self.port = self._resolve_env(str(self.port))
        self.database = self._resolve_env(self.database)
        self.username = self._resolve_env(self.username)
        self.password = self._resolve_env(self.password)
    
    def _resolve_env(self, value: str) -> str:
        """Resolve ${VAR} to environment variable"""
        if isinstance(value, str) and value.startswith('${') and value.endswith('}'):
            var_name = value[2:-1]
            return os.environ.get(var_name, value)
        return value
    
    def connect(self) -> bool:
        try:
            from sqlalchemy import create_engine
            
            # Check if we have real credentials (not unresolved env vars)
            if self.host.startswith('${'):
                logger.warning("PostgreSQL credentials not configured")
                return False
            
            url = f"postgresql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
            self._engine = create_engine(url)
            
            # Test connection
            with self._engine.connect() as conn:
                conn.execute("SELECT 1")
            
            self._connected = True
            logger.info(f"Connected to PostgreSQL: {self.database}@{self.host}")
            return True
        except ImportError:
            logger.error("sqlalchemy not installed")
            return False
        except Exception as e:
            logger.error(f"PostgreSQL connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        if self._engine:
            self._engine.dispose()
        self._connected = False
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        if self.tables:
            return self.tables
        if not self._engine:
            return []
        try:
            from sqlalchemy import inspect
            inspector = inspect(self._engine)
            return inspector.get_table_names()
        except:
            return []
    
    def get_schema(self) -> Dict[str, Any]:
        if not self._engine:
            return {}
        
        schemas = {}
        try:
            from sqlalchemy import inspect
            inspector = inspect(self._engine)
            
            for table in self.get_tables():
                columns = inspector.get_columns(table)
                schemas[table] = {
                    "columns": [c['name'] for c in columns],
                    "dtypes": {c['name']: str(c['type']) for c in columns}
                }
        except Exception as e:
            logger.error(f"Schema retrieval error: {e}")
        
        return schemas
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        if not self._engine:
            raise ConnectionError("Not connected to database")
        
        if 'sql' in query_params:
            return pd.read_sql(query_params['sql'], self._engine)
        
        table = query_params.get('table')
        if not table:
            raise ValueError("No table specified")
        
        sql = f"SELECT * FROM {table}"
        limit = query_params.get('limit')
        if limit:
            sql += f" LIMIT {limit}"
        
        return pd.read_sql(sql, self._engine)


class JSONConnector(DataConnector):
    """Connector for JSON file sources"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        # FIXED: Resolve path to absolute
        raw_path = params.get('path', '')
        self.path = resolve_path(raw_path)
        self.orient = params.get('orient', 'records')
        self._connected = False
        self._data = None
    
    def connect(self) -> bool:
        try:
            if os.path.exists(self.path):
                self._connected = True
                return True
            return False
        except Exception as e:
            logger.error(f"JSON connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        self._connected = False
        self._data = None
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        return [Path(self.path).stem]
    
    def get_schema(self) -> Dict[str, Any]:
        try:
            df = pd.read_json(self.path, orient=self.orient, lines=self.path.endswith('.jsonl'))
            return {
                "columns": list(df.columns),
                "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()},
                "row_count": len(df),
                "sample": df.head(3).to_dict('records')
            }
        except Exception as e:
            return {"error": str(e)}
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        df = pd.read_json(self.path, orient=self.orient, lines=self.path.endswith('.jsonl'))
        
        columns = query_params.get('columns')
        if columns:
            df = df[[c for c in columns if c in df.columns]]
        
        limit = query_params.get('limit')
        if limit:
            df = df.head(limit)
        
        return df


class MySQLConnector(DataConnector):
    """Connector for MySQL database"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        self.host = params.get('host', 'localhost')
        self.port = params.get('port', 3306)
        self.database = params.get('database', '')
        self.username = params.get('username', '')
        self.password = params.get('password', '')
        self._engine = None
        self._connected = False
    
    def connect(self) -> bool:
        try:
            from sqlalchemy import create_engine
            url = f"mysql+pymysql://{self.username}:{self.password}@{self.host}:{self.port}/{self.database}"
            self._engine = create_engine(url)
            self._connected = True
            return True
        except Exception as e:
            logger.error(f"MySQL connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        if self._engine:
            self._engine.dispose()
        self._connected = False
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        if not self._engine:
            return []
        try:
            from sqlalchemy import inspect
            inspector = inspect(self._engine)
            return inspector.get_table_names()
        except:
            return []
    
    def get_schema(self) -> Dict[str, Any]:
        # Similar to PostgreSQL
        return {}
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        if not self._engine:
            raise ConnectionError("Not connected to database")
        
        if 'sql' in query_params:
            return pd.read_sql(query_params['sql'], self._engine)
        
        table = query_params.get('table')
        if table:
            return pd.read_sql(f"SELECT * FROM {table}", self._engine)
        
        return pd.DataFrame()


class SQLiteConnector(DataConnector):
    """Connector for SQLite database"""
    
    def __init__(self, params: Dict[str, Any]):
        self.params = params
        # FIXED: Resolve path to absolute
        raw_path = params.get('path', params.get('database', ''))
        self.path = resolve_path(raw_path)
        self._engine = None
        self._connected = False
    
    def connect(self) -> bool:
        try:
            from sqlalchemy import create_engine
            self._engine = create_engine(f"sqlite:///{self.path}")
            self._connected = True
            return True
        except Exception as e:
            logger.error(f"SQLite connect error: {e}")
            return False
    
    def disconnect(self) -> bool:
        if self._engine:
            self._engine.dispose()
        self._connected = False
        return True
    
    def is_connected(self) -> bool:
        return self._connected
    
    def get_tables(self) -> List[str]:
        if not self._engine:
            return []
        try:
            from sqlalchemy import inspect
            inspector = inspect(self._engine)
            return inspector.get_table_names()
        except:
            return []
    
    def get_schema(self) -> Dict[str, Any]:
        return {}
    
    def query(self, query_params: Dict[str, Any]) -> pd.DataFrame:
        if not self._engine:
            raise ConnectionError("Not connected to database")
        
        if 'sql' in query_params:
            return pd.read_sql(query_params['sql'], self._engine)
        
        table = query_params.get('table')
        if table:
            return pd.read_sql(f"SELECT * FROM {table}", self._engine)
        
        return pd.DataFrame()


class ConnectorFactory:
    """
    Factory for creating data connectors.
    
    Responsibilities:
    - Create appropriate connector based on source type
    - Manage connector lifecycle
    - Cache active connections
    """
    
    def __init__(self, registry: Optional[SourceRegistry] = None):
        self.registry = registry or get_registry()
        self._active_connectors: Dict[str, DataConnector] = {}
        
        # Register connector classes
        self._connector_classes = {
            SourceType.CSV: CSVConnector,
            SourceType.PARQUET: ParquetConnector,
            SourceType.EXCEL: ExcelConnector,
            SourceType.JSON: JSONConnector,
            SourceType.XML: XMLConnector,
            SourceType.POSTGRESQL: PostgreSQLConnector,
            SourceType.MYSQL: MySQLConnector,
            SourceType.SQLITE: SQLiteConnector,
        }
        
        logger.info(f"ConnectorFactory initialized with {len(self._connector_classes)} connector types")
    
    def create(
        self, 
        source_name: str,
        auto_connect: bool = True
    ) -> Optional[DataConnector]:
        """
        Create a connector for a registered source.
        
        Args:
            source_name: Name of the registered source
            auto_connect: Whether to automatically connect
            
        Returns:
            DataConnector instance or None if failed
        """
        # Check cache first
        if source_name in self._active_connectors:
            connector = self._active_connectors[source_name]
            if connector.is_connected():
                return connector
        
        # Get source info from registry
        source_info = self.registry.get(source_name)
        if not source_info:
            logger.error(f"Source not found: {source_name}")
            return None
        
        # Get connection params
        params = source_info.config.connection_params.copy()
        if not params:
            return None
        
        # Create connector
        connector = self.create_from_type(
            source_info.config.source_type,
            params
        )
        
        if connector and auto_connect:
            if connector.connect():
                self.registry.update_status(source_name, SourceStatus.CONNECTED)
                self._active_connectors[source_name] = connector
            else:
                self.registry.update_status(
                    source_name, 
                    SourceStatus.ERROR,
                    "Failed to connect"
                )
        
        return connector
    
    def create_from_type(
        self, 
        source_type: SourceType, 
        params: Dict[str, Any]
    ) -> Optional[DataConnector]:
        """Create connector directly from type and params"""
        connector_class = self._connector_classes.get(source_type)
        if not connector_class:
            logger.error(f"No connector available for type: {source_type}")
            return None
        
        return connector_class(params)
    
    def get_active_connector(self, source_name: str) -> Optional[DataConnector]:
        """Get an active connector by name"""
        return self._active_connectors.get(source_name)
    
    def disconnect_all(self):
        """Disconnect all active connectors"""
        for name, connector in self._active_connectors.items():
            try:
                connector.disconnect()
                self.registry.update_status(name, SourceStatus.DISCONNECTED)
            except Exception as e:
                logger.error(f"Error disconnecting {name}: {e}")
        self._active_connectors.clear()
    
    def get_schema(self, source_name: str) -> Dict[str, Any]:
        """Get schema for a source"""
        connector = self.create(source_name)
        if not connector:
            return {"error": f"Source '{source_name}' not found"}
        
        schema = connector.get_schema()
        
        # Cache in registry
        self.registry.update_schema(source_name, schema)
        
        return schema
    
    def query_source(
        self, 
        source_name: str, 
        query_params: Dict[str, Any]
    ) -> pd.DataFrame:
        """Execute query on a source"""
        connector = self.create(source_name)
        if not connector:
            raise ValueError(f"Source '{source_name}' not found")
        
        return connector.query(query_params)


# Singleton factory instance
_factory_instance: Optional[ConnectorFactory] = None


def get_factory() -> ConnectorFactory:
    """Get or create the singleton factory instance"""
    global _factory_instance
    if _factory_instance is None:
        _factory_instance = ConnectorFactory()
    return _factory_instance


def reset_factory():
    """Reset the singleton factory instance"""
    global _factory_instance
    if _factory_instance:
        _factory_instance.disconnect_all()
    _factory_instance = None