"""
Data Loaders Module
===================
Pluggable data format loaders for MCP Analytics Server.

Supported Formats:
- CSV (.csv, .tsv, .txt)
- Excel (.xlsx, .xls, .xlsm, .xlsb)
- JSON (.json, .jsonl, .ndjson)
- XML (.xml)
- Parquet (.parquet, .pq, .parq)

Usage:
    from src.mcp_server.data_loaders import load_data, LoaderFactory
    
    # Simple loading with auto-detection
    result = load_data("data.xlsx")
    if result.success:
        df = result.dataframe
        schema = result.schema
    
    # Using factory for more control
    factory = LoaderFactory()
    result = factory.load("data.json", lines=True)
    
    # Load specific format
    from src.mcp_server.data_loaders import ExcelLoader
    loader = ExcelLoader()
    result = loader.load("data.xlsx", sheet_name="Sales")

Architecture:
    BaseDataLoader (abstract)
    ├── CSVLoader
    ├── ExcelLoader
    ├── JSONLoader
    ├── XMLLoader
    └── ParquetLoader
    
    LoaderFactory
    └── Auto-detect and route to appropriate loader
"""

from .base import BaseDataLoader, LoadResult, SchemaInfo
from .csv_loader import CSVLoader
from .excel_loader import ExcelLoader
from .json_loader import JSONLoader
from .xml_loader import XMLLoader
from .parquet_loader import ParquetLoader
from .sql_loader import SQLFileLoader
from .loader_factory import (
    LoaderFactory,
    load_data,
    detect_format,
    get_supported_formats,
    get_factory,
    LOADER_REGISTRY,
    EXTENSION_MAP
)

__all__ = [
    # Base classes
    "BaseDataLoader",
    "LoadResult",
    "SchemaInfo",
    
    # Loaders
    "CSVLoader",
    "ExcelLoader",
    "JSONLoader",
    "XMLLoader",
    "ParquetLoader",
    "SQLFileLoader",
    
    # Factory
    "LoaderFactory",
    "load_data",
    "detect_format",
    "get_supported_formats",
    "get_factory",
    
    # Registry
    "LOADER_REGISTRY",
    "EXTENSION_MAP",
]

# Version
__version__ = "1.0.0"