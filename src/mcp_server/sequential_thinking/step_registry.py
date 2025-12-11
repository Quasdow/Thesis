"""
Step Registry
=============
Defines step types and data structures for analysis plans.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import List, Dict, Set
from datetime import datetime


class StepType(Enum):
    """Types of steps that can be executed in an analysis plan."""
    QUERY_DATA = "query_data"           # Query data from sources
    TRANSFORM = "transform"              # Transform/clean data
    AGGREGATE = "aggregate"              # Aggregate data
    COMPARE = "compare"                  # Compare datasets
    COMPUTE = "compute"                  # Compute metrics
    FILTER = "filter"                    # Filter data
    SORT = "sort"                        # Sort and rank
    VISUALIZE = "visualize"              # Generate visualization
    GENERATE_CODE = "generate_code"      # Generate Python code


@dataclass
class StepDefinition:
    """Definition of a single step in an analysis plan."""
    step_id: int
    step_type: StepType
    description: str
    tool_name: str                       # MCP tool to call
    parameters: Dict = field(default_factory=dict)
    depends_on: List[int] = field(default_factory=list)
    estimated_time_seconds: float = 1.0
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return {
            "step_id": self.step_id,
            "step_type": self.step_type.value,
            "description": self.description,
            "tool_name": self.tool_name,
            "parameters": self.parameters,
            "depends_on": self.depends_on,
            "estimated_time_seconds": self.estimated_time_seconds
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> "StepDefinition":
        """Create from dictionary."""
        return cls(
            step_id=data["step_id"],
            step_type=StepType(data["step_type"]),
            description=data["description"],
            tool_name=data["tool_name"],
            parameters=data.get("parameters", {}),
            depends_on=data.get("depends_on", []),
            estimated_time_seconds=data.get("estimated_time_seconds", 1.0)
        )


@dataclass
class AnalysisPlan:
    """Complete analysis plan with multiple steps."""
    plan_id: str
    original_query: str
    steps: List[StepDefinition]
    created_at: str
    status: str = "pending"  # pending, in_progress, completed, failed
    current_step: int = 0
    results: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """Convert to dictionary for serialization."""
        return {
            "plan_id": self.plan_id,
            "original_query": self.original_query,
            "steps": [s.to_dict() for s in self.steps],
            "created_at": self.created_at,
            "status": self.status,
            "current_step": self.current_step,
            "results": self.results,
            "total_steps": len(self.steps),
            "estimated_total_time": sum(s.estimated_time_seconds for s in self.steps)
        }
    
    @classmethod
    def from_dict(cls, data: Dict) -> "AnalysisPlan":
        """Create from dictionary."""
        return cls(
            plan_id=data["plan_id"],
            original_query=data["original_query"],
            steps=[StepDefinition.from_dict(s) for s in data["steps"]],
            created_at=data["created_at"],
            status=data.get("status", "pending"),
            current_step=data.get("current_step", 0),
            results=data.get("results", {})
        )
    
    def get_next_executable_steps(self) -> List[StepDefinition]:
        """Find steps that can be executed (all dependencies completed)."""
        completed_ids = set(self.results.keys())
        executable = []
        
        for step in self.steps:
            # Skip already completed steps
            if step.step_id in completed_ids:
                continue
            
            # Check if all dependencies are completed
            if all(dep in completed_ids for dep in step.depends_on):
                executable.append(step)
        
        return executable
    
    def is_complete(self) -> bool:
        """Check if all steps are completed."""
        return len(self.results) == len(self.steps)
    
    def get_progress(self) -> str:
        """Get progress string."""
        return f"{len(self.results)}/{len(self.steps)}"


# Query patterns for detecting analysis types
QUERY_PATTERNS = {
    "compare": ["so sánh", "compare", "vs", "versus", "đối chiếu", "khác biệt"],
    "trend": ["xu hướng", "trend", "theo thời gian", "over time", "monthly", "daily", "yearly"],
    "top_n": ["top", "cao nhất", "highest", "best", "worst", "thấp nhất", "leading"],
    "aggregate": ["tổng", "sum", "total", "average", "mean", "count", "đếm"],
    "filter": ["lọc", "filter", "where", "chỉ", "only", "exclude"],
    "growth": ["tăng trưởng", "growth", "change", "thay đổi", "percent change"],
    "segment": ["phân khúc", "segment", "group by", "category", "danh mục"],
    "visualize": ["visualize", "chart", "plot", "biểu đồ", "vẽ", "graph"],
}


# Tool mapping for step types
STEP_TOOL_MAPPING = {
    StepType.QUERY_DATA: "query_multi_source",
    StepType.GENERATE_CODE: "generate_analysis_code",
    StepType.VISUALIZE: "generate_analysis_code",
    StepType.TRANSFORM: "_internal_transform",
    StepType.AGGREGATE: "_internal_aggregate",
    StepType.COMPARE: "_internal_compare",
    StepType.COMPUTE: "_internal_compute",
    StepType.FILTER: "_internal_filter",
    StepType.SORT: "_internal_sort",
}
