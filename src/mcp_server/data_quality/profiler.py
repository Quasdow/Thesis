"""
Data Profiler
=============
Automatic data profiling engine for DataFrames.

Generates comprehensive statistics and insights about datasets.
"""

import logging
from typing import Dict, Any, Optional, List, Union
from dataclasses import dataclass, field, asdict
from datetime import datetime
import hashlib

logger = logging.getLogger(__name__)

# Optional imports with fallbacks
try:
    import pandas as pd
    import numpy as np
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False
    logger.warning("pandas/numpy not available - profiling will be limited")


@dataclass
class ColumnProfile:
    """Profile for a single column."""
    name: str
    dtype: str
    count: int
    missing_count: int
    missing_percent: float
    unique_count: int
    unique_percent: float
    
    # For numeric columns
    mean: Optional[float] = None
    std: Optional[float] = None
    min: Optional[float] = None
    max: Optional[float] = None
    median: Optional[float] = None
    q1: Optional[float] = None
    q3: Optional[float] = None
    skewness: Optional[float] = None
    kurtosis: Optional[float] = None
    zeros_count: Optional[int] = None
    negative_count: Optional[int] = None
    
    # For string columns
    min_length: Optional[int] = None
    max_length: Optional[int] = None
    avg_length: Optional[float] = None
    empty_string_count: Optional[int] = None
    
    # For datetime columns
    min_date: Optional[str] = None
    max_date: Optional[str] = None
    date_range_days: Optional[int] = None
    
    # Top values
    top_values: Optional[List[Dict[str, Any]]] = None
    
    # Inferred semantic type
    semantic_type: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary, excluding None values."""
        return {k: v for k, v in asdict(self).items() if v is not None}


@dataclass
class DatasetProfile:
    """Profile for entire dataset."""
    name: str
    row_count: int
    column_count: int
    memory_usage_bytes: int
    memory_usage_mb: float
    
    # Timestamps
    profiled_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Data hash for change detection
    data_hash: Optional[str] = None
    
    # Column profiles
    columns: Dict[str, ColumnProfile] = field(default_factory=dict)
    
    # Summary stats
    total_missing: int = 0
    total_missing_percent: float = 0.0
    duplicate_rows: int = 0
    duplicate_percent: float = 0.0
    
    # Column type distribution
    numeric_columns: int = 0
    string_columns: int = 0
    datetime_columns: int = 0
    boolean_columns: int = 0
    other_columns: int = 0
    
    # Warnings and issues
    warnings: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        result = {
            "name": self.name,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "memory_usage_bytes": self.memory_usage_bytes,
            "memory_usage_mb": self.memory_usage_mb,
            "profiled_at": self.profiled_at,
            "data_hash": self.data_hash,
            "total_missing": self.total_missing,
            "total_missing_percent": self.total_missing_percent,
            "duplicate_rows": self.duplicate_rows,
            "duplicate_percent": self.duplicate_percent,
            "column_types": {
                "numeric": self.numeric_columns,
                "string": self.string_columns,
                "datetime": self.datetime_columns,
                "boolean": self.boolean_columns,
                "other": self.other_columns
            },
            "warnings": self.warnings,
            "columns": {name: col.to_dict() for name, col in self.columns.items()}
        }
        return result


class DataProfiler:
    """
    Data profiling engine.
    
    Analyzes DataFrames and generates comprehensive profiles
    including statistics, distributions, and quality metrics.
    """
    
    def __init__(
        self,
        top_n_values: int = 10,
        sample_size: Optional[int] = None,
        compute_correlations: bool = False
    ):
        """
        Initialize profiler.
        
        Args:
            top_n_values: Number of top values to capture per column
            sample_size: Sample size for large datasets (None = use all)
            compute_correlations: Whether to compute correlation matrix
        """
        self.top_n_values = top_n_values
        self.sample_size = sample_size
        self.compute_correlations = compute_correlations
    
    def profile(
        self,
        df: "pd.DataFrame",
        name: str = "dataset"
    ) -> DatasetProfile:
        """
        Profile a DataFrame.
        
        Args:
            df: DataFrame to profile
            name: Name for the dataset
            
        Returns:
            DatasetProfile with comprehensive statistics
        """
        if not HAS_PANDAS:
            raise ImportError("pandas is required for profiling")
        
        logger.info(f"Profiling dataset '{name}' ({len(df)} rows, {len(df.columns)} columns)")
        
        # Sample if needed
        if self.sample_size and len(df) > self.sample_size:
            logger.info(f"  Sampling {self.sample_size} rows from {len(df)}")
            df_sample = df.sample(n=self.sample_size, random_state=42)
        else:
            df_sample = df
        
        # Create dataset profile
        profile = DatasetProfile(
            name=name,
            row_count=len(df),
            column_count=len(df.columns),
            memory_usage_bytes=df.memory_usage(deep=True).sum(),
            memory_usage_mb=round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2)
        )
        
        # Compute data hash
        profile.data_hash = self._compute_hash(df_sample)
        
        # Count duplicates
        profile.duplicate_rows = df.duplicated().sum()
        profile.duplicate_percent = round(profile.duplicate_rows / len(df) * 100, 2) if len(df) > 0 else 0
        
        # Profile each column
        total_missing = 0
        for col in df.columns:
            col_profile = self._profile_column(df_sample, col)
            profile.columns[col] = col_profile
            total_missing += col_profile.missing_count
            
            # Count column types
            dtype_str = str(df[col].dtype).lower()
            if 'int' in dtype_str or 'float' in dtype_str:
                profile.numeric_columns += 1
            elif 'object' in dtype_str or 'string' in dtype_str:
                profile.string_columns += 1
            elif 'datetime' in dtype_str:
                profile.datetime_columns += 1
            elif 'bool' in dtype_str:
                profile.boolean_columns += 1
            else:
                profile.other_columns += 1
        
        # Calculate total missing
        total_cells = len(df) * len(df.columns)
        profile.total_missing = total_missing
        profile.total_missing_percent = round(total_missing / total_cells * 100, 2) if total_cells > 0 else 0
        
        # Generate warnings
        profile.warnings = self._generate_warnings(profile)
        
        logger.info(f"  Profiling complete: {profile.total_missing_percent}% missing, {profile.duplicate_rows} duplicates")
        
        return profile
    
    def _profile_column(self, df: "pd.DataFrame", col: str) -> ColumnProfile:
        """Profile a single column."""
        series = df[col]
        dtype = str(series.dtype)
        
        # Basic stats
        count = len(series)
        missing_count = series.isna().sum()
        missing_percent = round(missing_count / count * 100, 2) if count > 0 else 0
        
        # Unique values (on non-null)
        non_null = series.dropna()
        unique_count = non_null.nunique()
        unique_percent = round(unique_count / len(non_null) * 100, 2) if len(non_null) > 0 else 0
        
        profile = ColumnProfile(
            name=col,
            dtype=dtype,
            count=count,
            missing_count=missing_count,
            missing_percent=missing_percent,
            unique_count=unique_count,
            unique_percent=unique_percent
        )
        
        # Type-specific profiling
        if pd.api.types.is_bool_dtype(series):
            # Boolean columns - treat as categorical
            pass  # Just use top_values
        elif pd.api.types.is_numeric_dtype(series):
            self._profile_numeric(profile, non_null)
        elif pd.api.types.is_datetime64_any_dtype(series):
            self._profile_datetime(profile, non_null)
        else:
            self._profile_string(profile, non_null)
        
        # Top values
        if len(non_null) > 0:
            profile.top_values = self._get_top_values(non_null)
        
        # Infer semantic type
        profile.semantic_type = self._infer_semantic_type(col, series)
        
        return profile
    
    def _profile_numeric(self, profile: ColumnProfile, series: "pd.Series") -> None:
        """Add numeric-specific statistics."""
        if len(series) == 0:
            return
        
        profile.mean = round(float(series.mean()), 4)
        profile.std = round(float(series.std()), 4) if len(series) > 1 else 0
        profile.min = float(series.min())
        profile.max = float(series.max())
        profile.median = float(series.median())
        profile.q1 = float(series.quantile(0.25))
        profile.q3 = float(series.quantile(0.75))
        
        # Skewness and kurtosis
        if len(series) > 2:
            try:
                profile.skewness = round(float(series.skew()), 4)
                profile.kurtosis = round(float(series.kurtosis()), 4)
            except Exception:
                pass
        
        # Zeros and negatives
        profile.zeros_count = int((series == 0).sum())
        profile.negative_count = int((series < 0).sum())
    
    def _profile_datetime(self, profile: ColumnProfile, series: "pd.Series") -> None:
        """Add datetime-specific statistics."""
        if len(series) == 0:
            return
        
        profile.min_date = str(series.min())
        profile.max_date = str(series.max())
        
        date_range = series.max() - series.min()
        profile.date_range_days = date_range.days if hasattr(date_range, 'days') else None
    
    def _profile_string(self, profile: ColumnProfile, series: "pd.Series") -> None:
        """Add string-specific statistics."""
        if len(series) == 0:
            return
        
        try:
            # Convert to string and compute lengths
            str_series = series.astype(str)
            lengths = str_series.str.len()
            
            profile.min_length = int(lengths.min())
            profile.max_length = int(lengths.max())
            profile.avg_length = round(float(lengths.mean()), 2)
            profile.empty_string_count = int((str_series == '').sum())
        except Exception:
            # Handle cases where string conversion fails
            pass
    
    def _get_top_values(self, series: "pd.Series") -> List[Dict[str, Any]]:
        """Get top N most frequent values."""
        value_counts = series.value_counts().head(self.top_n_values)
        
        top_values = []
        for value, count in value_counts.items():
            top_values.append({
                "value": str(value)[:100],  # Truncate long values
                "count": int(count),
                "percent": round(count / len(series) * 100, 2)
            })
        
        return top_values
    
    def _infer_semantic_type(self, col_name: str, series: "pd.Series") -> str:
        """Infer semantic type from column name and values."""
        col_lower = col_name.lower()
        
        # Common patterns
        patterns = {
            "id": ["id", "_id", "key", "code"],
            "email": ["email", "mail", "e_mail"],
            "phone": ["phone", "tel", "mobile", "cell"],
            "name": ["name", "first_name", "last_name", "full_name"],
            "address": ["address", "street", "city", "state", "zip", "postal", "country"],
            "date": ["date", "time", "timestamp", "created", "updated", "at"],
            "price": ["price", "cost", "amount", "total", "fee", "charge"],
            "quantity": ["qty", "quantity", "count", "num", "number"],
            "category": ["category", "type", "class", "group", "segment"],
            "status": ["status", "state", "flag", "is_", "has_"],
            "url": ["url", "link", "href", "website"],
            "description": ["description", "desc", "comment", "note", "text"]
        }
        
        for semantic_type, keywords in patterns.items():
            for keyword in keywords:
                if keyword in col_lower:
                    return semantic_type
        
        # Fallback based on dtype
        if pd.api.types.is_numeric_dtype(series):
            return "numeric"
        elif pd.api.types.is_datetime64_any_dtype(series):
            return "datetime"
        elif pd.api.types.is_bool_dtype(series):
            return "boolean"
        else:
            return "text"
    
    def _compute_hash(self, df: "pd.DataFrame") -> str:
        """Compute hash of DataFrame for change detection."""
        try:
            # Hash based on shape and sample of values
            hash_input = f"{df.shape}_{df.columns.tolist()}_{df.head(10).values.tobytes()}"
            return hashlib.md5(hash_input.encode()).hexdigest()[:12]
        except Exception:
            return None
    
    def _generate_warnings(self, profile: DatasetProfile) -> List[str]:
        """Generate warnings based on profile."""
        warnings = []
        
        # High missing data warning
        if profile.total_missing_percent > 20:
            warnings.append(f"High missing data: {profile.total_missing_percent}% of values are missing")
        
        # High duplicate warning
        if profile.duplicate_percent > 10:
            warnings.append(f"High duplicate rows: {profile.duplicate_percent}% duplicates detected")
        
        # Column-specific warnings
        for col_name, col_profile in profile.columns.items():
            # High cardinality in potential ID column
            if col_profile.unique_percent > 95 and 'id' not in col_name.lower():
                warnings.append(f"Column '{col_name}' has very high cardinality ({col_profile.unique_percent}%)")
            
            # Low cardinality numeric (might be categorical)
            if col_profile.unique_count < 20 and 'int' in col_profile.dtype.lower():
                warnings.append(f"Numeric column '{col_name}' has only {col_profile.unique_count} unique values (consider as categorical)")
            
            # High skewness
            if col_profile.skewness and abs(col_profile.skewness) > 2:
                warnings.append(f"Column '{col_name}' is highly skewed (skewness: {col_profile.skewness})")
            
            # High missing in single column
            if col_profile.missing_percent > 50:
                warnings.append(f"Column '{col_name}' has {col_profile.missing_percent}% missing values")
        
        return warnings
    
    def profile_quick(self, df: "pd.DataFrame", name: str = "dataset") -> Dict[str, Any]:
        """
        Quick profile - basic stats only.
        
        Args:
            df: DataFrame to profile
            name: Dataset name
            
        Returns:
            Dictionary with basic profile
        """
        if not HAS_PANDAS:
            raise ImportError("pandas is required for profiling")
        
        return {
            "name": name,
            "rows": len(df),
            "columns": len(df.columns),
            "memory_mb": round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
            "missing_percent": round(df.isna().sum().sum() / (len(df) * len(df.columns)) * 100, 2),
            "duplicate_rows": df.duplicated().sum(),
            "column_types": df.dtypes.astype(str).value_counts().to_dict(),
            "columns": list(df.columns)
        }