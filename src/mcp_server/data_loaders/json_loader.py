"""
JSON Data Loader
================
Loader for JSON files with various structures.

Handles:
- Array of records (most common)
- Nested JSON
- JSON Lines (.jsonl)
- Compressed JSON (.json.gz)
"""

import pandas as pd
import json
import time
import gzip
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, List

from .base import BaseDataLoader, LoadResult, SchemaInfo

logger = logging.getLogger(__name__)


class JSONLoader(BaseDataLoader):
    """
    Loader for JSON files.
    
    Features:
    - Auto-detect JSON structure (records, nested, lines)
    - Handle nested JSON with normalization
    - Support JSON Lines format
    - Support gzipped JSON
    """
    
    SUPPORTED_EXTENSIONS = ['.json', '.jsonl', '.ndjson']
    FORMAT_NAME = "JSON"
    
    # Default options
    DEFAULT_OPTIONS = {
        "orient": "auto",  # auto, records, index, columns, values, split
        "lines": False,  # JSON Lines format
        "normalize": True,  # Flatten nested structures
        "max_level": 3,  # Max depth for normalization
        "encoding": "utf-8",
        "record_path": None,  # Path to records in nested JSON
        "meta": None  # Metadata fields to include
    }
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize JSON loader."""
        super().__init__(options)
        self.options = {**self.DEFAULT_OPTIONS, **(options or {})}
    
    def load(self, file_path: Union[str, Path], **kwargs) -> LoadResult:
        """
        Load JSON file into DataFrame.
        
        Args:
            file_path: Path to JSON file
            **kwargs: Override options
                - orient: JSON structure type
                - lines: True for JSON Lines
                - normalize: Flatten nested JSON
                - record_path: Path to array of records
            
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
            logger.info(f"Loading JSON: {path.name}")
            
            # Check for JSON Lines
            if path.suffix.lower() in ['.jsonl', '.ndjson'] or load_options.get("lines"):
                df = self._load_json_lines(path, load_options)
            else:
                # Load and detect structure
                data = self._read_json_file(path, load_options.get("encoding", "utf-8"))
                df = self._parse_json_data(data, load_options)
            
            load_time = time.time() - start_time
            
            # Extract schema
            schema_info = self.extract_schema(df, path)
            
            metadata = {
                "loader": self.FORMAT_NAME,
                "structure": self._detect_structure(path),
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
            
        except json.JSONDecodeError as e:
            logger.error(f"  [X] JSON parse error: {e}")
            return LoadResult(
                success=False,
                error=f"Invalid JSON: {e}",
                load_time_seconds=time.time() - start_time
            )
        except Exception as e:
            logger.error(f"  [X] JSON load failed: {e}")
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
    
    def _read_json_file(self, file_path: Path, encoding: str = "utf-8") -> Any:
        """
        Read JSON file content.
        
        Handles gzipped files automatically.
        """
        # Check for gzip
        if file_path.suffix == '.gz' or str(file_path).endswith('.json.gz'):
            with gzip.open(file_path, 'rt', encoding=encoding) as f:
                return json.load(f)
        else:
            with open(file_path, 'r', encoding=encoding) as f:
                return json.load(f)
    
    def _parse_json_data(self, data: Any, options: Dict[str, Any]) -> pd.DataFrame:
        """
        Parse JSON data into DataFrame.
        
        Args:
            data: Parsed JSON data
            options: Loading options
            
        Returns:
            DataFrame
        """
        record_path = options.get("record_path")
        normalize = options.get("normalize", True)
        max_level = options.get("max_level", 3)
        
        # If record_path specified, extract records from nested structure
        if record_path:
            data = self._extract_records(data, record_path)
        
        # Handle different structures
        if isinstance(data, list):
            # Array of records (most common)
            if normalize and data and isinstance(data[0], dict):
                df = pd.json_normalize(data, max_level=max_level)
            else:
                df = pd.DataFrame(data)
                
        elif isinstance(data, dict):
            # Check if it's a dict of records
            if all(isinstance(v, dict) for v in data.values()):
                # Dict with record IDs as keys
                df = pd.DataFrame.from_dict(data, orient='index')
                df.index.name = 'id'
                df = df.reset_index()
            elif all(isinstance(v, list) for v in data.values()):
                # Columns format
                df = pd.DataFrame(data)
            else:
                # Single record or nested - normalize
                if normalize:
                    df = pd.json_normalize(data, max_level=max_level)
                else:
                    df = pd.DataFrame([data])
        else:
            raise ValueError(f"Unexpected JSON structure: {type(data)}")
        
        return df
    
    def _extract_records(self, data: Any, record_path: str) -> List[Dict]:
        """
        Extract records from nested JSON using path.
        
        Args:
            data: JSON data
            record_path: Dot-separated path (e.g., "data.results")
            
        Returns:
            List of records
        """
        parts = record_path.split('.')
        current = data
        
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            elif isinstance(current, list) and part.isdigit():
                current = current[int(part)]
            else:
                raise ValueError(f"Path '{record_path}' not found in JSON")
        
        if not isinstance(current, list):
            current = [current]
        
        return current
    
    def _load_json_lines(self, file_path: Path, options: Dict[str, Any]) -> pd.DataFrame:
        """
        Load JSON Lines format.
        
        Each line is a separate JSON object.
        """
        encoding = options.get("encoding", "utf-8")
        normalize = options.get("normalize", True)
        max_level = options.get("max_level", 3)
        
        records = []
        
        # Handle gzip
        if str(file_path).endswith('.gz'):
            opener = lambda: gzip.open(file_path, 'rt', encoding=encoding)
        else:
            opener = lambda: open(file_path, 'r', encoding=encoding)
        
        with opener() as f:
            for line in f:
                line = line.strip()
                if line:
                    records.append(json.loads(line))
        
        if normalize and records and isinstance(records[0], dict):
            return pd.json_normalize(records, max_level=max_level)
        else:
            return pd.DataFrame(records)
    
    def _detect_structure(self, file_path: Path) -> str:
        """
        Detect JSON structure type.
        
        Returns:
            Structure description
        """
        if file_path.suffix.lower() in ['.jsonl', '.ndjson']:
            return "json_lines"
        
        try:
            data = self._read_json_file(file_path)
            
            if isinstance(data, list):
                if data and isinstance(data[0], dict):
                    return "array_of_records"
                return "array"
            elif isinstance(data, dict):
                if all(isinstance(v, list) for v in data.values()):
                    return "columns"
                if all(isinstance(v, dict) for v in data.values()):
                    return "dict_of_records"
                return "nested"
            return "unknown"
            
        except Exception:
            return "unknown"
    
    def preview_structure(self, file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Preview JSON structure without full loading.
        
        Args:
            file_path: Path to JSON file
            
        Returns:
            Structure analysis
        """
        path = Path(file_path)
        
        try:
            data = self._read_json_file(path)
            
            def analyze_structure(obj, depth: int = 0, max_depth: int = 3) -> Dict:
                if depth > max_depth:
                    return {"type": "...", "truncated": True}
                
                if isinstance(obj, dict):
                    return {
                        "type": "object",
                        "keys": list(obj.keys())[:10],
                        "key_count": len(obj),
                        "sample": {k: analyze_structure(v, depth + 1) for k, v in list(obj.items())[:5]}
                    }
                elif isinstance(obj, list):
                    return {
                        "type": "array",
                        "length": len(obj),
                        "item_type": analyze_structure(obj[0], depth + 1) if obj else None
                    }
                else:
                    return {"type": type(obj).__name__, "sample": str(obj)[:100]}
            
            return {
                "file": str(path),
                "structure": analyze_structure(data),
                "detected_type": self._detect_structure(path)
            }
            
        except Exception as e:
            return {"error": str(e)}