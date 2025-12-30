"""
SQL Data Loader
===============
Loader for SQL schema files.
Parses SQL CREATE TABLE statements and extracts schema information.
"""
import re
import logging
from pathlib import Path
from typing import Dict, Any, Optional, Union, List, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class Column:
    """SQL Column definition"""
    name: str
    dtype: str
    nullable: bool = True
    constraints: List[str] = None
    
    def __post_init__(self):
        if self.constraints is None:
            self.constraints = []


@dataclass
class Table:
    """SQL Table definition"""
    name: str
    columns: List[Column]
    primary_key: Optional[str] = None
    indexes: List[str] = None
    
    def __post_init__(self):
        if self.indexes is None:
            self.indexes = []


class SQLParser:
    """Parse SQL DDL statements"""
    
    # SQL type to Python/Pandas dtype mapping
    SQL_TYPE_MAP = {
        # Integer types
        'int': 'int64',
        'integer': 'int64',
        'tinyint': 'int32',
        'smallint': 'int32',
        'mediumint': 'int32',
        'bigint': 'int64',
        'long': 'int64',
        
        # Decimal types
        'decimal': 'float64',
        'numeric': 'float64',
        'float': 'float64',
        'double': 'float64',
        'real': 'float32',
        
        # String types
        'varchar': 'object',
        'char': 'object',
        'text': 'object',
        'string': 'object',
        'clob': 'object',
        
        # Date/Time types
        'date': 'datetime64',
        'time': 'datetime64',
        'timestamp': 'datetime64',
        'datetime': 'datetime64',
        'year': 'int32',
        
        # Boolean
        'boolean': 'bool',
        'bool': 'bool',
        
        # Binary
        'blob': 'object',
        'binary': 'object',
        'bytea': 'object',
        
        # JSON
        'json': 'object',
        'jsonb': 'object',
        
        # UUID
        'uuid': 'object',
        
        # Default
        'default': 'object'
    }
    
    @staticmethod
    def normalize_dtype(sql_dtype: str) -> str:
        """
        Map SQL data type to pandas dtype.
        
        Args:
            sql_dtype: SQL data type (e.g., 'VARCHAR(100)', 'INT')
            
        Returns:
            Pandas dtype (e.g., 'object', 'int64')
        """
        # Remove parentheses and extra spaces
        dtype_clean = re.sub(r'\([^)]*\)', '', sql_dtype.strip()).lower()
        
        # Check exact match first
        if dtype_clean in SQLParser.SQL_TYPE_MAP:
            return SQLParser.SQL_TYPE_MAP[dtype_clean]
        
        # Check partial match (e.g., 'varchar' in 'varchar(100)')
        for sql_type, pandas_type in SQLParser.SQL_TYPE_MAP.items():
            if sql_type in dtype_clean:
                return pandas_type
        
        # Default
        return 'object'
    
    @staticmethod
    def parse_create_table(sql_text: str) -> List[Table]:
        """
        Parse CREATE TABLE statements.
        
        Args:
            sql_text: SQL DDL text
            
        Returns:
            List of Table objects
        """
        tables = []
        
        # Split by CREATE TABLE (case-insensitive)
        creates = re.finditer(
            r'CREATE\s+(?:TEMPORARY\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?[`"\']?(\w+)[`"\']?\s*\((.*?)\);',
            sql_text,
            re.IGNORECASE | re.DOTALL
        )
        
        for match in creates:
            table_name = match.group(1)
            columns_text = match.group(2)
            
            columns = SQLParser._parse_columns(columns_text)
            table = Table(name=table_name, columns=columns)
            tables.append(table)
            
            logger.debug(f"Parsed table: {table_name} with {len(columns)} columns")
        
        return tables
    
    @staticmethod
    def _parse_columns(columns_text: str) -> List[Column]:
        """
        Parse column definitions from CREATE TABLE body.
        
        Args:
            columns_text: Text between ( and )
            
        Returns:
            List of Column objects
        """
        columns = []
        
        # Split by comma, but not inside parentheses
        depth = 0
        current_col = []
        
        for char in columns_text:
            if char == '(':
                depth += 1
            elif char == ')':
                depth -= 1
            elif char == ',' and depth == 0:
                col_def = ''.join(current_col).strip()
                if col_def and not col_def.upper().startswith(('PRIMARY', 'FOREIGN', 'UNIQUE', 'INDEX')):
                    col = SQLParser._parse_column(col_def)
                    if col:
                        columns.append(col)
                current_col = []
                continue
            
            current_col.append(char)
        
        # Don't forget last column
        if current_col:
            col_def = ''.join(current_col).strip()
            if col_def and not col_def.upper().startswith(('PRIMARY', 'FOREIGN', 'UNIQUE', 'INDEX')):
                col = SQLParser._parse_column(col_def)
                if col:
                    columns.append(col)
        
        return columns
    
    @staticmethod
    def _parse_column(col_def: str) -> Optional[Column]:
        """
        Parse single column definition.
        
        Args:
            col_def: Column definition (e.g., "id INT PRIMARY KEY")
            
        Returns:
            Column object or None
        """
        parts = col_def.strip().split()
        
        if len(parts) < 2:
            return None
        
        col_name = parts[0].strip('`"')
        col_type = parts[1]
        
        # Check for NOT NULL
        nullable = 'NOT NULL' not in col_def.upper()
        
        # Extract constraints
        constraints = []
        if 'PRIMARY KEY' in col_def.upper():
            constraints.append('PRIMARY KEY')
        if 'UNIQUE' in col_def.upper():
            constraints.append('UNIQUE')
        if 'NOT NULL' in col_def.upper():
            constraints.append('NOT NULL')
        if 'DEFAULT' in col_def.upper():
            constraints.append('DEFAULT')
        
        # Map to pandas dtype
        pandas_dtype = SQLParser.normalize_dtype(col_type)
        
        return Column(
            name=col_name,
            dtype=pandas_dtype,
            nullable=nullable,
            constraints=constraints
        )
    
    @staticmethod
    def extract_schema(sql_text: str) -> Dict[str, Any]:
        """
        Extract complete schema from SQL text.
        
        Args:
            sql_text: SQL DDL text
            
        Returns:
            Schema dictionary
        """
        tables = SQLParser.parse_create_table(sql_text)
        
        schema = {
            "type": "sql_schema",
            "tables": {}
        }
        
        for table in tables:
            schema["tables"][table.name] = {
                "columns": [
                    {
                        "name": col.name,
                        "dtype": col.dtype,
                        "nullable": col.nullable,
                        "constraints": col.constraints
                    }
                    for col in table.columns
                ],
                "column_count": len(table.columns),
                "primary_key": table.primary_key,
                "indexes": table.indexes
            }
        
        return schema


