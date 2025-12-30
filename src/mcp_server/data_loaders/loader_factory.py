"""
Loader Factory
==============
Factory for auto-detecting and loading various data formats.

Provides a unified interface for all data loaders.
"""

import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, Type, List

from .base import BaseDataLoader, LoadResult, SchemaInfo
from .csv_loader import CSVLoader
from .excel_loader import ExcelLoader
from .json_loader import JSONLoader
from .xml_loader import XMLLoader
from .parquet_loader import ParquetLoader

logger = logging.getLogger(__name__)


# Registry of all available loaders
LOADER_REGISTRY: Dict[str, Type[BaseDataLoader]] = {
    "csv": CSVLoader,
    "excel": ExcelLoader,
    "json": JSONLoader,
    "xml": XMLLoader,
    "parquet": ParquetLoader,
}

# Extension to loader mapping
EXTENSION_MAP: Dict[str, str] = {
    # CSV
    ".csv": "csv",
    ".tsv": "csv",
    ".txt": "csv",
    
    # Excel
    ".xlsx": "excel",
    ".xls": "excel",
    ".xlsm": "excel",
    ".xlsb": "excel",
    
    # JSON
    ".json": "json",
    ".jsonl": "json",
    ".ndjson": "json",
    
    # XML
    ".xml": "xml",
    ".xsd": "xml",
    
    # Parquet
    ".parquet": "parquet",
    ".pq": "parquet",
    ".parq": "parquet",
}


