"""
Analysis Planner
================
Decomposes complex analytical queries into executable steps.

Uses rule-based approach (no LLM) for:
- Fast response time
- Deterministic results
- No external dependencies
"""

import re
import uuid
import json
from pathlib import Path
from datetime import datetime
from typing import List, Optional, Dict, Set
import logging

from .step_registry import (
    StepType, StepDefinition, AnalysisPlan, 
    QUERY_PATTERNS, STEP_TOOL_MAPPING
)

logger = logging.getLogger(__name__)


class AnalysisPlanner:
    """
    Rule-based analysis planner.
    
    Decomposes complex queries into executable steps without using LLM.
    This ensures fast, deterministic plan generation.
    """
    
    def __init__(self, plans_dir: Optional[Path] = None):
        """
        Initialize planner.
        
        Args:
            plans_dir: Directory to store plans (optional)
        """
        if plans_dir:
            self.plans_dir = Path(plans_dir)
            self.plans_dir.mkdir(parents=True, exist_ok=True)
        else:
            self.plans_dir = None
        
        self._active_plans: Dict[str, AnalysisPlan] = {}
        
        logger.info("AnalysisPlanner initialized")
    
    def create_plan(
        self,
        query: str,
        available_sources: Optional[List[str]] = None,
        max_steps: int = 10
    ) -> AnalysisPlan:
        """
        Create analysis plan from natural language query.
        
        Args:
            query: User's analytical query
            available_sources: Data sources to consider
            max_steps: Maximum steps allowed
            
        Returns:
            AnalysisPlan object
        """
        if available_sources is None:
            available_sources = ["olist", "retail"]
        
        plan_id = str(uuid.uuid4())[:8]
        query_lower = query.lower()
        
        logger.info(f"Creating plan for query: {query[:50]}...")
        
        # Decompose query into steps
        steps = self._decompose_query(query_lower, available_sources)
        
        # Limit steps
        steps = steps[:max_steps]
        
        # Create plan
        plan = AnalysisPlan(
            plan_id=plan_id,
            original_query=query,
            steps=steps,
            created_at=datetime.now().isoformat(),
            status="pending"
        )
        
        # Store plan
        self._active_plans[plan_id] = plan
        if self.plans_dir:
            self._save_plan(plan)
        
        logger.info(f"Plan created: {plan_id} with {len(steps)} steps")
        
        return plan
    
    def _decompose_query(
        self,
        query: str,
        sources: List[str]
    ) -> List[StepDefinition]:
        """
        Rule-based query decomposition.
        
        Args:
            query: Lowercase query string
            sources: Available data sources
            
        Returns:
            List of step definitions
        """
        steps = []
        step_id = 1
        
        # Detect query types
        detected_types = self._detect_query_types(query)
        
        logger.debug(f"Detected query types: {detected_types}")
        
        # === STEP GENERATION RULES ===
        
        # Rule 1: Comparison queries (vs, compare)
        if "compare" in detected_types or "vs" in query:
            if self._needs_multi_source(query, sources):
                # Compare across sources
                for source in sources:
                    steps.append(StepDefinition(
                        step_id=step_id,
                        step_type=StepType.QUERY_DATA,
                        description=f"Query data from {source}",
                        tool_name="query_multi_source",
                        parameters={
                            "sources": [source],
                            "query_type": self._detect_metric_type(query)
                        },
                        depends_on=[],
                        estimated_time_seconds=2.0
                    ))
                    step_id += 1
                
                # Add comparison step
                steps.append(StepDefinition(
                    step_id=step_id,
                    step_type=StepType.COMPARE,
                    description="Compare results across sources",
                    tool_name="_internal_compare",
                    parameters={"comparison_type": "cross_source"},
                    depends_on=list(range(1, step_id)),
                    estimated_time_seconds=0.5
                ))
                step_id += 1
            
            elif self._needs_time_comparison(query):
                # Compare across time periods
                periods = self._extract_time_periods(query)
                for period in periods:
                    steps.append(StepDefinition(
                        step_id=step_id,
                        step_type=StepType.QUERY_DATA,
                        description=f"Query data for {period}",
                        tool_name="query_multi_source",
                        parameters={
                            "sources": sources,
                            "time_filter": period,
                            "query_type": self._detect_metric_type(query)
                        },
                        depends_on=[],
                        estimated_time_seconds=2.5
                    ))
                    step_id += 1
                
                # Add comparison step
                steps.append(StepDefinition(
                    step_id=step_id,
                    step_type=StepType.COMPARE,
                    description="Compare results across time periods",
                    tool_name="_internal_compare",
                    parameters={"comparison_type": "temporal"},
                    depends_on=list(range(1, step_id)),
                    estimated_time_seconds=0.5
                ))
                step_id += 1
        
        # Rule 2: Simple query - single data fetch
        if not steps:
            steps.append(StepDefinition(
                step_id=step_id,
                step_type=StepType.QUERY_DATA,
                description="Query data from all sources",
                tool_name="query_multi_source",
                parameters={
                    "sources": sources,
                    "query_type": self._detect_metric_type(query)
                },
                depends_on=[],
                estimated_time_seconds=2.5
            ))
            step_id += 1
        
        # Rule 3: Top N detection
        if "top_n" in detected_types:
            top_n = self._extract_top_n(query)
            steps.append(StepDefinition(
                step_id=step_id,
                step_type=StepType.SORT,
                description=f"Get top {top_n} results",
                tool_name="_internal_sort",
                parameters={"top_n": top_n, "order": "desc"},
                depends_on=[step_id - 1],
                estimated_time_seconds=0.2
            ))
            step_id += 1
        
        # Rule 4: Growth calculation
        if "growth" in detected_types:
            steps.append(StepDefinition(
                step_id=step_id,
                step_type=StepType.COMPUTE,
                description="Calculate growth rates",
                tool_name="_internal_compute",
                parameters={"metric": "growth_rate"},
                depends_on=[s.step_id for s in steps if s.step_type == StepType.QUERY_DATA],
                estimated_time_seconds=0.3
            ))
            step_id += 1
        
        # Rule 5: Visualization request
        if "visualize" in detected_types:
            steps.append(StepDefinition(
                step_id=step_id,
                step_type=StepType.VISUALIZE,
                description="Generate visualization code",
                tool_name="generate_analysis_code",
                parameters={
                    "include_visualization": True,
                    "chart_type": self._detect_chart_type(query)
                },
                depends_on=[step_id - 1],
                estimated_time_seconds=0.5
            ))
            step_id += 1
        
        # Rule 6: Final code generation (if not already added)
        if not any(s.step_type == StepType.GENERATE_CODE for s in steps):
            steps.append(StepDefinition(
                step_id=step_id,
                step_type=StepType.GENERATE_CODE,
                description="Generate complete analysis code",
                tool_name="generate_analysis_code",
                parameters={
                    "analysis_type": self._detect_analysis_type(query),
                    "include_visualization": "visualize" in detected_types
                },
                depends_on=[step_id - 1] if steps else [],
                estimated_time_seconds=0.1
            ))
        
        return steps
    
    def _detect_query_types(self, query: str) -> Set[str]:
        """Detect query types from patterns."""
        detected = set()
        for query_type, patterns in QUERY_PATTERNS.items():
            if any(p in query for p in patterns):
                detected.add(query_type)
        return detected
    
    def _needs_multi_source(self, query: str, sources: List[str]) -> bool:
        """Check if query needs multiple source comparison."""
        source_mentions = sum(1 for s in sources if s.lower() in query)
        return source_mentions >= 2 or "all sources" in query or "tất cả" in query
    
    def _needs_time_comparison(self, query: str) -> bool:
        """Check if query needs time-based comparison."""
        time_patterns = [
            r"q[1-4]\s*(vs|và|and)\s*q[1-4]",
            r"(tháng|month)\s*\d+\s*(vs|và|and)",
            r"(năm|year)\s*\d{4}\s*(vs|và|and)",
        ]
        return any(re.search(p, query, re.IGNORECASE) for p in time_patterns)
    
    def _extract_time_periods(self, query: str) -> List[str]:
        """Extract time periods from query."""
        periods = []
        
        # Match Q1, Q2, etc.
        q_matches = re.findall(r"q([1-4])", query, re.IGNORECASE)
        for q in q_matches:
            periods.append(f"Q{q}")
        
        # Match months
        month_matches = re.findall(r"(tháng|month)\s*(\d+)", query, re.IGNORECASE)
        for _, m in month_matches:
            periods.append(f"month_{m}")
        
        return periods if periods else ["current"]
    
    def _extract_top_n(self, query: str) -> int:
        """Extract N from 'top N' queries."""
        match = re.search(r"top\s*(\d+)", query, re.IGNORECASE)
        return int(match.group(1)) if match else 10
    
    def _detect_metric_type(self, query: str) -> str:
        """
        Detect the metric type from query.
        
        Note: Returns only query types supported by query_multi_source:
        - revenue_by_category (default)
        - custom
        
        Customer and product queries are mapped to custom type.
        """
        if any(w in query for w in ["doanh thu", "revenue", "sales", "category", "danh mục"]):
            return "revenue_by_category"
        elif any(w in query for w in ["đơn hàng", "orders", "order"]):
            return "revenue_by_category"  # Use revenue query for order counts
        elif any(w in query for w in ["khách hàng", "customer", "client"]):
            return "custom"  # Customer queries require custom handling
        elif any(w in query for w in ["sản phẩm", "product"]):
            return "custom"  # Product queries require custom handling
        return "revenue_by_category"  # default
    
    def _detect_chart_type(self, query: str) -> str:
        """Detect appropriate chart type."""
        if any(w in query for w in ["line", "đường", "trend", "xu hướng"]):
            return "line"
        elif any(w in query for w in ["bar", "cột", "column"]):
            return "bar"
        elif any(w in query for w in ["pie", "tròn", "phần trăm"]):
            return "pie"
        return "bar"  # default
    
    def _detect_analysis_type(self, query: str) -> str:
        """Detect analysis template type."""
        if "category" in query or "danh mục" in query:
            return "revenue_by_category"
        elif "customer" in query or "khách hàng" in query:
            return "customer_segmentation"
        elif "time" in query or "thời gian" in query or "trend" in query:
            return "time_series_analysis"
        return "revenue_by_category"
    
    def _save_plan(self, plan: AnalysisPlan) -> None:
        """Save plan to file."""
        if not self.plans_dir:
            return
        
        plan_file = self.plans_dir / f"{plan.plan_id}.json"
        with open(plan_file, 'w', encoding='utf-8') as f:
            json.dump(plan.to_dict(), f, indent=2, ensure_ascii=False)
    
    def get_plan(self, plan_id: str) -> Optional[AnalysisPlan]:
        """Get plan by ID."""
        if plan_id in self._active_plans:
            return self._active_plans[plan_id]
        
        if self.plans_dir:
            plan_file = self.plans_dir / f"{plan_id}.json"
            if plan_file.exists():
                with open(plan_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                plan = AnalysisPlan.from_dict(data)
                self._active_plans[plan_id] = plan
                return plan
        
        return None
    
    def update_plan_status(
        self,
        plan_id: str,
        step_id: int,
        result: Dict
    ) -> AnalysisPlan:
        """Update plan with step result."""
        plan = self.get_plan(plan_id)
        if not plan:
            raise ValueError(f"Plan {plan_id} not found")
        
        plan.results[step_id] = result
        plan.current_step = step_id
        
        # Update status
        if len(plan.results) == len(plan.steps):
            plan.status = "completed"
        else:
            plan.status = "in_progress"
        
        if self.plans_dir:
            self._save_plan(plan)
        
        return plan