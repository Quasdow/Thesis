"""
MCP Tool: suggest_visualization
===============================
Analyzes data and suggests appropriate visualization types.

Tool Name: suggest_visualization
Purpose: Help users choose the right chart type for their data

Author: MCP Analytics Server
Version: 2.4
"""

import json
import pandas as pd
from typing import Dict, Any, Optional, List
from pathlib import Path
import logging

# Import from visualization module
try:
    from ..visualization import ChartSuggester, suggest_charts
except ImportError:
    from visualization import ChartSuggester, suggest_charts

# Import data loaders
try:
    from ..data_loaders import LoaderFactory
except ImportError:
    try:
        from data_loaders import LoaderFactory
    except ImportError:
        LoaderFactory = None

logger = logging.getLogger(__name__)


# Tool schema for MCP
TOOL_SCHEMA = {
    "name": "suggest_visualization",
    "description": "Analyzes data columns and suggests appropriate chart types with confidence scores. Helps users choose the best visualization for their data.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "data_source": {
                "type": "string",
                "description": "Name of registered data source or path to data file (CSV, Parquet, Excel)"
            },
            "columns": {
                "type": "string",
                "description": "Comma-separated list of columns to analyze (optional, analyzes all if not specified)"
            },
            "purpose": {
                "type": "string",
                "enum": ["comparison", "trend", "distribution", "composition", "relationship"],
                "description": "Optional hint about analysis purpose to filter suggestions"
            },
            "max_suggestions": {
                "type": "integer",
                "default": 5,
                "description": "Maximum number of suggestions to return"
            },
            "output_format": {
                "type": "string",
                "enum": ["markdown", "json"],
                "default": "markdown",
                "description": "Output format"
            }
        },
        "required": ["data_source"]
    }
}


async def handle_suggest_visualization(args: Dict[str, Any]) -> str:
    """
    Handle the suggest_visualization MCP tool call.
    
    Args:
        args: Tool arguments containing:
            - data_source: Path or registered source name
            - columns: Optional comma-separated column list
            - purpose: Optional analysis purpose hint
            - max_suggestions: Maximum suggestions (default 5)
            - output_format: markdown or json
    
    Returns:
        Formatted string with chart suggestions
    """
    data_source = args.get("data_source", "")
    columns_str = args.get("columns", "")
    purpose = args.get("purpose")
    max_suggestions = args.get("max_suggestions", 5)
    output_format = args.get("output_format", "markdown")
    
    if not data_source:
        return "Error: data_source is required"
    
    try:
        # Load data
        df = _load_data(data_source)
        
        if df is None or df.empty:
            return f"Error: Could not load data from '{data_source}'"
        
        # Parse columns
        columns = None
        if columns_str:
            columns = [c.strip() for c in columns_str.split(",") if c.strip()]
            # Validate columns exist
            invalid = [c for c in columns if c not in df.columns]
            if invalid:
                return f"Error: Columns not found: {invalid}. Available: {list(df.columns)[:10]}"
        
        # Get suggestions
        suggester = ChartSuggester()
        suggestions = suggester.suggest(
            df=df,
            columns=columns,
            max_suggestions=max_suggestions,
            purpose=purpose
        )
        
        if not suggestions:
            return _format_no_suggestions(df, output_format)
        
        # Format output
        if output_format == "json":
            return json.dumps({
                "suggestions": [s.to_dict() for s in suggestions],
                "analyzed_columns": columns or list(df.columns),
                "row_count": len(df)
            }, indent=2)
        else:
            return _format_markdown(suggestions, df, columns, purpose)
    
    except Exception as e:
        logger.error(f"Error in suggest_visualization: {e}")
        return f"Error: {str(e)}"


