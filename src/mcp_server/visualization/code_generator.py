"""
Visualization Code Generator
============================
Generates Python code for various chart types using Matplotlib and Plotly.

Purpose: Generate ready-to-run visualization code
- Multiple chart types supported
- Matplotlib and Plotly backends
- Customizable styling
- Template-based generation

Author: MCP Analytics Server
Version: 2.4
"""

import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class PlotBackend(Enum):
    """Supported plotting backends"""
    MATPLOTLIB = "matplotlib"
    PLOTLY = "plotly"
    SEABORN = "seaborn"


@dataclass
class ChartConfig:
    """Configuration for chart generation"""
    chart_type: str
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    color_column: Optional[str] = None
    size_column: Optional[str] = None
    title: str = ""
    x_label: str = ""
    y_label: str = ""
    figsize: tuple = (12, 6)
    style: str = "default"
    palette: str = "viridis"
    save_path: Optional[str] = None
    show_legend: bool = True
    show_grid: bool = True
    
    # Aggregation options
    aggregation: str = "sum"  # sum, mean, count, max, min
    groupby: Optional[List[str]] = None
    top_n: Optional[int] = None
    sort_by: Optional[str] = None
    ascending: bool = False


class VisualizationCodeGenerator:
    """
    Generates Python visualization code from configuration.
    
    Features:
    - Multiple chart types (line, bar, pie, scatter, etc.)
    - Matplotlib and Plotly backends
    - Template-based with customization
    - Data preprocessing included
    """
    
    # Code templates for different chart types
    TEMPLATES = {
        "line": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
ax.plot(df_plot['{x_col}'], df_plot['{y_col}'], marker='o', linewidth=2, markersize=4)

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
{grid_code}
plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',
        
        "bar": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
bars = ax.bar(df_plot['{x_col}'], df_plot['{y_col}'], color=plt.cm.{palette}(range(len(df_plot))))

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
plt.xticks(rotation=45, ha='right')
{grid_code}

# Add value labels
for bar, value in zip(bars, df_plot['{y_col}']):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(), 
            f'{{value:,.0f}}', ha='center', va='bottom', fontsize=9)

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "horizontal_bar": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
bars = ax.barh(df_plot['{y_col}'], df_plot['{x_col}'], color=plt.cm.{palette}(range(len(df_plot))))

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
{grid_code}

# Add value labels
for bar, value in zip(bars, df_plot['{x_col}']):
    ax.text(bar.get_width(), bar.get_y() + bar.get_height()/2, 
            f' {{value:,.0f}}', ha='left', va='center', fontsize=9)

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "pie": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
wedges, texts, autotexts = ax.pie(
    df_plot['{y_col}'], 
    labels=df_plot['{x_col}'],
    autopct='%1.1f%%',
    colors=plt.cm.{palette}(range(len(df_plot))),
    explode=[0.02] * len(df_plot)
)

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
plt.setp(autotexts, size=10, weight='bold')

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "scatter": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
{scatter_code}

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
{grid_code}
{legend_code}

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "histogram": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
ax.hist(df_plot['{x_col}'], bins=30, edgecolor='white', alpha=0.7)

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('Frequency', fontsize=12)
{grid_code}

# Add mean line
mean_val = df_plot['{x_col}'].mean()
ax.axvline(mean_val, color='red', linestyle='--', label=f'Mean: {{mean_val:,.2f}}')
ax.legend()

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "box": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
{box_code}

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
{grid_code}

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "heatmap": '''
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
{extra_imports}

# Load data
{load_code}

# Prepare data - pivot for heatmap
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
sns.heatmap(pivot_df, annot=True, fmt='.0f', cmap='{palette}', ax=ax)

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "area": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot
ax.fill_between(df_plot['{x_col}'], df_plot['{y_col}'], alpha=0.6)
ax.plot(df_plot['{x_col}'], df_plot['{y_col}'], linewidth=2)

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
{grid_code}

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "grouped_bar": '''
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Prepare grouped bar data
categories = df_plot['{x_col}'].unique()
groups = df_plot['{color_col}'].unique()
x = np.arange(len(categories))
width = 0.8 / len(groups)

