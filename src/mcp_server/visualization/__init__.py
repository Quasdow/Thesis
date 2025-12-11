"""
Visualization Module
====================
Smart visualization suggestions and code generation for data analysis.

Location: src/visualization/

Components:
    - ChartSuggester: Analyzes data and suggests appropriate chart types
    - VisualizationCodeGenerator: Generates Python code for charts
    - ChartType: Enum of supported chart types
    - ChartConfig: Configuration dataclass for chart generation

Usage (from server.py):
    # Add src/ to sys.path first
    from visualization import (
        ChartSuggester,
        VisualizationCodeGenerator,
        ChartConfig,
        PlotBackend,
        suggest_charts,
        generate_chart_code
    )
    
    # Get chart suggestions
    suggester = ChartSuggester()
    suggestions = suggester.suggest(df, max_suggestions=5)
    
    # Generate code
    generator = VisualizationCodeGenerator()
    code = generator.generate_quick(
        chart_type="bar",
        data_source="data/sales.csv",
        x="category",
        y="revenue"
    )

Author: MCP Analytics Server
Version: 2.5
"""

from .chart_suggester import (
    ChartSuggester,
    ChartType,
    ColumnType,
    ColumnAnalysis,
    ChartSuggestion,
    suggest_charts
)

from .code_generator import (
    VisualizationCodeGenerator,
    ChartConfig,
    PlotBackend,
    generate_chart_code,
    generate_from_suggestion
)


__all__ = [
    # Classes
    'ChartSuggester',
    'VisualizationCodeGenerator',
    'ChartConfig',
    
    # Enums
    'ChartType',
    'ColumnType',
    'PlotBackend',
    
    # Dataclasses
    'ColumnAnalysis',
    'ChartSuggestion',
    
    # Functions
    'suggest_charts',
    'generate_chart_code',
    'generate_from_suggestion',
]

__version__ = '2.5'