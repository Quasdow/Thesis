"""
Connector Factory
=================
Factory for creating and managing database connectors.

Provides:
- Auto-detection from DSN
- Connection pooling (future)
- Multi-database management
"""

import logging
from typing import Dict, Any, Optional, Type, List, Union
from pathlib import Path

from .base import (
    BaseDatabaseConnector,
    ConnectionConfig,
    DatabaseType,
    QueryMode,
    QueryResult,
    TableInfo,
    DatabaseInfo
)
from .dsn_parser import parse_dsn, detect_db_type_from_dsn, mask_password_in_dsn
from .postgresql_connector import PostgreSQLConnector
from .mysql_connector import MySQLConnector, MariaDBConnector
from .sqlite_connector import SQLiteConnector
from .sqlserver_connector import SQLServerConnector
from .oracle_connector import OracleConnector

logger = logging.getLogger(__name__)


# Registry of connectors by database type
CONNECTOR_REGISTRY: Dict[DatabaseType, Type[BaseDatabaseConnector]] = {
    DatabaseType.POSTGRESQL: PostgreSQLConnector,
    DatabaseType.MYSQL: MySQLConnector,
    DatabaseType.MARIADB: MariaDBConnector,
    DatabaseType.SQLITE: SQLiteConnector,
    DatabaseType.SQLSERVER: SQLServerConnector,
    DatabaseType.ORACLE: OracleConnector,
}


class ConnectorFactory:
    """
    Factory for creating and managing database connectors.
    
    Features:
    - Create connectors from DSN or config
    - Manage multiple connections
    - Connection caching
    - Auto-detection of database type
    """
    
    def __init__(self, default_mode: QueryMode = QueryMode.READ_ONLY):
        """
        Initialize factory.
        
        Args:
            default_mode: Default query mode for new connections
        """
        self.default_mode = default_mode
        self._connections: Dict[str, BaseDatabaseConnector] = {}
    
    def create_connector(
        self,
        dsn: Optional[str] = None,
        config: Optional[ConnectionConfig] = None,
        mode: Optional[QueryMode] = None,
        **kwargs
    ) -> BaseDatabaseConnector:
        """
        Create a database connector.
        
        Args:
            dsn: Database Source Name string
            config: Pre-built ConnectionConfig
            mode: Query mode override
            **kwargs: Additional connection options
            
        Returns:
            Database connector instance
            
        Raises:
            ValueError: If neither dsn nor config provided
        """
        if config is None:
            if dsn is None:
                raise ValueError("Either dsn or config must be provided")
            config = parse_dsn(dsn)
        
        # Override config with kwargs
        for key, value in kwargs.items():
            if hasattr(config, key):
                setattr(config, key, value)
        
        # Get connector class
        connector_class = CONNECTOR_REGISTRY.get(config.db_type)
        if connector_class is None:
            raise ValueError(f"No connector available for: {config.db_type}")
        
        # Create connector
        connector = connector_class(
            config=config,
            mode=mode or self.default_mode
        )
        
        logger.info(f"Created {config.db_type.value} connector: {config.get_display_dsn()}")
        
        return connector
    
    def get_or_create(
        self,
        name: str,
        dsn: Optional[str] = None,
        config: Optional[ConnectionConfig] = None,
        mode: Optional[QueryMode] = None
    ) -> BaseDatabaseConnector:
        """
        Get existing connector or create new one.
        
        Args:
            name: Connection name/alias
            dsn: Database Source Name
            config: Connection config
            mode: Query mode
            
        Returns:
            Database connector
        """
        if name in self._connections:
            connector = self._connections[name]
            if connector.is_connected():
                return connector
        
        connector = self.create_connector(dsn=dsn, config=config, mode=mode)
        self._connections[name] = connector
        
        return connector
    
    def connect(
        self,
        name: str,
        dsn: Optional[str] = None,
        config: Optional[ConnectionConfig] = None,
        mode: Optional[QueryMode] = None
    ) -> BaseDatabaseConnector:
        """
        Create connector and establish connection.
        
        Args:
            name: Connection name/alias
            dsn: Database Source Name
            config: Connection config
            mode: Query mode
            
        Returns:
            Connected database connector
        """
        connector = self.get_or_create(name, dsn, config, mode)
        
        if not connector.is_connected():
            connector.connect()
        
        return connector
    
    def disconnect(self, name: str) -> None:
        """
        Disconnect and remove a connection.
        
        Args:
            name: Connection name
        """
        if name in self._connections:
            connector = self._connections[name]
            if connector.is_connected():
                connector.disconnect()
            del self._connections[name]
            logger.info(f"Disconnected: {name}")
    
    def disconnect_all(self) -> None:
        """Disconnect all connections."""
        for name in list(self._connections.keys()):
            self.disconnect(name)
        logger.info("All connections closed")
    
    def list_connections(self) -> Dict[str, Dict[str, Any]]:
        """
        List all managed connections.
        
        Returns:
            Dict of connection info
        """
        connections = {}
        for name, connector in self._connections.items():
            connections[name] = {
                "db_type": connector.config.db_type.value,
                "host": connector.config.host,
                "database": connector.config.database,
                "connected": connector.is_connected(),
                "mode": connector.mode.value
            }
        return connections
    
    def execute_query(
        self,
        name: str,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        limit: int = 1000
    ) -> QueryResult:
        """
        Execute query on a named connection.
        
        Args:
            name: Connection name
            query: SQL query
            params: Query parameters
            limit: Row limit
            
        Returns:
            QueryResult
        """
        if name not in self._connections:
            return QueryResult(
                success=False,
                error=f"Connection not found: {name}",
                query=query
            )
        
        connector = self._connections[name]
        return connector.execute_query(query, params, limit)
    
    def get_tables(self, name: str, schema: Optional[str] = None) -> List[TableInfo]:
        """
        Get tables from a named connection.
        
        Args:
            name: Connection name
            schema: Schema filter
            
        Returns:
            List of TableInfo
        """
        if name not in self._connections:
            logger.error(f"Connection not found: {name}")
            return []
        
        return self._connections[name].get_tables(schema)
    
    def get_database_info(self, name: str) -> Optional[DatabaseInfo]:
        """
        Get database info from a named connection.
        
        Args:
            name: Connection name
            
        Returns:
            DatabaseInfo or None
        """
        if name not in self._connections:
            logger.error(f"Connection not found: {name}")
            return None
        
        return self._connections[name].get_database_info()
    
    @staticmethod
    def get_supported_databases() -> Dict[str, Dict[str, Any]]:
        """
        Get information about supported databases.
        
        Returns:
            Dict of database info
        """
        databases = {}
        for db_type, connector_class in CONNECTOR_REGISTRY.items():
            databases[db_type.value] = {
                "name": db_type.value,
                "default_port": connector_class.DEFAULT_PORT,
                "dsn_schemes": connector_class.DSN_SCHEMES,
                "connector_class": connector_class.__name__
            }
        return databases
    
    def test_connection(
        self,
        dsn: Optional[str] = None,
        config: Optional[ConnectionConfig] = None
    ) -> Dict[str, Any]:
        """
        Test a database connection without adding to pool.
        
        Args:
            dsn: Database Source Name
            config: Connection config
            
        Returns:
            Test result dict
        """
        try:
            connector = self.create_connector(dsn=dsn, config=config)
            success, message = connector.test_connection()
            
            result = {
                "success": success,
                "message": message,
                "db_type": connector.config.db_type.value,
                "host": connector.config.host,
                "database": connector.config.database
            }
            
            # Get version if successful
            if success:
                db_info = connector.get_database_info()
                result["version"] = db_info.version if db_info else "Unknown"
                result["table_count"] = len(db_info.tables) if db_info else 0
            
            connector.disconnect()
            return result
            
        except Exception as e:
            return {
                "success": False,
                "message": str(e),
                "db_type": detect_db_type_from_dsn(dsn).value if dsn else "unknown"
            }