def _load_data(source: str) -> Optional[pd.DataFrame]:
    """Load data from various sources"""
    
    # Check if it's a file path
    path = Path(source)
    if path.exists():
        if source.endswith('.csv'):
            return pd.read_csv(source, nrows=10000)  # Limit for analysis
        elif source.endswith('.parquet'):
            return pd.read_parquet(source)
        elif source.endswith('.xlsx') or source.endswith('.xls'):
            return pd.read_excel(source)
        elif source.endswith('.json'):
            return pd.read_json(source)
    
    # Try relative to project root
    # Common data directories
    possible_paths = [
        Path(f"data/{source}"),
        Path(f"data/Brazilian_E-Commerce_Public_Dataset/{source}"),
        Path(source)
    ]
    
    for p in possible_paths:
        if p.exists():
            if str(p).endswith('.csv'):
                return pd.read_csv(p, nrows=10000)
            elif str(p).endswith('.parquet'):
                return pd.read_parquet(p)
    
    # Try using LoaderFactory if available
    if LoaderFactory:
        try:
            factory = LoaderFactory()
            return factory.load(source)
        except:
            pass
    
    return None


def _format_no_suggestions(df: pd.DataFrame, output_format: str) -> str:
    """Format response when no suggestions available"""
    if output_format == "json":
        return json.dumps({
            "suggestions": [],
            "message": "Could not generate suggestions for this data",
            "columns": list(df.columns),
            "dtypes": {col: str(dtype) for col, dtype in df.dtypes.items()}
        }, indent=2)
    
    return f"""## No Chart Suggestions Available

The data structure doesn't match common visualization patterns.

**Available Columns:** {', '.join(df.columns[:10])}{'...' if len(df.columns) > 10 else ''}

**Tips:**
- Ensure you have at least one numeric column for values
- Ensure you have a categorical or datetime column for grouping
- Try specifying columns explicitly with the `columns` parameter
"""


def _format_markdown(
    suggestions: List,
    df: pd.DataFrame,
    columns: Optional[List[str]],
    purpose: Optional[str]
) -> str:
    """Format suggestions as markdown"""
    
    lines = ["## Visualization Suggestions\n"]
    
    # Summary
    lines.append(f"**Data:** {len(df):,} rows, {len(df.columns)} columns")
    if columns:
        lines.append(f"**Analyzed columns:** {', '.join(columns)}")
    if purpose:
        lines.append(f"**Purpose:** {purpose}")
    lines.append("")
    
    # Suggestions
    for i, s in enumerate(suggestions, 1):
        confidence_bar = "█" * int(s.confidence * 10) + "░" * (10 - int(s.confidence * 10))
        
        lines.append(f"### {i}. {s.chart_type.value.replace('_', ' ').title()} Chart")
        lines.append(f"**Confidence:** {confidence_bar} {s.confidence:.0%}")
        lines.append(f"**Reason:** {s.reason}")
        lines.append("")
        
        # Mapping
        mapping = []
        if s.x_column:
            mapping.append(f"X-axis: `{s.x_column}`")
        if s.y_column:
            mapping.append(f"Y-axis: `{s.y_column}`")
        if s.color_column:
            mapping.append(f"Color: `{s.color_column}`")
        
        if mapping:
            lines.append("**Column Mapping:**")
            for m in mapping:
                lines.append(f"- {m}")
            lines.append("")
        
        if s.recommended_title:
            lines.append(f"**Suggested Title:** \"{s.recommended_title}\"")
            lines.append("")
    
    # Next steps
    lines.append("---")
    lines.append("**Next Steps:**")
    lines.append("Use `generate_chart_code` tool with your preferred suggestion to get ready-to-run Python code.")
    lines.append("")
    lines.append("Example:")
    lines.append("```")
    if suggestions:
        s = suggestions[0]
        lines.append(f'generate_chart_code(chart_type="{s.chart_type.value}", x="{s.x_column}", y="{s.y_column}")')
    lines.append("```")
    
    return "\n".join(lines)


# Export
__all__ = ['handle_suggest_visualization', 'TOOL_SCHEMA']