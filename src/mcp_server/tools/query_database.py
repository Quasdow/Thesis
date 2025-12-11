"""
Query Database Tool
===================
MCP tool for executing SQL queries across multiple database types.

Supports: PostgreSQL, MySQL, MariaDB, SQLite, SQL Server, Oracle
"""

from typing import Dict, Any, Optional, List
import logging
import json

logger = logging.getLogger(__name__)


def validate_query_database_parameters(
    dsn: Optional[str],
    connection_name: Optional[str],
    query: str,
    supported_databases: List[str]
) -> tuple[bool, str]:
    """
    Validate query_database parameters.
    
    Args:
        dsn: Database Source Name
        connection_name: Named connection
        query: SQL query
        supported_databases: List of supported database types
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not dsn and not connection_name:
        return False, "Either 'dsn' or 'connection_name' must be provided"
    
    if not query or not query.strip():
        return False, "Query cannot be empty"
    
    return True, ""


def format_query_result(
    result: Dict[str, Any],
    format_type: str = "markdown"
) -> str:
    """
    Format query result for display.
    
    Args:
        result: Query result dictionary
        format_type: Output format (markdown, json, text)
        
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(result, indent=2, default=str)
    
    if not result.get("success"):
        return f"## [X] Query Failed\n\n**Error:** {result.get('error', 'Unknown error')}"
    
    # Markdown format
    output = "## [OK] Query Executed Successfully\n\n"
    
    # Query info
    output += "### Query Information\n\n"
    output += f"- **Database:** {result.get('database_type', 'N/A')}\n"
    output += f"- **Execution Time:** {result.get('execution_time_seconds', 0):.4f}s\n"
    
    # Results
    if result.get("row_count", 0) > 0:
        output += f"- **Rows Returned:** {result['row_count']:,}\n"
        
        if result.get("data_truncated"):
            output += f"- **Note:** Results truncated (showing first 100 rows)\n"
        
        # Column info
        columns = result.get("columns", [])
        if columns:
            output += f"\n### Columns ({len(columns)})\n\n"
            output += ", ".join(f"`{col}`" for col in columns[:20])
            if len(columns) > 20:
                output += f", ... ({len(columns) - 20} more)"
            output += "\n"
        
        # Data preview
        data = result.get("data", [])
        if data:
            output += f"\n### Data Preview\n\n"
            
            # Create table header
            display_cols = columns[:8]  # Max 8 columns for display
            output += "| " + " | ".join(display_cols) + " |\n"
            output += "|" + "|".join(["---"] * len(display_cols)) + "|\n"
            
            # Add rows (max 10)
            for row in data[:10]:
                values = []
                for col in display_cols:
                    val = str(row.get(col, ""))[:30]  # Truncate long values
                    values.append(val)
                output += "| " + " | ".join(values) + " |\n"
            
            if len(data) > 10:
                output += f"\n*... and {len(data) - 10} more rows*\n"
    
    elif result.get("affected_rows", 0) > 0:
        output += f"- **Rows Affected:** {result['affected_rows']:,}\n"
    else:
        output += "- **Result:** Query executed (no rows returned)\n"
    
    # Warnings
    warnings = result.get("warnings", [])
    if warnings:
        output += "\n### Warnings\n\n"
        for warning in warnings:
            output += f"- ⚠️ {warning}\n"
    
    return output


