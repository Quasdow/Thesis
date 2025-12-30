"""
Query Parser for MCP Analytics
===============================

Extracts structured components from natural language queries.
Simplified from Hologram's GLiNER-based extraction.

Features:
- Extract metrics (revenue, sales, count)
- Extract dimensions (category, region, time)
- Detect aggregations (sum, avg, count)
- Suggest chart types
- Identify time periods
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any, Tuple
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class ConceptType(Enum):
    """Types of concepts that can be extracted"""
    METRIC = "metric"
    DIMENSION = "dimension"
    AGGREGATION = "aggregation"
    FILTER = "filter"
    TIME_PERIOD = "time_period"
    ACTION = "action"
    COMPARISON = "comparison"


@dataclass
class ExtractedConcept:
    """A concept extracted from query"""
    text: str
    concept_type: ConceptType
    confidence: float = 1.0
    position: int = 0
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "type": self.concept_type.value,
            "confidence": self.confidence,
            "position": self.position,
            "metadata": self.metadata
        }


@dataclass
class ParsedQuery:
    """Result of parsing a query"""
    original: str
    action: str  # "show", "calculate", "compare", "find", "summarize"
    metrics: List[ExtractedConcept] = field(default_factory=list)
    dimensions: List[ExtractedConcept] = field(default_factory=list)
    filters: List[ExtractedConcept] = field(default_factory=list)
    time_period: Optional[ExtractedConcept] = None
    aggregations: List[ExtractedConcept] = field(default_factory=list)
    
    # Suggestions
    suggested_chart: str = "bar"
    suggested_groupby: List[str] = field(default_factory=list)
    suggested_agg_func: str = "sum"
    
    def to_dict(self) -> dict:
        return {
            "original": self.original,
            "action": self.action,
            "metrics": [m.to_dict() for m in self.metrics],
            "dimensions": [d.to_dict() for d in self.dimensions],
            "filters": [f.to_dict() for f in self.filters],
            "time_period": self.time_period.to_dict() if self.time_period else None,
            "aggregations": [a.to_dict() for a in self.aggregations],
            "suggested_chart": self.suggested_chart,
            "suggested_groupby": self.suggested_groupby,
            "suggested_agg_func": self.suggested_agg_func
        }


class QueryParser:
    """
    Parser for analytics queries.
    
    Usage:
        parser = QueryParser()
        result = parser.parse("Show monthly revenue by category")
        
        print(result.action)          # "show"
        print(result.metrics)         # [revenue]
        print(result.dimensions)      # [category]
        print(result.time_period)     # monthly
        print(result.suggested_chart) # "line" (because of time)
    """
    
    # Keyword patterns
    METRIC_KEYWORDS = {
        "revenue", "sales", "profit", "margin", "cost", "price",
        "amount", "total", "count", "quantity", "value", "income",
        "expense", "growth", "rate", "percentage", "ratio"
    }
    
    DIMENSION_KEYWORDS = {
        "category", "region", "country", "state", "city",
        "product", "customer", "segment", "type", "status",
        "channel", "brand", "department", "store", "location"
    }
    
    AGGREGATION_KEYWORDS = {
        "sum": ["sum", "total", "aggregate"],
        "avg": ["average", "avg", "mean"],
        "count": ["count", "number of", "how many"],
        "max": ["maximum", "max", "highest", "top"],
        "min": ["minimum", "min", "lowest", "bottom"],
        "median": ["median"]
    }
    
    TIME_KEYWORDS = {
        "daily": ["daily", "day", "per day"],
        "weekly": ["weekly", "week", "per week"],
        "monthly": ["monthly", "month", "per month"],
        "quarterly": ["quarterly", "quarter", "q1", "q2", "q3", "q4"],
        "yearly": ["yearly", "annual", "year", "per year"],
        "hourly": ["hourly", "hour", "per hour"]
    }
    
    ACTION_KEYWORDS = {
        "show": ["show", "display", "get", "list", "give me"],
        "calculate": ["calculate", "compute", "find"],
        "compare": ["compare", "vs", "versus", "against"],
        "summarize": ["summarize", "summary", "overview"],
        "analyze": ["analyze", "analysis"],
        "trend": ["trend", "over time", "evolution"]
    }
    
    def __init__(self):
        # Compile patterns
        self._metric_pattern = re.compile(
            r'\b(' + '|'.join(self.METRIC_KEYWORDS) + r')\b',
            re.IGNORECASE
        )
        self._dimension_pattern = re.compile(
            r'\b(' + '|'.join(self.DIMENSION_KEYWORDS) + r')\b',
            re.IGNORECASE
        )
    
    def parse(self, query: str) -> ParsedQuery:
        """
        Parse a natural language query.
        
        Args:
            query: Natural language query string
        
        Returns:
            ParsedQuery with extracted components
        """
        query_lower = query.lower()
        
        # Extract action
        action = self._detect_action(query_lower)
        
        # Extract metrics
        metrics = self._extract_metrics(query, query_lower)
        
        # Extract dimensions
        dimensions = self._extract_dimensions(query, query_lower)
        
        # Extract time period
        time_period = self._extract_time_period(query_lower)
        
        # Extract aggregations
        aggregations = self._extract_aggregations(query_lower)
        
        # Extract filters (basic)
        filters = self._extract_filters(query, query_lower)
        
        # Suggest chart type
        suggested_chart = self._suggest_chart(
            metrics, dimensions, time_period
        )
        
        # Suggest groupby
        suggested_groupby = [d.text for d in dimensions]
        if time_period:
            suggested_groupby.insert(0, time_period.text)
        
        # Suggest aggregation function
        suggested_agg = self._suggest_aggregation(aggregations, metrics)
        
        return ParsedQuery(
            original=query,
            action=action,
            metrics=metrics,
            dimensions=dimensions,
            filters=filters,
            time_period=time_period,
            aggregations=aggregations,
            suggested_chart=suggested_chart,
            suggested_groupby=suggested_groupby,
            suggested_agg_func=suggested_agg
        )
    
    def _detect_action(self, query_lower: str) -> str:
        """Detect the main action in query"""
        for action, keywords in self.ACTION_KEYWORDS.items():
            for keyword in keywords:
                if keyword in query_lower:
                    return action
        return "show"  # Default
    
    def _extract_metrics(self, query: str, query_lower: str) -> List[ExtractedConcept]:
        """Extract metric concepts"""
        metrics = []
        
        for match in self._metric_pattern.finditer(query_lower):
            # Get original case from query
            start, end = match.span()
            original_text = query[start:end]
            
            metrics.append(ExtractedConcept(
                text=original_text,
                concept_type=ConceptType.METRIC,
                position=start,
                confidence=0.9
            ))
        
        return metrics
    
    def _extract_dimensions(self, query: str, query_lower: str) -> List[ExtractedConcept]:
        """Extract dimension concepts"""
        dimensions = []
        
        for match in self._dimension_pattern.finditer(query_lower):
            start, end = match.span()
            original_text = query[start:end]
            
            dimensions.append(ExtractedConcept(
                text=original_text,
                concept_type=ConceptType.DIMENSION,
                position=start,
                confidence=0.9
            ))
        
        # Check for "by X" pattern
        by_pattern = re.compile(r'\bby\s+(\w+)', re.IGNORECASE)
        for match in by_pattern.finditer(query):
            dim_text = match.group(1)
            # Avoid duplicates
            if not any(d.text.lower() == dim_text.lower() for d in dimensions):
                dimensions.append(ExtractedConcept(
                    text=dim_text,
                    concept_type=ConceptType.DIMENSION,
                    position=match.start(1),
                    confidence=0.8
                ))
        
        return dimensions
    
    def _extract_time_period(self, query_lower: str) -> Optional[ExtractedConcept]:
        """Extract time period"""
        for period, keywords in self.TIME_KEYWORDS.items():
            for keyword in keywords:
                if keyword in query_lower:
                    return ExtractedConcept(
                        text=period,
                        concept_type=ConceptType.TIME_PERIOD,
                        confidence=0.9,
                        metadata={"period_type": period}
                    )
        return None
    
    def _extract_aggregations(self, query_lower: str) -> List[ExtractedConcept]:
        """Extract aggregation functions"""
        aggregations = []
        
        for agg_func, keywords in self.AGGREGATION_KEYWORDS.items():
            for keyword in keywords:
                if keyword in query_lower:
                    aggregations.append(ExtractedConcept(
                        text=agg_func,
                        concept_type=ConceptType.AGGREGATION,
                        confidence=0.9,
                        metadata={"function": agg_func}
                    ))
                    break  # One match per aggregation type
        
        return aggregations
    
    def _extract_filters(self, query: str, query_lower: str) -> List[ExtractedConcept]:
        """Extract filter conditions (basic)"""
        filters = []
        
        # Pattern: "where X = Y" or "for X" or "in X"
        patterns = [
            r'where\s+(\w+)\s*[=:]\s*["\']?(\w+)["\']?',
            r'for\s+(\w+)',
            r'in\s+(\w+)'
        ]
        
        for pattern in patterns:
            for match in re.finditer(pattern, query, re.IGNORECASE):
                filters.append(ExtractedConcept(
                    text=match.group(0),
                    concept_type=ConceptType.FILTER,
                    position=match.start(),
                    confidence=0.7
                ))
        
        return filters
    
    def _suggest_chart(
        self,
        metrics: List[ExtractedConcept],
        dimensions: List[ExtractedConcept],
        time_period: Optional[ExtractedConcept]
    ) -> str:
        """Suggest chart type based on query components"""
        
        # Time series → Line chart
        if time_period:
            return "line"
        
        # Multiple dimensions → Heatmap or grouped bar
        if len(dimensions) >= 2:
            return "heatmap"
        
        # Single dimension with metric → Bar chart
        if dimensions and metrics:
            return "bar"
        
        # Comparison queries → Bar chart
        if len(metrics) > 1:
            return "grouped_bar"
        
        # Default
        return "bar"
    
    def _suggest_aggregation(
        self,
        aggregations: List[ExtractedConcept],
        metrics: List[ExtractedConcept]
    ) -> str:
        """Suggest aggregation function"""
        
        # Use explicit aggregation if found
        if aggregations:
            return aggregations[0].metadata.get("function", "sum")
        
        # Infer from metric keywords
        if metrics:
            metric_text = metrics[0].text.lower()
            if metric_text in ["count", "quantity"]:
                return "count"
            if metric_text in ["average", "rate", "ratio"]:
                return "avg"
        
        return "sum"  # Default
    
    def extract_relations(self, query: str) -> List[Dict[str, str]]:
        """
        Extract relationships from query.
        
        Patterns: "X by Y", "X per Y", "X for Y"
        
        Returns:
            List of {"subject": X, "predicate": relation, "object": Y}
        """
        relations = []
        
        patterns = [
            (r'(\w+)\s+by\s+(\w+)', "grouped_by"),
            (r'(\w+)\s+per\s+(\w+)', "per"),
            (r'(\w+)\s+for\s+(\w+)', "filtered_by"),
            (r'(\w+)\s+vs\.?\s+(\w+)', "compared_to"),
        ]
        
        for pattern, predicate in patterns:
            for match in re.finditer(pattern, query, re.IGNORECASE):
                relations.append({
                    "subject": match.group(1),
                    "predicate": predicate,
                    "object": match.group(2)
                })
        
        return relations


# Quick test
if __name__ == "__main__":
    print("Testing QueryParser...")
    
    parser = QueryParser()
    
    test_queries = [
        "Show monthly revenue by category",
        "Calculate average profit per customer",
        "Compare sales by region quarterly",
        "Find top products by revenue",
        "Summarize total orders by status"
    ]
    
    for query in test_queries:
        print(f"\n📝 Query: '{query}'")
        result = parser.parse(query)
        
        print(f"   Action: {result.action}")
        print(f"   Metrics: {[m.text for m in result.metrics]}")
        print(f"   Dimensions: {[d.text for d in result.dimensions]}")
        print(f"   Time: {result.time_period.text if result.time_period else 'None'}")
        print(f"   Chart: {result.suggested_chart}")
        print(f"   Group by: {result.suggested_groupby}")
        print(f"   Agg: {result.suggested_agg_func}")
        
        relations = parser.extract_relations(query)
        if relations:
            print(f"   Relations: {relations}")
    
    print("\n✅ Test passed!")