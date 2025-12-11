"""
CSV Data Loader
===============
Loader for CSV and TSV files.
"""

import pandas as pd
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, List

from .base import BaseDataLoader, LoadResult, SchemaInfo

logger = logging.getLogger(__name__)


class CSVLoader(BaseDataLoader):
    """
    Loader for CSV and TSV files.
    
    Features:
    - Auto-detect delimiter
    - Handle various encodings
    - Support for compressed files (.gz, .zip)
    - Chunked loading for large files
    """
    
    SUPPORTED_EXTENSIONS = ['.csv', '.tsv', '.txt']
    FORMAT_NAME = "CSV"
    
    # Default options
    DEFAULT_OPTIONS = {
        "encoding": "utf-8",
        "delimiter": None,  # Auto-detect
        "low_memory": False,
        "parse_dates": True,
        "na_values": ["", "NA", "N/A", "null", "NULL", "None", "NaN"],
        "chunk_size": None  # For large files
    }
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize CSV loader."""
        super().__init__(options)
        self.options = {**self.DEFAULT_OPTIONS, **(options or {})}
    
    def load(self, file_path: Union[str, Path], **kwargs) -> LoadResult:
        """
        Load CSV file into DataFrame.
        
        Args:
            file_path: Path to CSV file
            **kwargs: Override options (encoding, delimiter, etc.)
            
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
        
        # Merge options
        load_options = {**self.options, **kwargs}
        
        try:
            # Detect delimiter if not specified
            delimiter = load_options.get("delimiter")
            if delimiter is None:
                delimiter = self._detect_delimiter(path)
            
            # Build pandas read_csv arguments
            read_args = {
                "filepath_or_buffer": path,
                "sep": delimiter,
                "encoding": load_options.get("encoding", "utf-8"),
                "low_memory": load_options.get("low_memory", False),
                "na_values": load_options.get("na_values")
            }
            
            # Try to parse dates
            # Note: infer_datetime_format is deprecated in pandas 2.0+
            # The new default behavior already handles datetime inference
            if load_options.get("parse_dates"):
                read_args["parse_dates"] = True
            
            # Load data
            logger.info(f"Loading CSV: {path.name}")
            df = pd.read_csv(**read_args)
            
            load_time = time.time() - start_time
            
            # Extract schema
            schema_info = self.extract_schema(df, path)
            
            # Build metadata
            metadata = {
                "loader": self.FORMAT_NAME,
                "delimiter": delimiter,
                "encoding": load_options.get("encoding"),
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
            
        except UnicodeDecodeError:
            # Try alternative encodings
            for encoding in ["latin-1", "cp1252", "iso-8859-1"]:
                try:
                    load_options["encoding"] = encoding
                    return self.load(path, **load_options)
                except Exception:
                    continue
            
            return LoadResult(
                success=False,
                error=f"Failed to decode file with any encoding",
                load_time_seconds=time.time() - start_time
            )
            
        except Exception as e:
            logger.error(f"  [X] CSV load failed: {e}")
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
    
    def _detect_delimiter(self, file_path: Path) -> str:
        """
        Auto-detect CSV delimiter.
        
        Args:
            file_path: Path to CSV file
            
        Returns:
            Detected delimiter character
        """
        # Check extension first
        if file_path.suffix.lower() == '.tsv':
            return '\t'
        
        # Read first few lines and detect
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                sample = f.read(8192)
            
            # Count potential delimiters
            delimiters = [',', '\t', ';', '|']
            counts = {d: sample.count(d) for d in delimiters}
            
            # Pick the one with highest count (that makes sense)
            best_delimiter = max(counts, key=counts.get)
            
            # Sanity check - delimiter should appear multiple times
            if counts[best_delimiter] > 0:
                return best_delimiter
            
        except Exception:
            pass
        
        # Default to comma
        return ','
    
    def load_chunked(
        self,
        file_path: Union[str, Path],
        chunk_size: int = 100000,
        process_func: Optional[callable] = None
    ) -> LoadResult:
        """
        Load large CSV in chunks.
        
        Args:
            file_path: Path to CSV file
            chunk_size: Rows per chunk
            process_func: Optional function to process each chunk
            
        Returns:
            LoadResult with combined or processed DataFrame
        """
        start_time = time.time()
        path = Path(file_path)
        
        is_valid, error = self.validate_file(path)
        if not is_valid:
            return LoadResult(success=False, error=error)
        
        try:
            chunks = []
            total_rows = 0
            
            delimiter = self._detect_delimiter(path)
            
            for chunk in pd.read_csv(
                path,
                sep=delimiter,
                chunksize=chunk_size,
                low_memory=True
            ):
                if process_func:
                    chunk = process_func(chunk)
                chunks.append(chunk)
                total_rows += len(chunk)
                logger.debug(f"Processed chunk: {total_rows:,} rows")
            
            df = pd.concat(chunks, ignore_index=True)
            
            return LoadResult(
                success=True,
                dataframe=df,
                schema=self.extract_schema(df, path).to_dict(),
                metadata={
                    "loader": f"{self.FORMAT_NAME} (chunked)",
                    "chunk_size": chunk_size,
                    "total_chunks": len(chunks)
                },
                load_time_seconds=time.time() - start_time
            )
            
        except Exception as e:
            return LoadResult(
                success=False,
                error=str(e),
                load_time_seconds=time.time() - start_time
            )