def format_database_info(
    info: Dict[str, Any],
    format_type: str = "markdown"
) -> str:
    """
    Format database info for display.
    
    Args:
        info: Database info dictionary
        format_type: Output format
        
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(info, indent=2, default=str)
    
    if not info:
        return "## [X] Failed to get database info"
    
    output = "## Database Information\n\n"
    
    output += f"- **Type:** {info.get('db_type', 'N/A')}\n"
    output += f"- **Version:** {info.get('version', 'N/A')}\n"
    output += f"- **Database:** {info.get('database_name', 'N/A')}\n"
    
    if info.get("schema_name"):
        output += f"- **Schema:** {info['schema_name']}\n"
    
    if info.get("size_bytes"):
        size_mb = info['size_bytes'] / (1024 * 1024)
        output += f"- **Size:** {size_mb:.2f} MB\n"
    
    if info.get("charset"):
        output += f"- **Charset:** {info['charset']}\n"
    
    # Server info
    server_info = info.get("server_info", {})
    if server_info:
        output += "\n### Server Information\n\n"
        for key, value in server_info.items():
            if value:
                output += f"- **{key}:** {value}\n"
    
    # Tables summary
    table_count = info.get("table_count", 0)
    if table_count > 0:
        output += f"\n### Tables ({table_count})\n\n"
        
        # Show first 20 tables
        tables = info.get("tables", [])
        for table in tables[:20]:
            if isinstance(table, dict):
                name = table.get("name", "Unknown")
                row_count = table.get("row_count")
                if row_count:
                    output += f"- `{name}` ({row_count:,} rows)\n"
                else:
                    output += f"- `{name}`\n"
            else:
                output += f"- `{table}`\n"
        
        if table_count > 20:
            output += f"\n*... and {table_count - 20} more tables*\n"
    
    return output


def format_table_schema(
    table_info: Dict[str, Any],
    format_type: str = "markdown"
) -> str:
    """
    Format table schema for display.
    
    Args:
        table_info: Table info dictionary
        format_type: Output format
        
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(table_info, indent=2, default=str)
    
    if not table_info:
        return "## [X] Failed to get table schema"
    
    output = f"## Table: {table_info.get('name', 'Unknown')}\n\n"
    
    if table_info.get("schema"):
        output += f"- **Schema:** {table_info['schema']}\n"
    
    if table_info.get("row_count"):
        output += f"- **Rows:** {table_info['row_count']:,}\n"
    
    if table_info.get("size_bytes"):
        size_mb = table_info['size_bytes'] / (1024 * 1024)
        output += f"- **Size:** {size_mb:.2f} MB\n"
    
    # Columns
    columns = table_info.get("columns", [])
    if columns:
        output += f"\n### Columns ({len(columns)})\n\n"
        output += "| Column | Type | Nullable | Default |\n"
        output += "|--------|------|----------|----------|\n"
        
        for col in columns:
            name = col.get("name", "N/A")
            dtype = col.get("type", "N/A")
            nullable = "✓" if col.get("nullable") else "✗"
            default = str(col.get("default", ""))[:20] or "-"
            output += f"| `{name}` | {dtype} | {nullable} | {default} |\n"
    
    # Primary Key
    pk = table_info.get("primary_key", [])
    if pk:
        output += f"\n### Primary Key\n\n"
        output += ", ".join(f"`{col}`" for col in pk) + "\n"
    
    # Foreign Keys
    fks = table_info.get("foreign_keys", [])
    if fks:
        output += f"\n### Foreign Keys ({len(fks)})\n\n"
        for fk in fks:
            output += f"- `{fk.get('column')}` → {fk.get('references_table')}.{fk.get('references_column')}\n"
    
    # Indexes
    indexes = table_info.get("indexes", [])
    if indexes:
        output += f"\n### Indexes ({len(indexes)})\n\n"
        for idx in indexes[:10]:
            unique = " (unique)" if idx.get("unique") else ""
            output += f"- `{idx.get('name')}` on `{idx.get('column')}`{unique}\n"
        
        if len(indexes) > 10:
            output += f"\n*... and {len(indexes) - 10} more indexes*\n"
    
    return output


def format_connection_test(
    result: Dict[str, Any],
    format_type: str = "markdown"
) -> str:
    """
    Format connection test result.
    
    Args:
        result: Test result dictionary
        format_type: Output format
        
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(result, indent=2, default=str)
    
    success = result.get("success", False)
    status = "[OK]" if success else "[X]"
    
    output = f"## {status} Connection Test\n\n"
    output += f"- **Status:** {'Connected' if success else 'Failed'}\n"
    output += f"- **Database Type:** {result.get('db_type', 'N/A')}\n"
    output += f"- **Host:** {result.get('host', 'N/A')}\n"
    output += f"- **Database:** {result.get('database', 'N/A')}\n"
    output += f"- **Message:** {result.get('message', 'N/A')}\n"
    
    if success:
        if result.get("version"):
            output += f"- **Version:** {result['version']}\n"
        if result.get("table_count"):
            output += f"- **Tables:** {result['table_count']}\n"
    
    return output


def format_supported_databases(
    databases: Dict[str, Dict[str, Any]]
) -> str:
    """
    Format supported databases info.
    
    Args:
        databases: Dict of database info
        
    Returns:
        Formatted string
    """
    output = "## Supported Databases\n\n"
    output += "| Database | Default Port | DSN Schemes | Driver |\n"
    output += "|----------|--------------|-------------|--------|\n"
    
    for db_type, info in databases.items():
        port = info.get("default_port", "N/A")
        schemes = ", ".join(info.get("dsn_schemes", [])[:3])
        driver = info.get("connector_class", "N/A")
        output += f"| {db_type} | {port} | {schemes} | {driver} |\n"
    
    output += "\n### DSN Examples\n\n"
    output += "```\n"
    output += "# PostgreSQL\n"
    output += "postgresql://user:password@localhost:5432/mydb\n\n"
    output += "# MySQL\n"
    output += "mysql://user:password@localhost:3306/mydb\n\n"
    output += "# SQLite\n"
    output += "sqlite:///path/to/database.db\n"
    output += "sqlite:///:memory:\n\n"
    output += "# SQL Server\n"
    output += "mssql+pyodbc://user:password@localhost:1433/mydb?driver=ODBC+Driver+17\n\n"
    output += "# Oracle\n"
    output += "oracle://user:password@localhost:1521/service_name\n"
    output += "```\n"
    
    return output