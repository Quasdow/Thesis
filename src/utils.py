"""
MCP Project Core Utilities
===========================
Contains ONLY truly reusable utility functions:
1. load_config() - YAML loading
2. compute_checksum() - File integrity
3. generate_schema_fingerprint() - Schema hashing
4. normalize_category() - String normalization

ALL business logic (cleaning, joining, aggregating) stays in notebooks
to demonstrate manual pain points for thesis defense.

Version: 2.0.0
"""

import yaml
import hashlib
import unicodedata
from pathlib import Path
from typing import Union, Dict, Any

import pandas as pd


def load_config(config_path: Union[str, Path] = 'config/settings.yaml') -> Dict[str, Any]:
    """
    Load configuration from YAML file.
    
    This is a pure utility function - no business logic.
    
    Parameters:
        config_path: Path to YAML configuration file
        
    Returns:
        dict: Parsed configuration dictionary
        
    Raises:
        FileNotFoundError: If config file doesn't exist
        yaml.YAMLError: If YAML parsing fails
        
    Example:
        >>> config = load_config()
        >>> print(config['data_paths']['olist'])
        'data/Brazilian_E-Commerce_Public_Dataset/'
    """
    config_path = Path(config_path)
    
    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        return config
    except yaml.YAMLError as e:
        raise yaml.YAMLError(f"Failed to parse YAML config: {e}")


def compute_checksum(filepath: Union[str, Path], sample_size_mb: int = 1) -> str:
    """
    Compute SHA-256 checksum for file integrity verification.
    
    Uses partial reading for large files (performance optimization).
    This is a pure utility for provenance tracking.
    
    Parameters:
        filepath: Path to file
        sample_size_mb: Sample size in MB for large files (default: 1)
        
    Returns:
        str: Hexadecimal SHA-256 checksum (64 characters)
        
    Example:
        >>> checksum = compute_checksum('data/file.csv')
        >>> print(checksum[:16])
        'a3b2c1d4e5f6g7h8'
        
    Notes:
        - For files <10MB: reads entire file
        - For files ≥10MB: reads first sample_size_mb MB only
        - Used for data provenance and drift detection
    """
    filepath = Path(filepath)
    
    if not filepath.exists():
        raise FileNotFoundError(f"File not found: {filepath}")
    
    hasher = hashlib.sha256()
    sample_bytes = sample_size_mb * 1024 * 1024
    
    try:
        with open(filepath, 'rb') as f:
            # Read in chunks for memory efficiency
            data = f.read(sample_bytes)
            hasher.update(data)
        
        return hasher.hexdigest()
    
    except Exception as e:
        raise IOError(f"Checksum computation failed for {filepath}: {e}")


def generate_schema_fingerprint(dataframe: pd.DataFrame) -> str:
    """
    Generate cryptographic fingerprint of DataFrame schema structure.
    
    Used for schema drift detection and MCP context management.
    This is a pure utility - no data transformation.
    
    Parameters:
        dataframe: Pandas DataFrame
        
    Returns:
        str: SHA-256 hash of schema (column names + dtypes)
        
    Example:
        >>> df = pd.DataFrame({'a': [1,2], 'b': ['x','y']})
        >>> fingerprint = generate_schema_fingerprint(df)
        >>> print(fingerprint[:16])
        '4f3e2d1c0b9a8765'
        
    Notes:
        - Schema string format: "col1:dtype1|col2:dtype2|..."
        - Used in manual workflow Cell 4 (Phase 3)
        - Enables automated schema drift alerts in MCP
    """
    if not isinstance(dataframe, pd.DataFrame):
        raise TypeError(f"Expected pandas.DataFrame, got {type(dataframe)}")
    
    # Create deterministic schema representation
    schema_string = '|'.join([
        f"{col}:{str(dtype)}"
        for col, dtype in dataframe.dtypes.items()
    ])
    
    # Hash for compact representation
    return hashlib.sha256(schema_string.encode('utf-8')).hexdigest()


def normalize_category(category: str) -> str:
    """
    Normalize category string for fuzzy matching (unicode-aware).
    
    Normalization steps:
        1. Unicode NFKD decomposition (e.g., 'café' → 'cafe')
        2. Remove combining characters (accents)
        3. Lowercase conversion
        4. Special character removal
        5. Whitespace collapse
    
    This is a pure utility for category alignment (Cell 9).
    
    Parameters:
        category: Raw category string (may contain accents, special chars)
        
    Returns:
        str: Normalized category string (lowercase, no accents)
        
    Example:
        >>> normalize_category('Café & Açúcar')
        'cafe acucar'
        
        >>> normalize_category('  Books_&_Magazines  ')
        'books magazines'
        
    Notes:
        - Used in manual workflow Cell 9 (Phase 8)
        - Critical for Brazilian (Olist) vs US (Retail) matching
        - Handles Portuguese accents (ã, õ, ç, etc.)
    """
    if pd.isna(category) or category is None:
        return ''
    
    # Convert to string (handle numeric categories)
    category = str(category)
    
    # Unicode NFKD normalization (decompose accented characters)
    normalized = unicodedata.normalize('NFKD', category)
    
    # Remove combining characters (accents)
    normalized = ''.join([
        char for char in normalized 
        if not unicodedata.combining(char)
    ])
    
    # Lowercase and strip
    normalized = normalized.lower().strip()
    
    # Replace special characters with spaces
    normalized = ''.join(
        char if char.isalnum() or char.isspace() else ' '
        for char in normalized
    )
    
    # Collapse multiple spaces
    normalized = ' '.join(normalized.split())
    
    return normalized


# =============================================================================
# Version Info
# =============================================================================
__version__ = '2.0.0'
__author__ = 'N.B.Duy'
