"""
Dynamic Source Registry

Purpose: Allow dynamic registration and management of data sources
- Register new sources at runtime
- Support multiple source types (CSV, SQL, Parquet, Excel, API)
- Provide unified interface for all sources
- Enable hot-reload without server restart

Note: This module is standalone and does not require imports from other
mcp_server modules. It can be used independently.

Author: MCP Analytics Server
Version: 2.4
"""

import os
import json
import hashlib
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class SourceType(Enum):
    """Supported data source types"""
    CSV = "csv"
    PARQUET = "parquet"
    EXCEL = "excel"
    JSON = "json"
    XML = "xml"
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    API = "api"
    CUSTOM = "custom"


class SourceStatus(Enum):
    """Source connection status"""
    REGISTERED = "registered"
    CONNECTED = "connected"
    DISCONNECTED = "disconnected"
    ERROR = "error"
    VALIDATING = "validating"


@dataclass
class SourceConfig:
    """Configuration for a data source"""
    name: str
    source_type: SourceType
    connection_params: Dict[str, Any]
    description: str = ""
    tags: List[str] = field(default_factory=list)
    schema_info: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        result = asdict(self)
        result['source_type'] = self.source_type.value
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SourceConfig':
        """Create from dictionary"""
        data = data.copy()
        data['source_type'] = SourceType(data['source_type'])
        return cls(**data)


@dataclass
class SourceInfo:
    """Runtime information about a registered source"""
    config: SourceConfig
    status: SourceStatus = SourceStatus.REGISTERED
    last_accessed: Optional[str] = None
    access_count: int = 0
    error_message: Optional[str] = None
    cached_schema: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "config": self.config.to_dict(),
            "status": self.status.value,
            "last_accessed": self.last_accessed,
            "access_count": self.access_count,
            "error_message": self.error_message,
            "cached_schema": self.cached_schema
        }


