"""
Base Data Loader
================
Abstract base class for all data format loaders.

Provides unified interface for:
- Loading data from various file formats
- Schema extraction
- Basic profiling
- Error handling
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, field
from pathlib import Path
import logging
import time

logger = logging.getLogger(__name__)

# Optional pandas import
try:
    import pandas as pd
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False
    logger.warning("pandas not available - data loading will be limited")


@dataclass
class SchemaInfo:
    """Schema information for a loaded dataset."""
    columns: List[Dict[str, Any]] = field(default_factory=list)
    row_count: int = 0
    column_count: int = 0
    
    # File metadata
    file_path: Optional[str] = None
    file_format: Optional[str] = None
    file_size_bytes: int = 0
    checksum: Optional[str] = None
    loaded_at: Optional[str] = None
    
    # Type distribution
    numeric_columns: int = 0
    string_columns: int = 0
    datetime_columns: int = 0
    boolean_columns: int = 0
    
    # Data quality indicators
    missing_values: Dict[str, int] = field(default_factory=dict)
    total_missing: int = 0
    
    # Sample values
    sample_values: Dict[str, List[Any]] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "columns": self.columns,
            "row_count": self.row_count,
            "column_count": self.column_count if self.column_count > 0 else len(self.columns),
            "file_path": self.file_path,
            "file_format": self.file_format,
            "file_size_bytes": self.file_size_bytes,
            "checksum": self.checksum,
            "loaded_at": self.loaded_at,
            "type_distribution": {
                "numeric": self.numeric_columns,
                "string": self.string_columns,
                "datetime": self.datetime_columns,
                "boolean": self.boolean_columns
            },
            "missing_values": self.missing_values,
            "total_missing": self.total_missing,
            "sample_values": self.sample_values
        }


@dataclass
class LoadResult:
    """Result of a data loading operation."""
    success: bool
    dataframe: Optional["pd.DataFrame"] = None
    schema: Optional[Dict[str, Any]] = None
    load_time_seconds: float = 0.0
    error: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (without DataFrame)."""
        return {
            "success": self.success,
            "row_count": len(self.dataframe) if self.dataframe is not None else 0,
            "column_count": len(self.dataframe.columns) if self.dataframe is not None else 0,
            "schema": self.schema,
            "load_time_seconds": self.load_time_seconds,
            "error": self.error,
            "warnings": self.warnings,
            "metadata": self.metadata
        }


