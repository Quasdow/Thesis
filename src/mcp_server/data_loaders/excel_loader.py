"""
Excel Data Loader
=================
Loader for Excel files (.xlsx, .xls, .xlsm).

Requires: openpyxl (for .xlsx), xlrd (for .xls)
"""

import pandas as pd
import time
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, List

from .base import BaseDataLoader, LoadResult, SchemaInfo

logger = logging.getLogger(__name__)


class ExcelLoader(BaseDataLoader):
    """
    Loader for Microsoft Excel files.
    
    Features:
    - Support for .xlsx, .xls, .xlsm formats
    - Multi-sheet loading
    - Named range support
    - Header row detection
    - Formula evaluation
    """
    
    SUPPORTED_EXTENSIONS = ['.xlsx', '.xls', '.xlsm', '.xlsb']
    FORMAT_NAME = "Excel"
    
    # Default options
    DEFAULT_OPTIONS = {
        "sheet_name": 0,  # First sheet, or name, or list, or None for all
        "header": 0,  # Row index for header
        "skiprows": None,
        "usecols": None,
        "dtype": None,
        "na_values": ["", "NA", "N/A", "null", "NULL", "None", "#N/A", "#VALUE!"],
        "keep_default_na": True
    }
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize Excel loader."""
        super().__init__(options)
        self.options = {**self.DEFAULT_OPTIONS, **(options or {})}
        self._check_dependencies()
    
    def _check_dependencies(self):
        """Check if required libraries are installed."""
        try:
            import openpyxl
            self._has_openpyxl = True
        except ImportError:
            self._has_openpyxl = False
            logger.warning("openpyxl not installed. Install with: pip install openpyxl")
        
        try:
            import xlrd
            self._has_xlrd = True
        except ImportError:
            self._has_xlrd = False
            logger.warning("xlrd not installed. Install with: pip install xlrd")
    
    def load(self, file_path: Union[str, Path], **kwargs) -> LoadResult:
        """
        Load Excel file into DataFrame.
        
        Args:
            file_path: Path to Excel file
            **kwargs: Override options
                - sheet_name: Sheet to load (name, index, or list)
                - header: Row index for header (default: 0)
                - skiprows: Rows to skip
                - usecols: Columns to load
            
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
        if path.suffix.lower() in ['.xlsx', '.xlsm', '.xlsb'] and not self._has_openpyxl:
            return LoadResult(
                success=False,
                error="openpyxl required for .xlsx files. Install: pip install openpyxl",
                load_time_seconds=time.time() - start_time
            )
        
        if path.suffix.lower() == '.xls' and not self._has_xlrd:
            return LoadResult(
                success=False,
                error="xlrd required for .xls files. Install: pip install xlrd",
                load_time_seconds=time.time() - start_time
            )
        
        # Merge options
        load_options = {**self.options, **kwargs}
        
        try:
            # Determine engine
            engine = self._get_engine(path)
            
            logger.info(f"Loading Excel: {path.name}")
            
            # Build read_excel arguments
            read_args = {
                "io": path,
                "sheet_name": load_options.get("sheet_name", 0),
                "header": load_options.get("header", 0),
                "engine": engine,
                "na_values": load_options.get("na_values"),
                "keep_default_na": load_options.get("keep_default_na", True)
            }
            
            if load_options.get("skiprows"):
                read_args["skiprows"] = load_options["skiprows"]
            if load_options.get("usecols"):
                read_args["usecols"] = load_options["usecols"]
            if load_options.get("dtype"):
                read_args["dtype"] = load_options["dtype"]
            
            # Load data
            result = pd.read_excel(**read_args)
            
            load_time = time.time() - start_time
            
            # Handle multiple sheets
            if isinstance(result, dict):
                # Multiple sheets returned
                metadata = {
                    "loader": self.FORMAT_NAME,
                    "engine": engine,
                    "sheets_loaded": list(result.keys()),
                    "multi_sheet": True
                }
                
                # Combine sheets info
                schemas = {}
                total_rows = 0
                for sheet_name, df in result.items():
                    schemas[sheet_name] = self.extract_schema(df, path).to_dict()
                    schemas[sheet_name]["sheet_name"] = sheet_name
                    total_rows += len(df)
                
                logger.info(f"  [OK] Loaded {len(result)} sheets, {total_rows:,} total rows in {load_time:.2f}s")
                
                # Return first sheet as main DataFrame, others in metadata
                first_sheet = list(result.keys())[0]
                df = result[first_sheet]
                metadata["all_sheets_data"] = {k: v.to_dict('records') for k, v in result.items()}
                
                return LoadResult(
                    success=True,
                    dataframe=df,
                    schema=schemas,
                    metadata=metadata,
                    load_time_seconds=load_time
                )
            else:
                # Single sheet
                df = result
                schema_info = self.extract_schema(df, path)
                
                metadata = {
                    "loader": self.FORMAT_NAME,
                    "engine": engine,
                    "sheet_name": load_options.get("sheet_name", 0),
                    "multi_sheet": False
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
            logger.error(f"  [X] Excel load failed: {e}")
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
    
    def _get_engine(self, file_path: Path) -> str:
        """Determine the appropriate engine for the file type."""
        suffix = file_path.suffix.lower()
        
        if suffix in ['.xlsx', '.xlsm', '.xlsb']:
            return 'openpyxl'
        elif suffix == '.xls':
            return 'xlrd'
        else:
            return 'openpyxl'  # Default
    
    def get_sheet_names(self, file_path: Union[str, Path]) -> List[str]:
        """
        Get list of sheet names in Excel file.
        
        Args:
            file_path: Path to Excel file
            
        Returns:
            List of sheet names
        """
        path = Path(file_path)
        
        try:
            excel_file = pd.ExcelFile(path, engine=self._get_engine(path))
            return excel_file.sheet_names
        except Exception as e:
            logger.error(f"Failed to get sheet names: {e}")
            return []
    
    def load_all_sheets(self, file_path: Union[str, Path], **kwargs) -> Dict[str, LoadResult]:
        """
        Load all sheets from Excel file.
        
        Args:
            file_path: Path to Excel file
            **kwargs: Options for each sheet
            
        Returns:
            Dict mapping sheet names to LoadResults
        """
        path = Path(file_path)
        sheet_names = self.get_sheet_names(path)
        
        results = {}
        for sheet in sheet_names:
            results[sheet] = self.load(path, sheet_name=sheet, **kwargs)
        
        return results
    
    def load_named_range(
        self,
        file_path: Union[str, Path],
        range_name: str
    ) -> LoadResult:
        """
        Load a named range from Excel file.
        
        Note: This requires openpyxl and direct workbook access.
        
        Args:
            file_path: Path to Excel file
            range_name: Name of the defined range
            
        Returns:
            LoadResult with DataFrame
        """
        start_time = time.time()
        path = Path(file_path)
        
        if not self._has_openpyxl:
            return LoadResult(
                success=False,
                error="openpyxl required for named ranges",
                load_time_seconds=0
            )
        
        try:
            from openpyxl import load_workbook
            
            wb = load_workbook(path, data_only=True)
            
            if range_name not in wb.defined_names:
                return LoadResult(
                    success=False,
                    error=f"Named range '{range_name}' not found",
                    load_time_seconds=time.time() - start_time
                )
            
            # Get the range
            defined_range = wb.defined_names[range_name]
            
            # Parse destinations
            data = []
            for sheet_name, cell_range in defined_range.destinations:
                ws = wb[sheet_name]
                for row in ws[cell_range]:
                    data.append([cell.value for cell in row])
            
            # Convert to DataFrame (first row as header)
            if data:
                df = pd.DataFrame(data[1:], columns=data[0])
            else:
                df = pd.DataFrame()
            
            return LoadResult(
                success=True,
                dataframe=df,
                schema=self.extract_schema(df, path).to_dict(),
                metadata={
                    "loader": f"{self.FORMAT_NAME} (named range)",
                    "range_name": range_name
                },
                load_time_seconds=time.time() - start_time
            )
            
        except Exception as e:
            return LoadResult(
                success=False,
                error=str(e),
                load_time_seconds=time.time() - start_time
            )