# Global factory instance
_factory: Optional[ConnectorFactory] = None


def get_factory() -> ConnectorFactory:
    """Get the global connector factory."""
    global _factory
    if _factory is None:
        _factory = ConnectorFactory()
    return _factory


def create_connector(
    dsn: Optional[str] = None,
    config: Optional[ConnectionConfig] = None,
    mode: QueryMode = QueryMode.READ_ONLY
) -> BaseDatabaseConnector:
    """
    Convenience function to create a connector.
    
    Args:
        dsn: Database Source Name
        config: Connection config
        mode: Query mode
        
    Returns:
        Database connector
    """
    return get_factory().create_connector(dsn=dsn, config=config, mode=mode)


def connect(
    name: str,
    dsn: Optional[str] = None,
    config: Optional[ConnectionConfig] = None,
    mode: QueryMode = QueryMode.READ_ONLY
) -> BaseDatabaseConnector:
    """
    Convenience function to connect to a database.
    
    Args:
        name: Connection name
        dsn: Database Source Name
        config: Connection config
        mode: Query mode
        
    Returns:
        Connected database connector
    """
    return get_factory().connect(name, dsn, config, mode)


def test_connection(dsn: str) -> Dict[str, Any]:
    """
    Convenience function to test a connection.
    
    Args:
        dsn: Database Source Name
        
    Returns:
        Test result dict
    """
    return get_factory().test_connection(dsn=dsn)


def get_supported_databases() -> Dict[str, Dict[str, Any]]:
    """
    Get supported database types.
    
    Returns:
        Dict of database info
    """
    return ConnectorFactory.get_supported_databases()