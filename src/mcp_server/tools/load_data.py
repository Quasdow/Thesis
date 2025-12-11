"""
Load Data Tool
==============
MCP tool for loading data from various formats.

Supports: CSV, Excel, JSON, XML, Parquet
"""

from typing import Dict, Any, Optional, List
import logging

logger = logging.getLogger(__name__)


def validate_load_parameters(
    file_path: str,
    format_type: Optional[str],
    supported_formats: List[str]
) -> tuple[bool, str]:
    """
    Validate load_data parameters.
    
    Args:
        file_path: Path to file
        format_type: Format type override
        supported_formats: List of supported format types
        
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not file_path:
        return False, "file_path is required"
    
    if format_type and format_type not in supported_formats:
        return False, f"Unsupported format: {format_type}. Supported: {supported_formats}"
    
    return True, ""


def format_load_result(
    result: Dict[str, Any],
    format_type: str = "markdown"
) -> str:
    """
    Format load result for display.
    
    Args:
        result: Load result dictionary
        format_type: Output format (markdown, json, text)
        
    Returns:
        Formatted string
    """
    if format_type == "json":
        import json
        return json.dumps(result, indent=2, default=str)
    
    if not result.get("success"):
        return f"## [X] Load Failed\n\n**Error:** {result.get('error', 'Unknown error')}"
    
    # Markdown format
    output = "## [OK] Data Loaded Successfully\n\n"
    
    # File info
    output += "### File Information\n\n"
    output += f"- **File:** {result.get('file_path', 'N/A')}\n"
    output += f"- **Format:** {result.get('format', 'N/A')}\n"
    output += f"- **Load Time:** {result.get('load_time_seconds', 0):.3f}s\n"
    
    # Shape
    output += f"\n### Data Shape\n\n"
    output += f"- **Rows:** {result.get('row_count', 0):,}\n"
    output += f"- **Columns:** {result.get('column_count', 0)}\n"
    
    if result.get('file_size_bytes'):
        size_mb = result['file_size_bytes'] / (1024 * 1024)
        output += f"- **File Size:** {size_mb:.2f} MB\n"
    
    # Schema
    schema = result.get('schema', {})
    columns = schema.get('columns', [])
    
    if columns:
        output += f"\n### Schema ({len(columns)} columns)\n\n"
        output += "| Column | Type | Non-Null | Null % |\n"
        output += "|--------|------|----------|--------|\n"
        
        for col in columns[:20]:  # Limit to 20 columns
            output += f"| {col.get('name', 'N/A')} "
            output += f"| {col.get('dtype', 'N/A')} "
            output += f"| {col.get('non_null_count', 0):,} "
            output += f"| {col.get('null_percentage', 0):.1f}% |\n"
        
        if len(columns) > 20:
            output += f"\n*... and {len(columns) - 20} more columns*\n"
    
    # Sample data
    sample_values = schema.get('sample_values', {})
    if sample_values:
        output += f"\n### Sample Values\n\n"
        for col, values in list(sample_values.items())[:5]:
            vals_str = ", ".join(str(v)[:30] for v in values[:3])
            output += f"- **{col}:** {vals_str}...\n"
    
    # Metadata
    metadata = result.get('metadata', {})
    if metadata:
        output += f"\n### Metadata\n\n"
        for key, value in metadata.items():
            if key not in ['options_used', 'all_sheets_data']:
                output += f"- **{key}:** {value}\n"
    
    return output


def format_supported_formats(formats: Dict[str, Dict[str, Any]]) -> str:
    """
    Format supported formats for display.
    
    Args:
        formats: Dict of format info
        
    Returns:
        Formatted string
    """
    output = "## Supported Data Formats\n\n"
    output += "| Format | Extensions | Description |\n"
    output += "|--------|------------|-------------|\n"
    
    for format_type, info in formats.items():
        exts = ", ".join(info.get("extensions", []))
        desc = info.get("description", "")[:50]
        output += f"| {info.get('name', format_type)} | {exts} | {desc} |\n"
    
    output += "\n### Usage Examples\n\n"
    output += "```\n"
    output += "# Load CSV\n"
    output += "load_data(file_path=\"data.csv\")\n\n"
    output += "# Load Excel with specific sheet\n"
    output += "load_data(file_path=\"report.xlsx\", sheet_name=\"Sales\")\n\n"
    output += "# Load JSON Lines\n"
    output += "load_data(file_path=\"events.jsonl\", lines=True)\n\n"
    output += "# Load Parquet with column selection\n"
    output += "load_data(file_path=\"data.parquet\", columns=[\"id\", \"name\"])\n"
    output += "```\n"
    
    return output


def format_preview(preview: Dict[str, Any]) -> str:
    """
    Format data preview for display.
    
    Args:
        preview: Preview dictionary
        
    Returns:
        Formatted string
    """
    if "error" in preview:
        return f"## [X] Preview Failed\n\n**Error:** {preview['error']}"
    
    output = "## Data Preview\n\n"
    
    # File info
    output += f"**File:** {preview.get('file', 'N/A')}\n"
    output += f"**Format:** {preview.get('format', 'N/A')}\n"
    output += f"**Shape:** {preview.get('shape', {}).get('rows', 0):,} rows x "
    output += f"{preview.get('shape', {}).get('columns', 0)} columns\n"
    output += f"**Load Time:** {preview.get('load_time_seconds', 0):.3f}s\n\n"
    
    # Column types
    output += "### Columns\n\n"
    dtypes = preview.get('dtypes', {})
    for col, dtype in list(dtypes.items())[:10]:
        output += f"- `{col}` ({dtype})\n"
    
    if len(dtypes) > 10:
        output += f"- *... and {len(dtypes) - 10} more*\n"
    
    # Sample data
    sample_data = preview.get('sample_data', [])
    if sample_data:
        output += "\n### Sample Data\n\n"
        
        # Create table header
        columns = list(sample_data[0].keys())[:6]  # Max 6 columns
        output += "| " + " | ".join(columns) + " |\n"
        output += "|" + "|".join(["---"] * len(columns)) + "|\n"
        
        # Add rows
        for row in sample_data[:5]:
            values = [str(row.get(c, ""))[:20] for c in columns]
            output += "| " + " | ".join(values) + " |\n"
    
    return output