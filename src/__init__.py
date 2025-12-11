"""
Dynamic Source Registration Module

This module provides dynamic data source registration capabilities
for the MCP Analytics Server.

Components:
- SourceRegistry: Central registry for all data sources
- ConnectorFactory: Factory for creating data connectors
- EnhancedMultiSourceCoordinator: Coordinate queries across sources

Usage:
    from source_registry import get_registry
    from source_connectors import get_factory
    from multi_source_enhanced import get_coordinator
    
    registry = get_registry()
    factory = get_factory()
    coordinator = get_coordinator()
    
    # Register a new source
    registry.register(
        name="my_data",
        source_type="csv",
        connection_params={"path": "data/my_file.csv"}
    )
    
    # Query across sources
    result = coordinator.query_revenue_by_category(sources=["olist", "my_data"])
"""

# Flexible imports - support both relative and absolute
try:
    from .source_registry import (
        SourceRegistry,
        SourceType,
        SourceStatus,
        SourceConfig,
        SourceInfo,
        get_registry,
        reset_registry
    )
except ImportError:
    from source_registry import (
        SourceRegistry,
        SourceType,
        SourceStatus,
        SourceConfig,
        SourceInfo,
        get_registry,
        reset_registry
    )

try:
    from .source_connectors import (
        DataConnector,
        CSVConnector,
        ParquetConnector,
        ExcelConnector,
        PostgreSQLConnector,
        SQLiteConnector,
        JSONConnector,
        ConnectorFactory,
        get_factory
    )
except ImportError:
    from source_connectors import (
        DataConnector,
        CSVConnector,
        ParquetConnector,
        ExcelConnector,
        PostgreSQLConnector,
        SQLiteConnector,
        JSONConnector,
        ConnectorFactory,
        get_factory
    )

try:
    from .multi_source_enhanced import (
        QueryResult,
        MultiSourceResult,
        EnhancedMultiSourceCoordinator,
        get_coordinator
    )
except ImportError:
    from multi_source_enhanced import (
        QueryResult,
        MultiSourceResult,
        EnhancedMultiSourceCoordinator,
        get_coordinator
    )

__all__ = [
    # Registry
    'SourceRegistry',
    'SourceType',
    'SourceStatus',
    'SourceConfig',
    'SourceInfo',
    'get_registry',
    'reset_registry',
    
    # Connectors
    'DataConnector',
    'CSVConnector',
    'ParquetConnector',
    'ExcelConnector',
    'PostgreSQLConnector',
    'SQLiteConnector',
    'JSONConnector',
    'ConnectorFactory',
    'get_factory',
    
    # Coordinator
    'QueryResult',
    'MultiSourceResult',
    'EnhancedMultiSourceCoordinator',
    'get_coordinator'
]

__version__ = '2.4'