class LoaderFactory:
    """
    Factory for creating and managing data loaders.
    
    Features:
    - Auto-detect format from file extension
    - Unified loading interface
    - Batch loading support
    - Format-specific options
    """
    
    def __init__(self, default_options: Optional[Dict[str, Dict[str, Any]]] = None):
        """
        Initialize factory.
        
        Args:
            default_options: Default options per format type
                e.g., {"csv": {"encoding": "utf-8"}, "excel": {"sheet_name": 0}}
        """
        self.default_options = default_options or {}
        self._loader_cache: Dict[str, BaseDataLoader] = {}
    
    def get_loader(
        self,
        format_type: str,
        options: Optional[Dict[str, Any]] = None
    ) -> BaseDataLoader:
        """
        Get a loader instance for the specified format.
        
        Args:
            format_type: Format type (csv, excel, json, xml, parquet)
            options: Loader-specific options
            
        Returns:
            Loader instance
            
        Raises:
            ValueError: If format type is not supported
        """
        if format_type not in LOADER_REGISTRY:
            raise ValueError(
                f"Unsupported format: {format_type}. "
                f"Available: {list(LOADER_REGISTRY.keys())}"
            )
        
        # Merge default options with provided options
        merged_options = {
            **self.default_options.get(format_type, {}),
            **(options or {})
        }
        
        # Create new loader instance
        loader_class = LOADER_REGISTRY[format_type]
        return loader_class(options=merged_options)
    
    def detect_format(self, file_path: Union[str, Path]) -> str:
        """
        Detect format type from file extension.
        
        Args:
            file_path: Path to file
            
        Returns:
            Format type string
            
        Raises:
            ValueError: If format cannot be detected
        """
        path = Path(file_path)
        suffix = path.suffix.lower()
        
        # Handle double extensions (.json.gz)
        if len(path.suffixes) > 1:
            combined = ''.join(path.suffixes[-2:]).lower()
            if combined in ['.json.gz']:
                return "json"
        
        if suffix not in EXTENSION_MAP:
            raise ValueError(
                f"Unknown file extension: {suffix}. "
                f"Supported: {list(EXTENSION_MAP.keys())}"
            )
        
        return EXTENSION_MAP[suffix]
    
    def load(
        self,
        file_path: Union[str, Path],
        format_type: Optional[str] = None,
        **kwargs
    ) -> LoadResult:
        """
        Load data from file with auto-detection.
        
        Args:
            file_path: Path to data file
            format_type: Override format detection
            **kwargs: Format-specific options
            
        Returns:
            LoadResult with DataFrame and metadata
        """
        path = Path(file_path)
        
        # Validate file exists
        if not path.exists():
            return LoadResult(
                success=False,
                error=f"File not found: {path}"
            )
        
        # Detect format if not specified
        if format_type is None:
            try:
                format_type = self.detect_format(path)
            except ValueError as e:
                return LoadResult(
                    success=False,
                    error=str(e)
                )
        
        logger.info(f"Loading file: {path.name} (format: {format_type})")
        
        # Get loader and load
        try:
            loader = self.get_loader(format_type, kwargs)
            result = loader.load(path, **kwargs)

            # === SCHEMA GRAVITY HOOK (NEW) ===
            if result.success and result.schema:
                try:
                    from mcp_server.server import schema_gravity
                    if schema_gravity:
                        schema_gravity.register_schema(
                            schema=result.schema,
                            source=str(path)   # source ID = file path (ổn cho evaluation)
                        )
                except Exception as e:
                    logger.warning(f"[SchemaGravity] register failed: {e}")

            return result

        except Exception as e:
            logger.error(f"Load failed: {e}")
            return LoadResult(
                success=False,
                error=str(e)
            )
    
    def load_multiple(
        self,
        file_paths: List[Union[str, Path]],
        **kwargs
    ) -> Dict[str, LoadResult]:
        """
        Load multiple files.
        
        Args:
            file_paths: List of file paths
            **kwargs: Options passed to each loader
            
        Returns:
            Dict mapping file names to LoadResults
        """
        results = {}
        
        for file_path in file_paths:
            path = Path(file_path)
            results[path.name] = self.load(path, **kwargs)
        
        return results
    
    def load_directory(
        self,
        directory_path: Union[str, Path],
        pattern: str = "*",
        recursive: bool = False,
        **kwargs
    ) -> Dict[str, LoadResult]:
        """
        Load all supported files from directory.
        
        Args:
            directory_path: Path to directory
            pattern: Glob pattern for filtering (e.g., "*.csv")
            recursive: Search subdirectories
            **kwargs: Options passed to loaders
            
        Returns:
            Dict mapping file names to LoadResults
        """
        path = Path(directory_path)
        
        if not path.is_dir():
            return {"error": LoadResult(success=False, error=f"Not a directory: {path}")}
        
        # Find files
        if recursive:
            files = list(path.rglob(pattern))
        else:
            files = list(path.glob(pattern))
        
        # Filter to supported formats
        supported_files = [
            f for f in files 
            if f.suffix.lower() in EXTENSION_MAP
        ]
        
        logger.info(f"Found {len(supported_files)} supported files in {path}")
        
        return self.load_multiple(supported_files, **kwargs)
    
    def get_supported_formats(self) -> Dict[str, Dict[str, Any]]:
        """
        Get information about all supported formats.
        
        Returns:
            Dict with format information
        """
        formats = {}
        
        for format_type, loader_class in LOADER_REGISTRY.items():
            formats[format_type] = {
                "name": loader_class.FORMAT_NAME,
                "extensions": loader_class.SUPPORTED_EXTENSIONS,
                "description": loader_class.__doc__.split('\n')[0] if loader_class.__doc__ else ""
            }
        
        return formats
    
    def preview(
        self,
        file_path: Union[str, Path],
        n_rows: int = 10,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Preview file contents without full loading.
        
        Args:
            file_path: Path to file
            n_rows: Number of rows to preview
            **kwargs: Format-specific options
            
        Returns:
            Preview dictionary with sample data and schema
        """
        result = self.load(file_path, **kwargs)
        
        if not result.success:
            return {"error": result.error}
        
        df = result.dataframe
        
        return {
            "file": str(file_path),
            "format": result.metadata.get("loader", "unknown"),
            "shape": {"rows": len(df), "columns": len(df.columns)},
            "columns": list(df.columns),
            "dtypes": {col: str(df[col].dtype) for col in df.columns},
            "sample_data": df.head(n_rows).to_dict('records'),
            "load_time_seconds": result.load_time_seconds
        }
    
    def get_schema(
        self,
        file_path: Union[str, Path],
        include_samples: bool = True,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Get schema information for a file.
        
        Args:
            file_path: Path to file
            include_samples: Include sample values
            **kwargs: Format-specific options
            
        Returns:
            Schema dictionary
        """
        result = self.load(file_path, **kwargs)
        
        if not result.success:
            return {"error": result.error}
        
        schema = result.schema
        
        if not include_samples and "sample_values" in schema:
            del schema["sample_values"]
        
        return schema


# Global factory instance
_factory = None


def get_factory() -> LoaderFactory:
    """Get the global factory instance."""
    global _factory
    if _factory is None:
        _factory = LoaderFactory()
    return _factory


def load_data(
    file_path: Union[str, Path],
    format_type: Optional[str] = None,
    **kwargs
) -> LoadResult:
    """
    Convenience function for loading data.
    
    Args:
        file_path: Path to data file
        format_type: Override format detection
        **kwargs: Format-specific options
        
    Returns:
        LoadResult with DataFrame and metadata
    """
    return get_factory().load(file_path, format_type, **kwargs)


def detect_format(file_path: Union[str, Path]) -> str:
    """
    Convenience function for detecting format.
    
    Args:
        file_path: Path to file
        
    Returns:
        Format type string
    """
    return get_factory().detect_format(file_path)


def get_supported_formats() -> Dict[str, Dict[str, Any]]:
    """
    Get all supported formats.
    
    Returns:
        Dict with format information
    """
    return get_factory().get_supported_formats()