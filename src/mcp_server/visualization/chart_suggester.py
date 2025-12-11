"""
Chart Suggester Module
======================
Analyzes data columns and suggests appropriate visualization types.

Purpose: Help users choose the right chart type for their data
- Detect column types (categorical, numeric, datetime)
- Suggest chart types based on data characteristics
- Provide confidence scores and reasoning

Author: MCP Analytics Server
Version: 2.4
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ChartType(Enum):
    """Supported chart types"""
    LINE = "line"
    BAR = "bar"
    HORIZONTAL_BAR = "horizontal_bar"
    PIE = "pie"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    BOX = "box"
    HEATMAP = "heatmap"
    AREA = "area"
    STACKED_BAR = "stacked_bar"
    GROUPED_BAR = "grouped_bar"
    TREEMAP = "treemap"
    BUBBLE = "bubble"


class ColumnType(Enum):
    """Detected column types"""
    NUMERIC = "numeric"
    CATEGORICAL = "categorical"
    DATETIME = "datetime"
    TEXT = "text"
    BOOLEAN = "boolean"
    ID = "id"
    UNKNOWN = "unknown"


@dataclass
class ColumnAnalysis:
    """Analysis result for a single column"""
    name: str
    dtype: str
    column_type: ColumnType
    unique_count: int
    null_count: int
    null_percentage: float
    sample_values: List[Any]
    is_monotonic: bool = False
    is_id_like: bool = False
    
    # For numeric columns
    min_value: Optional[float] = None
    max_value: Optional[float] = None
    mean_value: Optional[float] = None
    
    # For categorical columns
    top_categories: Optional[List[Tuple[Any, int]]] = None


@dataclass
class ChartSuggestion:
    """A single chart suggestion"""
    chart_type: ChartType
    confidence: float  # 0.0 - 1.0
    reason: str
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    color_column: Optional[str] = None
    size_column: Optional[str] = None
    recommended_title: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "chart_type": self.chart_type.value,
            "confidence": round(self.confidence, 2),
            "reason": self.reason,
            "x": self.x_column,
            "y": self.y_column,
            "color": self.color_column,
            "size": self.size_column,
            "recommended_title": self.recommended_title
        }


class ChartSuggester:
    """
    Analyzes data and suggests appropriate visualization types.
    
    Usage:
        suggester = ChartSuggester()
        suggestions = suggester.suggest(df, columns=['date', 'revenue', 'category'])
    """
    
    # Keywords that suggest specific column purposes
    DATE_KEYWORDS = ['date', 'time', 'timestamp', 'created', 'updated', 'year', 'month', 'day']
    ID_KEYWORDS = ['id', 'key', 'code', 'uuid', 'guid']
    CATEGORY_KEYWORDS = ['category', 'type', 'status', 'name', 'group', 'class', 'segment']
    AMOUNT_KEYWORDS = ['amount', 'total', 'sum', 'count', 'revenue', 'sales', 'price', 'cost', 'value']
    
    def __init__(self):
        logger.info("ChartSuggester initialized")
    
    def analyze_column(self, series: pd.Series, name: str) -> ColumnAnalysis:
        """Analyze a single column to determine its type and characteristics"""
        dtype = str(series.dtype)
        unique_count = series.nunique()
        null_count = series.isna().sum()
        null_percentage = (null_count / len(series)) * 100 if len(series) > 0 else 0
        
        # Get sample values (non-null)
        non_null = series.dropna()
        sample_values = non_null.head(5).tolist() if len(non_null) > 0 else []
        
        # Determine column type
        column_type = self._detect_column_type(series, name, dtype, unique_count)
        
        # Check if monotonic (for time series detection)
        is_monotonic = False
        if column_type in [ColumnType.NUMERIC, ColumnType.DATETIME]:
            try:
                is_monotonic = series.dropna().is_monotonic_increasing or series.dropna().is_monotonic_decreasing
            except:
                pass
        
        # Check if ID-like
        is_id_like = self._is_id_like(name, unique_count, len(series))
        
        analysis = ColumnAnalysis(
            name=name,
            dtype=dtype,
            column_type=column_type,
            unique_count=unique_count,
            null_count=null_count,
            null_percentage=null_percentage,
            sample_values=sample_values,
            is_monotonic=is_monotonic,
            is_id_like=is_id_like
        )
        
        # Add numeric stats
        if column_type == ColumnType.NUMERIC:
            analysis.min_value = float(series.min()) if not series.isna().all() else None
            analysis.max_value = float(series.max()) if not series.isna().all() else None
            analysis.mean_value = float(series.mean()) if not series.isna().all() else None
        
        # Add categorical stats
        if column_type == ColumnType.CATEGORICAL:
            value_counts = series.value_counts().head(10)
            analysis.top_categories = list(zip(value_counts.index.tolist(), value_counts.values.tolist()))
        
        return analysis
    
    def _detect_column_type(
        self, 
        series: pd.Series, 
        name: str, 
        dtype: str, 
        unique_count: int
    ) -> ColumnType:
        """Detect the semantic type of a column"""
        name_lower = name.lower()
        
        # Check for datetime
        if 'datetime' in dtype or any(kw in name_lower for kw in self.DATE_KEYWORDS):
            # Try to parse as datetime
            try:
                pd.to_datetime(series.dropna().head(100))
                return ColumnType.DATETIME
            except:
                pass
        
        # Check for boolean
        if dtype == 'bool' or (unique_count == 2 and series.dropna().isin([0, 1, True, False, 'yes', 'no', 'Y', 'N']).all()):
            return ColumnType.BOOLEAN
        
        # Check for ID columns
        if self._is_id_like(name, unique_count, len(series)):
            return ColumnType.ID
        
        # Check for numeric
        if 'int' in dtype or 'float' in dtype:
            return ColumnType.NUMERIC
        
        # Check for categorical (low cardinality strings)
        if dtype == 'object':
            if unique_count <= 50 or unique_count / len(series) < 0.1:
                return ColumnType.CATEGORICAL
            else:
                return ColumnType.TEXT
        
        return ColumnType.UNKNOWN
    
    def _is_id_like(self, name: str, unique_count: int, total_count: int) -> bool:
        """Check if column appears to be an ID column"""
        name_lower = name.lower()
        
        # Name-based detection
        if any(kw in name_lower for kw in self.ID_KEYWORDS):
            return True
        
        # High uniqueness ratio (>95%)
        if total_count > 0 and unique_count / total_count > 0.95:
            return True
        
        return False
    
    def analyze_dataframe(
        self, 
        df: pd.DataFrame, 
        columns: Optional[List[str]] = None
    ) -> Dict[str, ColumnAnalysis]:
        """Analyze multiple columns in a DataFrame"""
        if columns is None:
            columns = df.columns.tolist()
        
        analyses = {}
        for col in columns:
            if col in df.columns:
                analyses[col] = self.analyze_column(df[col], col)
        
        return analyses
    
    def suggest(
        self, 
        df: pd.DataFrame,
        columns: Optional[List[str]] = None,
        max_suggestions: int = 5,
        purpose: Optional[str] = None
    ) -> List[ChartSuggestion]:
        """
        Suggest appropriate chart types for the given data.
        
        Args:
            df: DataFrame to analyze
            columns: Specific columns to consider (None = all)
            max_suggestions: Maximum number of suggestions to return
            purpose: Optional hint about analysis purpose
                     ("comparison", "trend", "distribution", "composition", "relationship")
        
        Returns:
            List of ChartSuggestion objects, sorted by confidence
        """
        # Analyze columns
        analyses = self.analyze_dataframe(df, columns)
        
        if not analyses:
            return []
        
        # Categorize columns by type
        datetime_cols = [a for a in analyses.values() if a.column_type == ColumnType.DATETIME]
        numeric_cols = [a for a in analyses.values() if a.column_type == ColumnType.NUMERIC and not a.is_id_like]
        categorical_cols = [a for a in analyses.values() if a.column_type == ColumnType.CATEGORICAL]
        
        suggestions = []
        
        # Rule 1: Time series (datetime + numeric)
        if datetime_cols and numeric_cols:
            for dt_col in datetime_cols:
                for num_col in numeric_cols:
                    suggestions.append(ChartSuggestion(
                        chart_type=ChartType.LINE,
                        confidence=0.95,
                        reason=f"Time series data detected: {dt_col.name} (date) vs {num_col.name} (value)",
                        x_column=dt_col.name,
                        y_column=num_col.name,
                        recommended_title=f"{num_col.name} over Time"
                    ))
                    
                    suggestions.append(ChartSuggestion(
                        chart_type=ChartType.AREA,
                        confidence=0.75,
                        reason=f"Area chart for cumulative view of {num_col.name} over time",
                        x_column=dt_col.name,
                        y_column=num_col.name,
                        recommended_title=f"{num_col.name} Trend"
                    ))
        
        # Rule 2: Categorical comparison (category + numeric)
        if categorical_cols and numeric_cols:
            for cat_col in categorical_cols:
                # Skip if too many categories for bar chart
                if cat_col.unique_count > 20:
                    continue
                    
                for num_col in numeric_cols:
                    confidence = 0.90 if cat_col.unique_count <= 10 else 0.70
                    
                    suggestions.append(ChartSuggestion(
                        chart_type=ChartType.BAR,
                        confidence=confidence,
                        reason=f"Compare {num_col.name} across {cat_col.unique_count} categories in {cat_col.name}",
                        x_column=cat_col.name,
                        y_column=num_col.name,
                        recommended_title=f"{num_col.name} by {cat_col.name}"
                    ))
                    
                    # Horizontal bar for many categories
                    if cat_col.unique_count > 5:
                        suggestions.append(ChartSuggestion(
                            chart_type=ChartType.HORIZONTAL_BAR,
                            confidence=confidence - 0.1,
                            reason=f"Horizontal bar better for {cat_col.unique_count} categories",
                            x_column=num_col.name,
                            y_column=cat_col.name,
                            recommended_title=f"{num_col.name} by {cat_col.name}"
                        ))
        
        # Rule 3: Composition (pie chart for small categorical)
        for cat_col in categorical_cols:
            if 2 <= cat_col.unique_count <= 7:
                if numeric_cols:
                    suggestions.append(ChartSuggestion(
                        chart_type=ChartType.PIE,
                        confidence=0.80,
                        reason=f"Show composition: {cat_col.unique_count} categories in {cat_col.name}",
                        x_column=cat_col.name,
                        y_column=numeric_cols[0].name,
                        recommended_title=f"{numeric_cols[0].name} Distribution by {cat_col.name}"
                    ))
        
        # Rule 4: Distribution (histogram for numeric)
        for num_col in numeric_cols:
            suggestions.append(ChartSuggestion(
                chart_type=ChartType.HISTOGRAM,
                confidence=0.75,
                reason=f"Show distribution of {num_col.name}",
                x_column=num_col.name,
                recommended_title=f"Distribution of {num_col.name}"
            ))
            
            suggestions.append(ChartSuggestion(
                chart_type=ChartType.BOX,
                confidence=0.70,
                reason=f"Show statistical summary of {num_col.name}",
                x_column=num_col.name,
                recommended_title=f"Box Plot of {num_col.name}"
            ))
        
        # Rule 5: Relationship (scatter for 2 numeric)
        if len(numeric_cols) >= 2:
            for i, num_col1 in enumerate(numeric_cols):
                for num_col2 in numeric_cols[i+1:]:
                    suggestions.append(ChartSuggestion(
                        chart_type=ChartType.SCATTER,
                        confidence=0.85,
                        reason=f"Explore relationship between {num_col1.name} and {num_col2.name}",
                        x_column=num_col1.name,
                        y_column=num_col2.name,
                        recommended_title=f"{num_col1.name} vs {num_col2.name}"
                    ))
        
        # Rule 6: Grouped/Stacked bar (datetime + category + numeric)
        if datetime_cols and categorical_cols and numeric_cols:
            dt_col = datetime_cols[0]
            cat_col = categorical_cols[0]
            num_col = numeric_cols[0]
            
            if cat_col.unique_count <= 10:
                suggestions.append(ChartSuggestion(
                    chart_type=ChartType.GROUPED_BAR,
                    confidence=0.80,
                    reason=f"Compare {num_col.name} by {cat_col.name} over {dt_col.name}",
                    x_column=dt_col.name,
                    y_column=num_col.name,
                    color_column=cat_col.name,
                    recommended_title=f"{num_col.name} by {cat_col.name} over Time"
                ))
                
                suggestions.append(ChartSuggestion(
                    chart_type=ChartType.STACKED_BAR,
                    confidence=0.75,
                    reason=f"Show composition of {num_col.name} by {cat_col.name} over time",
                    x_column=dt_col.name,
                    y_column=num_col.name,
                    color_column=cat_col.name,
                    recommended_title=f"Stacked {num_col.name} by {cat_col.name}"
                ))
        
        # Rule 7: Heatmap (2 categorical + numeric)
        if len(categorical_cols) >= 2 and numeric_cols:
            cat1 = categorical_cols[0]
            cat2 = categorical_cols[1]
            num_col = numeric_cols[0]
            
            if cat1.unique_count <= 15 and cat2.unique_count <= 15:
                suggestions.append(ChartSuggestion(
                    chart_type=ChartType.HEATMAP,
                    confidence=0.80,
                    reason=f"Heatmap of {num_col.name} by {cat1.name} and {cat2.name}",
                    x_column=cat1.name,
                    y_column=cat2.name,
                    color_column=num_col.name,
                    recommended_title=f"{num_col.name} Heatmap"
                ))
        
        # Filter by purpose if specified
        if purpose:
            suggestions = self._filter_by_purpose(suggestions, purpose)
        
        # Sort by confidence and limit
        suggestions.sort(key=lambda x: x.confidence, reverse=True)
        return suggestions[:max_suggestions]
    
    def _filter_by_purpose(
        self, 
        suggestions: List[ChartSuggestion], 
        purpose: str
    ) -> List[ChartSuggestion]:
        """Filter suggestions based on analysis purpose"""
        purpose_charts = {
            "comparison": [ChartType.BAR, ChartType.HORIZONTAL_BAR, ChartType.GROUPED_BAR],
            "trend": [ChartType.LINE, ChartType.AREA],
            "distribution": [ChartType.HISTOGRAM, ChartType.BOX],
            "composition": [ChartType.PIE, ChartType.STACKED_BAR, ChartType.TREEMAP],
            "relationship": [ChartType.SCATTER, ChartType.BUBBLE, ChartType.HEATMAP]
        }
        
        allowed_types = purpose_charts.get(purpose.lower(), [])
        if allowed_types:
            # Boost confidence for matching types
            for s in suggestions:
                if s.chart_type in allowed_types:
                    s.confidence = min(1.0, s.confidence + 0.1)
                else:
                    s.confidence = max(0.0, s.confidence - 0.2)
        
        return suggestions
    
    def suggest_for_query(
        self,
        df: pd.DataFrame,
        query: str
    ) -> List[ChartSuggestion]:
        """
        Suggest charts based on a natural language query.
        
        Args:
            df: DataFrame to analyze
            query: Natural language query like "show revenue trend" or "compare sales by category"
        
        Returns:
            List of ChartSuggestion objects
        """
        query_lower = query.lower()
        
        # Detect purpose from query
        purpose = None
        if any(w in query_lower for w in ['trend', 'over time', 'monthly', 'yearly', 'growth']):
            purpose = "trend"
        elif any(w in query_lower for w in ['compare', 'comparison', 'vs', 'versus', 'between']):
            purpose = "comparison"
        elif any(w in query_lower for w in ['distribution', 'spread', 'histogram']):
            purpose = "distribution"
        elif any(w in query_lower for w in ['composition', 'breakdown', 'proportion', 'share']):
            purpose = "composition"
        elif any(w in query_lower for w in ['relationship', 'correlation', 'scatter']):
            purpose = "relationship"
        
        return self.suggest(df, purpose=purpose)


# Convenience function
def suggest_charts(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    max_suggestions: int = 5
) -> List[Dict[str, Any]]:
    """
    Convenience function to suggest charts for a DataFrame.
    
    Returns list of suggestion dictionaries.
    """
    suggester = ChartSuggester()
    suggestions = suggester.suggest(df, columns, max_suggestions)
    return [s.to_dict() for s in suggestions]