class BaseDataLoader(ABC):
    """
    Abstract base class for data loaders.
    
    All format-specific loaders must inherit from this class
    and implement the abstract methods.
    """
    
    # Supported file extensions for this loader
    SUPPORTED_EXTENSIONS: List[str] = []
    
    # Format name
    FORMAT_NAME: str = "base"
    
    def __init__(self, options: Optional[Dict[str, Any]] = None, **kwargs):
        """
        Initialize loader with options.
        
        Args:
            options: Loader options as dict
            **kwargs: Additional loader-specific options
        """
        # Handle both positional and keyword options
        if options is not None:
            self.options = options
        else:
            self.options = kwargs
        self._last_result: Optional[LoadResult] = None
    
    @abstractmethod
    def load(self, file_path: Union[str, Path], **kwargs) -> LoadResult:
        """
        Load data from file.
        
        Args:
            file_path: Path to the data file
            **kwargs: Additional loading options
            
        Returns:
            LoadResult with DataFrame and metadata
        """
        pass
    
    @abstractmethod
    def extract_schema(self, df: "pd.DataFrame") -> SchemaInfo:
        """
        Extract schema information from DataFrame.
        
        Args:
            df: Loaded DataFrame
            
        Returns:
            SchemaInfo with column details
        """
        pass
    
    def can_load(self, file_path: Union[str, Path]) -> bool:
        """
        Check if this loader can handle the file.
        
        Args:
            file_path: Path to check
            
        Returns:
            True if this loader supports the file format
        """
        path = Path(file_path)
        extension = path.suffix.lower()
        return extension in self.SUPPORTED_EXTENSIONS
    
    def validate_file(self, file_path: Union[str, Path]) -> tuple:
        """
        Validate that file exists and is readable.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Tuple of (is_valid: bool, error_message: str or None)
        """
        path = Path(file_path)
        
        # Check if file exists
        if not path.exists():
            return False, f"File not found: {path}"
        
        # Check if it's a file (not directory)
        if not path.is_file():
            return False, f"Not a file: {path}"
        
        # Check if file is readable
        try:
            with open(path, 'rb') as f:
                f.read(1)  # Try reading 1 byte
        except PermissionError:
            return False, f"Permission denied: {path}"
        except Exception as e:
            return False, f"Cannot read file: {e}"
        
        # Check file size (warn if empty)
        if path.stat().st_size == 0:
            return False, f"File is empty: {path}"
        
        return True, None
    
    def get_file_info(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Get basic file information.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Dictionary with file metadata
        """
        path = Path(file_path)
        
        if not path.exists():
            return {"exists": False, "error": "File not found"}
        
        stat = path.stat()
        
        return {
            "exists": True,
            "name": path.name,
            "extension": path.suffix.lower(),
            "size_bytes": stat.st_size,
            "size_mb": round(stat.st_size / (1024 * 1024), 2),
            "modified": stat.st_mtime,
            "is_file": path.is_file()
        }
    
    def get_file_size(self, file_path: Union[str, Path]) -> int:
        """
        Get file size in bytes.
        
        Args:
            file_path: Path to the file
            
        Returns:
            File size in bytes, or 0 if file doesn't exist
        """
        path = Path(file_path)
        if path.exists():
            return path.stat().st_size
        return 0
    
    def compute_checksum(self, file_path: Union[str, Path], algorithm: str = "md5") -> str:
        """
        Compute file checksum.
        
        Args:
            file_path: Path to the file
            algorithm: Hash algorithm ('md5', 'sha256')
            
        Returns:
            Hex digest of file hash
        """
        import hashlib
        
        path = Path(file_path)
        if not path.exists():
            return ""
        
        hash_func = hashlib.md5() if algorithm == "md5" else hashlib.sha256()
        
        try:
            with open(path, 'rb') as f:
                for chunk in iter(lambda: f.read(8192), b''):
                    hash_func.update(chunk)
            return hash_func.hexdigest()
        except Exception:
            return ""
    
    def extract_column_info(self, df: "pd.DataFrame") -> List[Dict[str, Any]]:
        """
        Extract column information from DataFrame.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            List of column info dictionaries
        """
        if not HAS_PANDAS:
            return []
        
        columns = []
        for col in df.columns:
            dtype = str(df[col].dtype)
            missing = int(df[col].isna().sum())
            
            col_info = {
                "name": str(col),
                "dtype": dtype,
                "missing_count": missing,
                "missing_percent": round(missing / len(df) * 100, 2) if len(df) > 0 else 0,
                "unique_count": int(df[col].nunique())
            }
            
            # Add numeric stats
            if 'int' in dtype.lower() or 'float' in dtype.lower():
                try:
                    col_info["min"] = float(df[col].min()) if not df[col].isna().all() else None
                    col_info["max"] = float(df[col].max()) if not df[col].isna().all() else None
                    col_info["mean"] = float(df[col].mean()) if not df[col].isna().all() else None
                except Exception:
                    pass
            
            columns.append(col_info)
        
        return columns
    
    def get_sample_values(self, df: "pd.DataFrame", n: int = 3) -> Dict[str, List[Any]]:
        """
        Get sample values from each column.
        
        Args:
            df: DataFrame to sample
            n: Number of sample values per column
            
        Returns:
            Dictionary mapping column names to sample values
        """
        if not HAS_PANDAS:
            return {}
        
        samples = {}
        for col in df.columns:
            non_null = df[col].dropna()
            if len(non_null) > 0:
                sample_vals = non_null.head(n).tolist()
                # Convert to string for JSON serialization
                samples[str(col)] = [str(v)[:100] for v in sample_vals]
            else:
                samples[str(col)] = []
        
        return samples
    
    def _extract_basic_schema(self, df: "pd.DataFrame") -> SchemaInfo:
        """
        Extract basic schema from DataFrame.
        
        Args:
            df: DataFrame to analyze
            
        Returns:
            SchemaInfo with column details
        """
        if not HAS_PANDAS:
            return SchemaInfo()
        
        schema = SchemaInfo(
            row_count=len(df),
            column_count=len(df.columns)
        )
        
        # Analyze each column
        for col in df.columns:
            dtype = str(df[col].dtype)
            missing = int(df[col].isna().sum())
            
            col_info = {
                "name": col,
                "dtype": dtype,
                "missing_count": missing,
                "missing_percent": round(missing / len(df) * 100, 2) if len(df) > 0 else 0,
                "unique_count": int(df[col].nunique())
            }
            
            # Categorize column type
            dtype_lower = dtype.lower()
            if 'int' in dtype_lower or 'float' in dtype_lower:
                schema.numeric_columns += 1
                col_info["category"] = "numeric"
            elif 'datetime' in dtype_lower:
                schema.datetime_columns += 1
                col_info["category"] = "datetime"
            elif 'bool' in dtype_lower:
                schema.boolean_columns += 1
                col_info["category"] = "boolean"
            else:
                schema.string_columns += 1
                col_info["category"] = "string"
            
            schema.columns.append(col_info)
            
            if missing > 0:
                schema.missing_values[col] = missing
                schema.total_missing += missing
        
        return schema
    
    def _create_error_result(self, error: str, load_time: float = 0.0) -> LoadResult:
        """
        Create an error LoadResult.
        
        Args:
            error: Error message
            load_time: Time taken before error
            
        Returns:
            LoadResult with error
        """
        return LoadResult(
            success=False,
            error=error,
            load_time_seconds=load_time,
            metadata={"loader": self.FORMAT_NAME}
        )
    
    def _create_success_result(
        self,
        df: "pd.DataFrame",
        load_time: float,
        warnings: Optional[List[str]] = None,
        extra_metadata: Optional[Dict[str, Any]] = None
    ) -> LoadResult:
        """
        Create a success LoadResult.
        
        Args:
            df: Loaded DataFrame
            load_time: Time taken to load
            warnings: Any warnings during load
            extra_metadata: Additional metadata
            
        Returns:
            LoadResult with data
        """
        schema = self._extract_basic_schema(df)
        
        metadata = {"loader": self.FORMAT_NAME}
        if extra_metadata:
            metadata.update(extra_metadata)
        
        return LoadResult(
            success=True,
            dataframe=df,
            schema=schema.to_dict(),
            load_time_seconds=load_time,
            warnings=warnings or [],
            metadata=metadata
        )
    
    def __repr__(self) -> str:
        """String representation."""
        return f"{self.__class__.__name__}(extensions={self.SUPPORTED_EXTENSIONS})"