class SQLFileLoader:
    """Load SQL schema files"""
    
    SUPPORTED_EXTENSIONS = ['.sql']
    FORMAT_NAME = "SQL"
    
    @staticmethod
    def load(file_path: Union[str, Path]) -> Dict[str, Any]:
        """
        Load SQL schema file.
        
        Args:
            file_path: Path to SQL file
            
        Returns:
            Dictionary with schema information
        """
        path = Path(file_path)
        
        if not path.exists():
            return {
                "success": False,
                "error": f"File not found: {file_path}"
            }
        
        if not path.suffix.lower() == '.sql':
            return {
                "success": False,
                "error": f"Not a SQL file: {file_path}"
            }
        
        try:
            # Read SQL file
            with open(path, 'r', encoding='utf-8') as f:
                sql_text = f.read()
            
            if not sql_text.strip():
                return {
                    "success": False,
                    "error": "SQL file is empty"
                }
            
            # Parse schema
            schema = SQLParser.extract_schema(sql_text)
            
            if not schema.get("tables"):
                return {
                    "success": False,
                    "error": "No CREATE TABLE statements found in SQL file"
                }
            
            # Build result
            result = {
                "success": True,
                "file": str(path),
                "format": SQLFileLoader.FORMAT_NAME,  # ✅ FIXED: Use class name instead of self
                "schema": schema,
                "tables": list(schema["tables"].keys()),
                "table_count": len(schema["tables"]),
                "total_columns": sum(
                    len(t.get("columns", []))
                    for t in schema["tables"].values()
                )
            }
            
            logger.info(
                f"[SQLLoader] Loaded {result['table_count']} tables "
                f"with {result['total_columns']} columns"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"[SQLLoader] Error loading: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    @staticmethod
    def to_dataframe_schema(sql_schema: Dict[str, Any]) -> Dict[str, Any]:
        """
        Convert SQL schema to DataFrame-compatible format.
        
        Args:
            sql_schema: SQL schema from extract_schema
            
        Returns:
            DataFrame-compatible schema
        """
        # Flatten all columns from all tables
        all_columns = []
        
        for table_name, table_info in sql_schema.get("tables", {}).items():
            for col in table_info.get("columns", []):
                # Create a column entry
                col_entry = {
                    "name": col["name"],
                    "dtype": col["dtype"],
                    "table": table_name,
                    "nullable": col.get("nullable", True),
                    "constraints": col.get("constraints", [])
                }
                all_columns.append(col_entry)
        
        return {
            "columns": all_columns,
            "column_count": len(all_columns),
            "row_count": 0,  # SQL schema doesn't have rows
            "file_format": "sql_schema",
            "source_type": "database_schema"
        }