# Plot each group
for i, group in enumerate(groups):
    group_data = df_plot[df_plot['{color_col}'] == group]
    values = [group_data[group_data['{x_col}'] == cat]['{y_col}'].sum() for cat in categories]
    offset = width * i - width * (len(groups) - 1) / 2
    ax.bar(x + offset, values, width, label=group)

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
ax.set_xticks(x)
ax.set_xticklabels(categories, rotation=45, ha='right')
ax.legend(title='{color_col}')
{grid_code}

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',

        "stacked_bar": '''
import pandas as pd
import matplotlib.pyplot as plt
{extra_imports}

# Load data
{load_code}

# Prepare data - pivot for stacking
{prep_code}

# Create figure
fig, ax = plt.subplots(figsize={figsize})

# Plot stacked bar
pivot_df.plot(kind='bar', stacked=True, ax=ax, colormap='{palette}')

# Styling
ax.set_title('{title}', fontsize=14, fontweight='bold')
ax.set_xlabel('{x_label}', fontsize=12)
ax.set_ylabel('{y_label}', fontsize=12)
plt.xticks(rotation=45, ha='right')
ax.legend(title='{color_col}', bbox_to_anchor=(1.05, 1), loc='upper left')
{grid_code}

plt.tight_layout()

# Save/Show
{save_code}
plt.show()
''',
    }
    
    # Plotly templates
    PLOTLY_TEMPLATES = {
        "line": '''
import pandas as pd
import plotly.express as px
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig = px.line(df_plot, x='{x_col}', y='{y_col}', 
              title='{title}',
              {color_param}
              markers=True)

# Update layout
fig.update_layout(
    xaxis_title='{x_label}',
    yaxis_title='{y_label}',
    template='plotly_white'
)

# Save/Show
{save_code}
fig.show()
''',
        
        "bar": '''
import pandas as pd
import plotly.express as px
{extra_imports}

# Load data
{load_code}

# Prepare data
{prep_code}

# Create figure
fig = px.bar(df_plot, x='{x_col}', y='{y_col}', 
             title='{title}',
             {color_param}
             text='{y_col}')

# Update layout
fig.update_layout(
    xaxis_title='{x_label}',
    yaxis_title='{y_label}',
    template='plotly_white'
)
fig.update_traces(texttemplate='%{{text:,.0f}}', textposition='outside')

# Save/Show
{save_code}
fig.show()
''',
    }
    
    def __init__(self, template_dir: Optional[str] = None):
        """
        Initialize the code generator.
        
        Args:
            template_dir: Optional directory for custom templates
        """
        self.template_dir = template_dir
        logger.info("VisualizationCodeGenerator initialized")
    
    def generate(
        self,
        config: ChartConfig,
        data_source: str,
        backend: PlotBackend = PlotBackend.MATPLOTLIB
    ) -> str:
        """
        Generate visualization code based on configuration.
        
        Args:
            config: ChartConfig with chart parameters
            data_source: Path to data file or DataFrame variable name
            backend: Plotting backend (matplotlib or plotly)
            
        Returns:
            Complete Python code as string
        """
        # Select template
        if backend == PlotBackend.PLOTLY:
            templates = self.PLOTLY_TEMPLATES
        else:
            templates = self.TEMPLATES
        
        template = templates.get(config.chart_type.lower())
        if not template:
            raise ValueError(f"Unsupported chart type: {config.chart_type}")
        
        # Generate code components
        load_code = self._generate_load_code(data_source)
        prep_code = self._generate_prep_code(config)
        
        # Handle optional components
        extra_imports = ""
        if config.chart_type == "heatmap":
            extra_imports = "import seaborn as sns"
        
        grid_code = "ax.grid(True, alpha=0.3)" if config.show_grid else ""
        
        save_code = ""
        if config.save_path:
            if backend == PlotBackend.PLOTLY:
                save_code = f"fig.write_image('{config.save_path}')"
            else:
                save_code = f"plt.savefig('{config.save_path}', dpi=150, bbox_inches='tight')"
        
        # Scatter-specific code
        scatter_code = self._generate_scatter_code(config)
        
        # Box plot specific
        box_code = self._generate_box_code(config)
        
        # Legend code
        legend_code = "ax.legend()" if config.show_legend and config.color_column else ""
        
        # Color param for plotly
        color_param = f"color='{config.color_column}'," if config.color_column else ""
        
        # Fill template
        code = template.format(
            figsize=config.figsize,
            title=config.title or f"{config.y_column} by {config.x_column}",
            x_col=config.x_column or "",
            y_col=config.y_column or "",
            x_label=config.x_label or config.x_column or "",
            y_label=config.y_label or config.y_column or "",
            color_col=config.color_column or "",
            palette=config.palette,
            load_code=load_code,
            prep_code=prep_code,
            extra_imports=extra_imports,
            grid_code=grid_code,
            save_code=save_code,
            scatter_code=scatter_code,
            box_code=box_code,
            legend_code=legend_code,
            color_param=color_param
        )
        
        # Clean up empty lines
        code = "\n".join(line for line in code.split("\n") if line.strip() or not line)
        
        return code
    
    def _generate_load_code(self, data_source: str) -> str:
        """Generate data loading code"""
        if data_source.endswith('.csv'):
            return f"df = pd.read_csv('{data_source}')"
        elif data_source.endswith('.parquet'):
            return f"df = pd.read_parquet('{data_source}')"
        elif data_source.endswith('.xlsx') or data_source.endswith('.xls'):
            return f"df = pd.read_excel('{data_source}')"
        elif data_source.endswith('.json'):
            return f"df = pd.read_json('{data_source}')"
        else:
            # Assume it's a variable name or SQL
            return f"df = {data_source}  # Assuming DataFrame is already loaded"
    
    def _generate_prep_code(self, config: ChartConfig) -> str:
        """Generate data preparation code"""
        lines = []
        
        # Groupby and aggregation
        if config.groupby or config.x_column:
            groupby_cols = config.groupby or [config.x_column]
            if config.color_column and config.color_column not in groupby_cols:
                groupby_cols.append(config.color_column)
            
            groupby_str = str(groupby_cols)
            
            if config.y_column:
                lines.append(f"df_agg = df.groupby({groupby_str})['{config.y_column}'].{config.aggregation}().reset_index()")
            else:
                lines.append(f"df_agg = df.groupby({groupby_str}).size().reset_index(name='count')")
        else:
            lines.append("df_agg = df.copy()")
        
        # Sort
        if config.sort_by:
            lines.append(f"df_agg = df_agg.sort_values('{config.sort_by}', ascending={config.ascending})")
        elif config.y_column:
            lines.append(f"df_agg = df_agg.sort_values('{config.y_column}', ascending={config.ascending})")
        
        # Top N
        if config.top_n:
            lines.append(f"df_agg = df_agg.head({config.top_n})")
        
        lines.append("df_plot = df_agg")
        
        # Special prep for heatmap and stacked bar
        if config.chart_type in ["heatmap", "stacked_bar"]:
            if config.x_column and config.y_column and config.color_column:
                lines.append(f"\n# Pivot for {config.chart_type}")
                lines.append(f"pivot_df = df_plot.pivot_table(index='{config.y_column}', columns='{config.x_column}', values='{config.color_column}', aggfunc='{config.aggregation}')")
        
        return "\n".join(lines)
    
    def _generate_scatter_code(self, config: ChartConfig) -> str:
        """Generate scatter plot specific code"""
        if config.color_column:
            return f"""
for group in df_plot['{config.color_column}'].unique():
    mask = df_plot['{config.color_column}'] == group
    ax.scatter(df_plot.loc[mask, '{config.x_column}'], 
               df_plot.loc[mask, '{config.y_column}'],
               label=group, alpha=0.7)
"""
        else:
            return f"ax.scatter(df_plot['{config.x_column}'], df_plot['{config.y_column}'], alpha=0.7)"
    
    def _generate_box_code(self, config: ChartConfig) -> str:
        """Generate box plot specific code"""
        if config.color_column:
            return f"""
groups = df_plot.groupby('{config.color_column}')['{config.x_column}'].apply(list)
ax.boxplot(groups.values, labels=groups.index)
ax.set_xlabel('{config.color_column}')
ax.set_ylabel('{config.x_column}')
"""
        else:
            return f"ax.boxplot(df_plot['{config.x_column}'])"
    
    def generate_from_suggestion(
        self,
        suggestion: Dict[str, Any],
        data_source: str,
        save_path: Optional[str] = None,
        backend: PlotBackend = PlotBackend.MATPLOTLIB
    ) -> str:
        """
        Generate code from a chart suggestion dictionary.
        
        Args:
            suggestion: Dictionary from ChartSuggester
            data_source: Path to data file
            save_path: Optional path to save the chart
            backend: Plotting backend
            
        Returns:
            Python code string
        """
        config = ChartConfig(
            chart_type=suggestion.get("chart_type", "bar"),
            x_column=suggestion.get("x"),
            y_column=suggestion.get("y"),
            color_column=suggestion.get("color"),
            size_column=suggestion.get("size"),
            title=suggestion.get("recommended_title", ""),
            save_path=save_path
        )
        
        return self.generate(config, data_source, backend)
    
    def generate_quick(
        self,
        chart_type: str,
        data_source: str,
        x: str,
        y: str,
        title: str = "",
        color: Optional[str] = None,
        save_path: Optional[str] = None,
        top_n: int = 10,
        aggregation: str = "sum"
    ) -> str:
        """
        Quick code generation with minimal parameters.
        
        Args:
            chart_type: Type of chart (line, bar, pie, scatter, etc.)
            data_source: Path to data file
            x: X-axis column
            y: Y-axis column
            title: Chart title
            color: Optional color/grouping column
            save_path: Optional path to save
            top_n: Limit to top N values
            aggregation: Aggregation function
            
        Returns:
            Python code string
        """
        config = ChartConfig(
            chart_type=chart_type,
            x_column=x,
            y_column=y,
            title=title or f"{y} by {x}",
            color_column=color,
            save_path=save_path,
            top_n=top_n,
            aggregation=aggregation
        )
        
        return self.generate(config, data_source)


# Convenience functions
def generate_chart_code(
    chart_type: str,
    data_source: str,
    x: str,
    y: str,
    **kwargs
) -> str:
    """
    Convenience function to generate chart code.
    
    Example:
        code = generate_chart_code(
            chart_type="bar",
            data_source="data/sales.csv",
            x="category",
            y="revenue",
            title="Revenue by Category",
            top_n=10
        )
    """
    generator = VisualizationCodeGenerator()
    return generator.generate_quick(chart_type, data_source, x, y, **kwargs)


def generate_from_suggestion(
    suggestion: Dict[str, Any],
    data_source: str,
    save_path: Optional[str] = None
) -> str:
    """
    Generate code from a ChartSuggester suggestion.
    """
    generator = VisualizationCodeGenerator()
    return generator.generate_from_suggestion(suggestion, data_source, save_path)