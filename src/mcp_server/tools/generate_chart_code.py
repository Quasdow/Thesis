"""
MCP Tool: generate_chart_code
=============================
Generates Python visualization code from parameters.

Tool Name: generate_chart_code
Purpose: Generate ready-to-run Python code for creating charts

Author: MCP Analytics Server
Version: 2.4
"""

import json
from typing import Dict, Any, Optional
import logging

# Import from visualization module
try:
    from ..visualization import (
        VisualizationCodeGenerator, 
        ChartConfig, 
        PlotBackend,
        generate_chart_code as _generate
    )
except ImportError:
    from visualization import (
        VisualizationCodeGenerator, 
        ChartConfig, 
        PlotBackend,
        generate_chart_code as _generate
    )

logger = logging.getLogger(__name__)


# Tool schema for MCP
TOOL_SCHEMA = {
    "name": "generate_chart_code",
    "description": "Generates Python code for creating charts using Matplotlib or Plotly. Returns ready-to-run code.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "chart_type": {
                "type": "string",
                "enum": ["line", "bar", "horizontal_bar", "pie", "scatter", "histogram", "box", "heatmap", "area", "grouped_bar", "stacked_bar"],
                "description": "Type of chart to generate"
            },
            "data_source": {
                "type": "string",
                "description": "Path to data file (CSV, Parquet, Excel) or DataFrame variable name"
            },
            "x": {
                "type": "string",
                "description": "Column name for X-axis"
            },
            "y": {
                "type": "string",
                "description": "Column name for Y-axis (values)"
            },
            "color": {
                "type": "string",
                "description": "Optional column for color grouping"
            },
            "title": {
                "type": "string",
                "description": "Chart title"
            },
            "x_label": {
                "type": "string",
                "description": "X-axis label (defaults to column name)"
            },
            "y_label": {
                "type": "string",
                "description": "Y-axis label (defaults to column name)"
            },
            "aggregation": {
                "type": "string",
                "enum": ["sum", "mean", "count", "max", "min", "median"],
                "default": "sum",
                "description": "Aggregation function for grouping"
            },
            "top_n": {
                "type": "integer",
                "default": 10,
                "description": "Limit to top N values"
            },
            "sort_ascending": {
                "type": "boolean",
                "default": False,
                "description": "Sort in ascending order (default: descending)"
            },
            "save_path": {
                "type": "string",
                "description": "Optional path to save the chart image"
            },
            "backend": {
                "type": "string",
                "enum": ["matplotlib", "plotly"],
                "default": "matplotlib",
                "description": "Plotting library to use"
            },
            "figsize_width": {
                "type": "integer",
                "default": 12,
                "description": "Figure width in inches"
            },
            "figsize_height": {
                "type": "integer",
                "default": 6,
                "description": "Figure height in inches"
            },
            "palette": {
                "type": "string",
                "default": "viridis",
                "description": "Color palette (viridis, plasma, Set2, tab10, etc.)"
            },
            "output_format": {
                "type": "string",
                "enum": ["code", "markdown", "json"],
                "default": "markdown",
                "description": "Output format"
            }
        },
        "required": ["chart_type", "data_source", "x", "y"]
    }
}


async def handle_generate_chart_code(args: Dict[str, Any]) -> str:
    """
    Handle the generate_chart_code MCP tool call.
    
    Args:
        args: Tool arguments containing chart configuration
    
    Returns:
        Generated Python code formatted based on output_format
    """
    # Extract arguments
    chart_type = args.get("chart_type", "bar")
    data_source = args.get("data_source", "")
    x = args.get("x", "")
    y = args.get("y", "")
    color = args.get("color")
    title = args.get("title", "")
    x_label = args.get("x_label", "")
    y_label = args.get("y_label", "")
    aggregation = args.get("aggregation", "sum")
    top_n = args.get("top_n", 10)
    sort_ascending = args.get("sort_ascending", False)
    save_path = args.get("save_path")
    backend = args.get("backend", "matplotlib")
    figsize_width = args.get("figsize_width", 12)
    figsize_height = args.get("figsize_height", 6)
    palette = args.get("palette", "viridis")
    output_format = args.get("output_format", "markdown")
    
    # Validate required fields
    if not chart_type:
        return "Error: chart_type is required"
    if not data_source:
        return "Error: data_source is required"
    if not x:
        return "Error: x (column name) is required"
    if not y and chart_type not in ["histogram"]:
        return "Error: y (column name) is required for this chart type"
    
    try:
        # Create config
        config = ChartConfig(
            chart_type=chart_type,
            x_column=x,
            y_column=y,
            color_column=color,
            title=title or f"{y} by {x}",
            x_label=x_label or x,
            y_label=y_label or y,
            figsize=(figsize_width, figsize_height),
            palette=palette,
            save_path=save_path,
            aggregation=aggregation,
            top_n=top_n,
            ascending=sort_ascending
        )
        
        # Select backend
        plot_backend = PlotBackend.PLOTLY if backend == "plotly" else PlotBackend.MATPLOTLIB
        
        # Generate code
        generator = VisualizationCodeGenerator()
        code = generator.generate(config, data_source, plot_backend)
        
        # Format output
        if output_format == "code":
            return code
        elif output_format == "json":
            return json.dumps({
                "code": code,
                "config": {
                    "chart_type": chart_type,
                    "data_source": data_source,
                    "x": x,
                    "y": y,
                    "color": color,
                    "title": config.title,
                    "backend": backend
                }
            }, indent=2)
        else:
            return _format_markdown(code, config, backend, data_source)
    
    except Exception as e:
        logger.error(f"Error in generate_chart_code: {e}")
        return f"Error generating code: {str(e)}"


def _format_markdown(
    code: str,
    config: ChartConfig,
    backend: str,
    data_source: str
) -> str:
    """Format code with markdown explanation"""
    
    lines = [
        f"## Generated {config.chart_type.replace('_', ' ').title()} Chart Code\n",
        f"**Data Source:** `{data_source}`",
        f"**Chart Type:** {config.chart_type}",
        f"**Backend:** {backend.capitalize()}",
        ""
    ]
    
    # Configuration summary
    lines.append("### Configuration")
    lines.append(f"- X-axis: `{config.x_column}`")
    lines.append(f"- Y-axis: `{config.y_column}`")
    if config.color_column:
        lines.append(f"- Color grouping: `{config.color_column}`")
    lines.append(f"- Aggregation: `{config.aggregation}`")
    if config.top_n:
        lines.append(f"- Top N: {config.top_n}")
    lines.append(f"- Figure size: {config.figsize}")
    lines.append("")
    
    # Code
    lines.append("### Python Code")
    lines.append("```python")
    lines.append(code)
    lines.append("```")
    lines.append("")
    
    # Instructions
    lines.append("### How to Use")
    lines.append("1. Copy the code above")
    lines.append("2. Ensure required libraries are installed:")
    if backend == "plotly":
        lines.append("   ```bash")
        lines.append("   pip install pandas plotly")
        lines.append("   ```")
    else:
        lines.append("   ```bash")
        lines.append("   pip install pandas matplotlib")
        if config.chart_type == "heatmap":
            lines.append("   pip install seaborn")
        lines.append("   ```")
    lines.append("3. Run the code in a Python environment or Jupyter notebook")
    
    if config.save_path:
        lines.append(f"\n**Output:** Chart will be saved to `{config.save_path}`")
    
    return "\n".join(lines)


# Export
__all__ = ['handle_generate_chart_code', 'TOOL_SCHEMA']