class SourceRegistry:
    """
    Central registry for all data sources.
    
    Features:
    - Dynamic source registration
    - Persistent storage (JSON file)
    - Source validation
    - Schema caching
    - Access tracking
    """
    
    def __init__(self, storage_path: Optional[str] = None):
        """
        Initialize the source registry.
        
        Args:
            storage_path: Path to store registry data (JSON file)
        """
        self.sources: Dict[str, SourceInfo] = {}
        self.storage_path = storage_path or self._get_default_storage_path()
        self._load_from_storage()
        
        # Register built-in sources if not already present
        self._register_builtin_sources()
        
        logger.info(f"SourceRegistry initialized with {len(self.sources)} sources")
    
    def _get_default_storage_path(self) -> str:
        """Get default storage path"""
        # Try to find project root
        current = Path(__file__).parent
        while current != current.parent:
            if (current / "data").exists():
                return str(current / "data" / "artifacts" / "mcp" / "source_registry.json")
            current = current.parent
        
        # Fallback to current directory
        return "source_registry.json"
    
    def _load_from_storage(self):
        """Load registry from persistent storage"""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    for name, info_dict in data.get('sources', {}).items():
                        config = SourceConfig.from_dict(info_dict['config'])
                        self.sources[name] = SourceInfo(
                            config=config,
                            status=SourceStatus(info_dict.get('status', 'registered')),
                            last_accessed=info_dict.get('last_accessed'),
                            access_count=info_dict.get('access_count', 0),
                            error_message=info_dict.get('error_message'),
                            cached_schema=info_dict.get('cached_schema')
                        )
                logger.info(f"Loaded {len(self.sources)} sources from storage")
            except Exception as e:
                logger.warning(f"Failed to load registry from storage: {e}")
    
    def _save_to_storage(self):
        """Save registry to persistent storage"""
        try:
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
            data = {
                'version': '2.4',
                'updated_at': datetime.now().isoformat(),
                'sources': {
                    name: info.to_dict() 
                    for name, info in self.sources.items()
                }
            }
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.debug(f"Saved {len(self.sources)} sources to storage")
        except Exception as e:
            logger.error(f"Failed to save registry: {e}")
    
    def _register_builtin_sources(self):
        """Register built-in default sources"""
        # Only register if not already present
        builtin_sources = [
            SourceConfig(
                name="olist",
                source_type=SourceType.CSV,
                connection_params={
                    "base_path": "data/Brazilian_E-Commerce_Public_Dataset",
                    "files": {
                        "orders": "olist_orders_dataset.csv",
                        "order_items": "olist_order_items_dataset.csv",
                        "products": "olist_products_dataset.csv",
                        "customers": "olist_customers_dataset.csv",
                        "sellers": "olist_sellers_dataset.csv",
                        "payments": "olist_order_payments_dataset.csv",
                        "reviews": "olist_order_reviews_dataset.csv",
                        "geolocation": "olist_geolocation_dataset.csv",
                        "category_translation": "product_category_name_translation.csv"
                    },
                    "encoding": "utf-8"
                },
                description="Brazilian E-Commerce Public Dataset (Olist)",
                tags=["ecommerce", "brazil", "csv", "builtin"]
            ),
            SourceConfig(
                name="retail",
                source_type=SourceType.POSTGRESQL,
                connection_params={
                    "host": "${RETAIL_DB_HOST}",
                    "port": "${RETAIL_DB_PORT}",
                    "database": "${RETAIL_DB_NAME}",
                    "username": "${RETAIL_DB_USER}",
                    "password": "${RETAIL_DB_PASSWORD}",
                    "tables": ["products", "orders", "users", "reviews"]
                },
                description="Retail Analytics PostgreSQL Database",
                tags=["retail", "postgresql", "sql", "builtin"]
            )
        ]
        
        for config in builtin_sources:
            if config.name not in self.sources:
                self.sources[config.name] = SourceInfo(config=config)
                logger.info(f"Registered built-in source: {config.name}")
        
        self._save_to_storage()
    
    def register(
        self,
        name: str,
        source_type: Union[str, SourceType],
        connection_params: Dict[str, Any],
        description: str = "",
        tags: Optional[List[str]] = None,
        overwrite: bool = False
    ) -> Dict[str, Any]:
        """
        Register a new data source.
        
        Args:
            name: Unique name for the source
            source_type: Type of source (csv, postgresql, etc.)
            connection_params: Connection parameters specific to source type
            description: Human-readable description
            tags: Tags for categorization
            overwrite: Whether to overwrite existing source
            
        Returns:
            Registration result with status and details
        """
        # Validate name
        if not name or not name.strip():
            return {
                "success": False,
                "error": "Source name cannot be empty"
            }
        
        name = name.strip().lower()
        
        # Check if exists
        if name in self.sources and not overwrite:
            return {
                "success": False,
                "error": f"Source '{name}' already exists. Use overwrite=True to replace."
            }
        
        # Parse source type
        if isinstance(source_type, str):
            try:
                source_type = SourceType(source_type.lower())
            except ValueError:
                valid_types = [t.value for t in SourceType]
                return {
                    "success": False,
                    "error": f"Invalid source type '{source_type}'. Valid types: {valid_types}"
                }
        
        # Validate connection params
        validation_result = self._validate_connection_params(source_type, connection_params)
        if not validation_result['valid']:
            return {
                "success": False,
                "error": validation_result['error']
            }
        
        # Create config
        config = SourceConfig(
            name=name,
            source_type=source_type,
            connection_params=connection_params,
            description=description,
            tags=tags or []
        )
        
        # Register
        is_update = name in self.sources
        self.sources[name] = SourceInfo(config=config)
        self._save_to_storage()
        
        action = "updated" if is_update else "registered"
        logger.info(f"Source '{name}' {action} successfully")
        
        return {
            "success": True,
            "message": f"Source '{name}' {action} successfully",
            "source": {
                "name": name,
                "type": source_type.value,
                "description": description,
                "tags": tags or []
            }
        }
    
    def _validate_connection_params(
        self, 
        source_type: SourceType, 
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Validate connection parameters based on source type"""
        
        required_params = {
            SourceType.CSV: ["path"],
            SourceType.PARQUET: ["path"],
            SourceType.EXCEL: ["path"],
            SourceType.JSON: ["path"],
            SourceType.XML: ["path"],
            SourceType.POSTGRESQL: ["host", "database"],
            SourceType.MYSQL: ["host", "database"],
            SourceType.SQLITE: ["path"],
            SourceType.API: ["url"],
            SourceType.CUSTOM: []
        }
        
        # Special case: CSV can have base_path instead of path
        if source_type == SourceType.CSV:
            if "base_path" in params or "path" in params:
                return {"valid": True}
        
        required = required_params.get(source_type, [])
        missing = [p for p in required if p not in params]
        
        if missing:
            return {
                "valid": False,
                "error": f"Missing required parameters for {source_type.value}: {missing}"
            }
        
        return {"valid": True}
    
    def unregister(self, name: str) -> Dict[str, Any]:
        """
        Unregister a data source.
        
        Args:
            name: Name of source to remove
            
        Returns:
            Result with status
        """
        name = name.strip().lower()
        
        if name not in self.sources:
            return {
                "success": False,
                "error": f"Source '{name}' not found"
            }
        
        # Check if builtin
        if "builtin" in self.sources[name].config.tags:
            return {
                "success": False,
                "error": f"Cannot unregister built-in source '{name}'"
            }
        
        del self.sources[name]
        self._save_to_storage()
        
        logger.info(f"Source '{name}' unregistered")
        
        return {
            "success": True,
            "message": f"Source '{name}' unregistered successfully"
        }
    
    def get(self, name: str) -> Optional[SourceInfo]:
        """Get source info by name"""
        return self.sources.get(name.strip().lower())
    
    def list_sources(
        self, 
        source_type: Optional[str] = None,
        tags: Optional[List[str]] = None,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        List all registered sources with optional filtering.
        
        Args:
            source_type: Filter by source type
            tags: Filter by tags (any match)
            status: Filter by status
            
        Returns:
            List of source information
        """
        results = []
        
        for name, info in self.sources.items():
            # Apply filters
            if source_type and info.config.source_type.value != source_type:
                continue
            if tags and not any(t in info.config.tags for t in tags):
                continue
            if status and info.status.value != status:
                continue
            
            results.append({
                "name": name,
                "type": info.config.source_type.value,
                "description": info.config.description,
                "status": info.status.value,
                "tags": info.config.tags,
                "access_count": info.access_count,
                "last_accessed": info.last_accessed
            })
        
        return results
    
    def get_connection_params(self, name: str) -> Optional[Dict[str, Any]]:
        """Get connection parameters for a source"""
        info = self.get(name)
        if not info:
            return None
        
        # Resolve environment variables
        params = info.config.connection_params.copy()
        params = self._resolve_env_vars(params)
        
        # Update access tracking
        info.last_accessed = datetime.now().isoformat()
        info.access_count += 1
        self._save_to_storage()
        
        return params
    
    def _resolve_env_vars(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """Resolve environment variables in parameters"""
        resolved = {}
        for key, value in params.items():
            if isinstance(value, str) and value.startswith("${") and value.endswith("}"):
                env_var = value[2:-1]
                resolved[key] = os.environ.get(env_var, value)
            elif isinstance(value, dict):
                resolved[key] = self._resolve_env_vars(value)
            else:
                resolved[key] = value
        return resolved
    
    def update_schema(self, name: str, schema: Dict[str, Any]) -> bool:
        """Update cached schema for a source"""
        info = self.get(name)
        if not info:
            return False
        
        info.cached_schema = schema
        info.config.schema_info = schema
        info.config.updated_at = datetime.now().isoformat()
        self._save_to_storage()
        
        return True
    
    def update_status(
        self, 
        name: str, 
        status: SourceStatus,
        error_message: Optional[str] = None
    ) -> bool:
        """Update source status"""
        info = self.get(name)
        if not info:
            return False
        
        info.status = status
        info.error_message = error_message
        self._save_to_storage()
        
        return True
    
    def get_sources_by_type(self, source_type: Union[str, SourceType]) -> List[str]:
        """Get list of source names by type"""
        if isinstance(source_type, str):
            source_type = SourceType(source_type.lower())
        
        return [
            name for name, info in self.sources.items()
            if info.config.source_type == source_type
        ]
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of all registered sources"""
        type_counts = {}
        status_counts = {}
        
        for info in self.sources.values():
            type_name = info.config.source_type.value
            type_counts[type_name] = type_counts.get(type_name, 0) + 1
            
            status_name = info.status.value
            status_counts[status_name] = status_counts.get(status_name, 0) + 1
        
        return {
            "total_sources": len(self.sources),
            "by_type": type_counts,
            "by_status": status_counts,
            "source_names": list(self.sources.keys())
        }


# Singleton instance
_registry_instance: Optional[SourceRegistry] = None


def get_registry(storage_path: Optional[str] = None) -> SourceRegistry:
    """Get or create the singleton registry instance"""
    global _registry_instance
    if _registry_instance is None:
        _registry_instance = SourceRegistry(storage_path)
    return _registry_instance


def reset_registry():
    """Reset the singleton instance (for testing)"""
    global _registry_instance
    _registry_instance = None