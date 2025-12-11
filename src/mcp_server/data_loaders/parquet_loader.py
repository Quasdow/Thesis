"""
Parquet Data Loader
===================
Loader for Apache Parquet files.

Requires: pyarrow or fastparquet
"""

import pandas as pd
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, List

from .base import BaseDataLoader, LoadResult, SchemaInfo

logger = logging.getLogger(__name__)


class ParquetLoader(BaseDataLoader):
    """
    Loader for Apache Parquet files.
    
    Features:
    - Columnar storage optimization
    - Predicate pushdown
    - Column selection
    - Partition support
    - Metadata extraction
    """
    
    SUPPORTED_EXTENSIONS = ['.parquet', '.pq', '.parq']
    FORMAT_NAME = "Parquet"
    
    # Default options
    DEFAULT_OPTIONS = {
        "engine": "auto",  # auto, pyarrow, fastparquet
        "columns": None,  # List of columns to load
        "filters": None,  # Row group filters for predicate pushdown
        "use_threads": True,
        "memory_map": True  # Memory-map file for efficiency
    }
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize Parquet loader."""
        super().__init__(options)
        self.options = {**self.DEFAULT_OPTIONS, **(options or {})}
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Check if required libraries are available."""
        self._has_pyarrow = False
        self._has_fastparquet = False
        
        try:
            import pyarrow
            self._has_pyarrow = True
            self._pyarrow_version = pyarrow.__version__
        except ImportError:
            pass
        
        try:
            import fastparquet
            self._has_fastparquet = True
        except ImportError:
            pass
        
        if not self._has_pyarrow and not self._has_fastparquet:
            logger.warning("Neither pyarrow nor fastparquet installed. Install: pip install pyarrow")
    
    def load(self, file_path: Union[str, Path], **kwargs) -> LoadResult:
        """
        Load Parquet file into DataFrame.
        
        Args:
            file_path: Path to Parquet file
            **kwargs: Override options
                - columns: List of columns to load
                - filters: Row group filters
                - engine: 'pyarrow' or 'fastparquet'
            
        Returns:
            LoadResult with DataFrame and metadata
        """
        start_time = time.time()
        path = Path(file_path)
        
        # Validate file
        is_valid, error = self.validate_file(path)
        if not is_valid:
            return LoadResult(
                success=False,
                error=error,
                load_time_seconds=time.time() - start_time
            )
        
        # Check dependencies
        if not self._has_pyarrow and not self._has_fastparquet:
            return LoadResult(
                success=False,
                error="No Parquet engine available. Install: pip install pyarrow",
                load_time_seconds=time.time() - start_time
            )
        
        # Merge options
        load_options = {**self.options, **kwargs}
        
        try:
            logger.info(f"Loading Parquet: {path.name}")
            
            # Determine engine
            engine = load_options.get("engine", "auto")
            if engine == "auto":
                engine = "pyarrow" if self._has_pyarrow else "fastparquet"
            
            # Build read arguments
            read_args = {
                "path": path,
                "engine": engine
            }
            
            if load_options.get("columns"):
                read_args["columns"] = load_options["columns"]
            
            if load_options.get("filters") and engine == "pyarrow":
                read_args["filters"] = load_options["filters"]
            
            if engine == "pyarrow":
                read_args["use_threads"] = load_options.get("use_threads", True)
            
            # Load data
            df = pd.read_parquet(**read_args)
            
            load_time = time.time() - start_time
            
            # Extract schema
            schema_info = self.extract_schema(df, path)
            
            # Get Parquet metadata
            parquet_metadata = self._get_parquet_metadata(path, engine)
            
            metadata = {
                "loader": self.FORMAT_NAME,
                "engine": engine,
                "columns_loaded": list(df.columns),
                "parquet_metadata": parquet_metadata,
                "options_used": load_options
            }
            
            logger.info(f"  [OK] Loaded {len(df):,} rows, {len(df.columns)} columns in {load_time:.2f}s")
            
            return LoadResult(
                success=True,
                dataframe=df,
                schema=schema_info.to_dict(),
                metadata=metadata,
                load_time_seconds=load_time
            )
            
        except Exception as e:
            logger.error(f"  [X] Parquet load failed: {e}")
            return LoadResult(
                success=False,
                error=str(e),
                load_time_seconds=time.time() - start_time
            )
    
    def extract_schema(self, df: pd.DataFrame, file_path: Union[str, Path]) -> SchemaInfo:
        """Extract schema from loaded DataFrame."""
        path = Path(file_path)
        
        return SchemaInfo(
            columns=self.extract_column_info(df),
            row_count=len(df),
            file_path=str(path.absolute()),
            file_format=self.FORMAT_NAME,
            file_size_bytes=self.get_file_size(path),
            checksum=self.compute_checksum(path),
            loaded_at=pd.Timestamp.now().isoformat(),
            sample_values=self.get_sample_values(df)
        )
    
    def _get_parquet_metadata(self, file_path: Path, engine: str) -> Dict[str, Any]:
        """
        Extract Parquet file metadata.
        
        Args:
            file_path: Path to Parquet file
            engine: Engine to use
            
        Returns:
            Metadata dictionary
        """
        metadata = {}
        
        if engine == "pyarrow" and self._has_pyarrow:
            try:
                import pyarrow.parquet as pq
                
                parquet_file = pq.ParquetFile(file_path)
                file_metadata = parquet_file.metadata
                
                metadata = {
                    "num_row_groups": file_metadata.num_row_groups,
                    "num_rows": file_metadata.num_rows,
                    "num_columns": file_metadata.num_columns,
                    "created_by": file_metadata.created_by,
                    "format_version": str(file_metadata.format_version),
                    "serialized_size": file_metadata.serialized_size
                }
                
                # Get schema info
                schema = parquet_file.schema_arrow
                metadata["schema"] = {
                    field.name: str(field.type) for field in schema
                }
                
                # Row group info
                if file_metadata.num_row_groups > 0:
                    rg = file_metadata.row_group(0)
                    metadata["row_group_sample"] = {
                        "num_rows": rg.num_rows,
                        "total_byte_size": rg.total_byte_size
                    }
                
            except Exception as e:
                metadata["error"] = str(e)
        
        return metadata
    
    def get_schema_without_loading(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Get Parquet schema without loading data.
        
        Much faster for large files.
        
        Args:
            file_path: Path to Parquet file
            
        Returns:
            Schema information
        """
        path = Path(file_path)
        
        if not self._has_pyarrow:
            return {"error": "pyarrow required for schema inspection"}
        
        try:
            import pyarrow.parquet as pq
            
            parquet_file = pq.ParquetFile(path)
            schema = parquet_file.schema_arrow
            metadata = parquet_file.metadata
            
            columns = []
            for field in schema:
                columns.append({
                    "name": field.name,
                    "type": str(field.type),
                    "nullable": field.nullable
                })
            
            return {
                "file": str(path),
                "columns": columns,
                "num_rows": metadata.num_rows,
                "num_row_groups": metadata.num_row_groups,
                "created_by": metadata.created_by,
                "file_size_bytes": self.get_file_size(path)
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def load_columns(
        self,
        file_path: Union[str, Path],
        columns: List[str]
    ) -> LoadResult:
        """
        Load only specific columns from Parquet file.
        
        More efficient for wide tables.
        
        Args:
            file_path: Path to Parquet file
            columns: List of column names to load
            
        Returns:
            LoadResult with DataFrame
        """
        return self.load(file_path, columns=columns)
    
    def load_with_filter(
        self,
        file_path: Union[str, Path],
        filters: List[tuple]
    ) -> LoadResult:
        """
        Load Parquet with row group filters (predicate pushdown).
        
        Filters are applied at the row group level for efficiency.
        
        Args:
            file_path: Path to Parquet file
            filters: List of filter tuples, e.g., [('column', '>=', 10)]
            
        Returns:
            LoadResult with filtered DataFrame
        """
        return self.load(file_path, filters=filters)
    
    def load_partitioned(
        self,
        directory_path: Union[str, Path],
        **kwargs
    ) -> LoadResult:
        """
        Load partitioned Parquet dataset.
        
        Args:
            directory_path: Path to partitioned directory
            **kwargs: Additional options
            
        Returns:
            LoadResult with combined DataFrame
        """
        start_time = time.time()
        path = Path(directory_path)
        
        if not path.is_dir():
            return LoadResult(
                success=False,
                error=f"Not a directory: {path}",
                load_time_seconds=0
            )
        
        try:
            logger.info(f"Loading partitioned Parquet: {path}")
            
            # Find all parquet files
            parquet_files = list(path.rglob("*.parquet"))
            
            if not parquet_files:
                return LoadResult(
                    success=False,
                    error="No Parquet files found in directory",
                    load_time_seconds=time.time() - start_time
                )
            
            # Load using pyarrow dataset
            if self._has_pyarrow:
                import pyarrow.parquet as pq
                
                df = pq.read_table(path).to_pandas()
            else:
                # Fallback: load each file and concatenate
                dfs = []
                for pf in parquet_files:
                    result = self.load(pf, **kwargs)
                    if result.success:
                        dfs.append(result.dataframe)
                df = pd.concat(dfs, ignore_index=True)
            
            load_time = time.time() - start_time
            
            return LoadResult(
                success=True,
                dataframe=df,
                schema=self.extract_schema(df, path).to_dict(),
                metadata={
                    "loader": f"{self.FORMAT_NAME} (partitioned)",
                    "partition_files": len(parquet_files),
                    "directory": str(path)
                },
                load_time_seconds=load_time
            )
            
        except Exception as e:
            return LoadResult(
                success=False,
                error=str(e),
                load_time_seconds=time.time() - start_time
            )