"""
Step Executor
=============
Executes steps from analysis plans with dependency management.
"""

import time
from typing import Dict, Optional, Callable, Any
from datetime import datetime
import logging

from .step_registry import StepType, StepDefinition, AnalysisPlan
from .planner import AnalysisPlanner

logger = logging.getLogger(__name__)


class StepExecutor:
    """
    Executes analysis plan steps.
    
    Handles:
    - Dependency resolution
    - Tool routing
    - Result aggregation
    - Error handling
    """
    
    def __init__(
        self,
        planner: AnalysisPlanner,
        tool_handlers: Optional[Dict[str, Callable]] = None
    ):
        """
        Initialize executor.
        
        Args:
            planner: AnalysisPlanner instance
            tool_handlers: Dict mapping tool_name -> handler function
        """
        self.planner = planner
        self.tool_handlers = tool_handlers or {}
        self._execution_context: Dict[str, Dict] = {}
        
        logger.info("StepExecutor initialized")
    
    def register_handler(self, tool_name: str, handler: Callable):
        """Register a tool handler."""
        self.tool_handlers[tool_name] = handler
        logger.debug(f"Registered handler for: {tool_name}")
    
    async def execute_step(
        self,
        plan_id: str,
        step_id: Optional[int] = None,
        context: Optional[Dict] = None
    ) -> Dict:
        """
        Execute a single step from a plan.
        
        Args:
            plan_id: ID of the plan
            step_id: Specific step to execute (None = auto next)
            context: Additional context
            
        Returns:
            Execution result
        """
        plan = self.planner.get_plan(plan_id)
        if not plan:
            return {
                "status": "failed",
                "error": f"Plan {plan_id} not found"
            }
        
        # Determine which step to execute
        if step_id is None:
            executable_steps = plan.get_next_executable_steps()
            if not executable_steps:
                if plan.is_complete():
                    return {
                        "status": "completed",
                        "message": "All steps completed",
                        "plan_status": "completed",
                        "results": plan.results
                    }
                else:
                    return {
                        "status": "blocked",
                        "message": "No executable steps available",
                        "plan_status": plan.status
                    }
            step = executable_steps[0]
        else:
            step = next((s for s in plan.steps if s.step_id == step_id), None)
            if not step:
                return {
                    "status": "failed",
                    "error": f"Step {step_id} not found in plan"
                }
        
        # Check dependencies
        if not self._check_dependencies(plan, step):
            return {
                "status": "pending",
                "message": f"Waiting for dependencies: {step.depends_on}",
                "step_id": step.step_id
            }
        
        # Execute step
        logger.info(f"Executing step {step.step_id}: {step.description}")
        start_time = time.time()
        
        try:
            result = await self._execute_single_step(plan, step, context or {})
            execution_time = time.time() - start_time
            
            # Update plan
            self.planner.update_plan_status(plan_id, step.step_id, {
                "result": result,
                "execution_time": execution_time,
                "completed_at": datetime.now().isoformat()
            })
            
            # Get updated plan
            updated_plan = self.planner.get_plan(plan_id)
            next_steps = [s.step_id for s in updated_plan.get_next_executable_steps()]
            
            return {
                "step_id": step.step_id,
                "status": "completed",
                "result": result,
                "execution_time": execution_time,
                "next_steps": next_steps,
                "plan_status": updated_plan.status,
                "progress": updated_plan.get_progress()
            }
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Step execution failed: {e}")
            return {
                "step_id": step.step_id,
                "status": "failed",
                "error": str(e),
                "execution_time": execution_time,
                "plan_status": "failed"
            }
    
    async def execute_all(
        self,
        plan_id: str,
        stop_on_error: bool = True
    ) -> Dict:
        """
        Execute all remaining steps in a plan.
        
        Args:
            plan_id: ID of the plan
            stop_on_error: Stop if any step fails
            
        Returns:
            Execution summary
        """
        plan = self.planner.get_plan(plan_id)
        if not plan:
            return {"status": "failed", "error": f"Plan {plan_id} not found"}
        
        total_start = time.time()
        steps_executed = 0
        
        while True:
            result = await self.execute_step(plan_id)
            
            if result.get("status") == "completed" and result.get("plan_status") == "completed":
                break
            
            if result.get("status") == "failed":
                if stop_on_error:
                    return {
                        "plan_id": plan_id,
                        "status": "failed",
                        "steps_executed": steps_executed,
                        "error": result.get("error"),
                        "failed_step": result.get("step_id")
                    }
            
            if result.get("status") == "blocked":
                logger.warning("Execution blocked - no executable steps")
                break
            
            steps_executed += 1
            
            # Safety limit
            if steps_executed > len(plan.steps) * 2:
                logger.warning("Safety limit reached")
                break
        
        total_time = time.time() - total_start
        final_plan = self.planner.get_plan(plan_id)
        
        return {
            "plan_id": plan_id,
            "status": final_plan.status,
            "steps_executed": len(final_plan.results),
            "total_time": total_time,
            "results": final_plan.results
        }
    
    def _check_dependencies(self, plan: AnalysisPlan, step: StepDefinition) -> bool:
        """Check if all dependencies are completed."""
        completed_ids = set(plan.results.keys())
        return all(dep in completed_ids for dep in step.depends_on)
    
    async def _execute_single_step(
        self,
        plan: AnalysisPlan,
        step: StepDefinition,
        context: Dict
    ) -> Any:
        """Execute a single step."""
        # Get dependency results
        dependency_results = {
            dep_id: plan.results.get(dep_id, {}).get("result")
            for dep_id in step.depends_on
        }
        
        # Merge parameters
        params = {**step.parameters}
        if dependency_results:
            params["_dependency_results"] = dependency_results
        if context:
            params["_context"] = context
        
        # Route to handler
        if step.tool_name.startswith("_internal_"):
            return await self._handle_internal_step(step, params)
        elif step.tool_name in self.tool_handlers:
            handler = self.tool_handlers[step.tool_name]
            # Remove internal keys before calling handler
            clean_params = {k: v for k, v in params.items() if not k.startswith("_")}
            return await handler(**clean_params)
        else:
            raise ValueError(f"Unknown tool: {step.tool_name}")
    
    async def _handle_internal_step(
        self,
        step: StepDefinition,
        params: Dict
    ) -> Dict:
        """Handle internal operations."""
        dep_results = params.get("_dependency_results", {})
        
        if step.tool_name == "_internal_compare":
            return self._compare_results(dep_results, params.get("comparison_type", "generic"))
        
        elif step.tool_name == "_internal_sort":
            return self._sort_results(
                dep_results,
                top_n=params.get("top_n", 10),
                order=params.get("order", "desc")
            )
        
        elif step.tool_name == "_internal_compute":
            return self._compute_metric(
                dep_results,
                metric=params.get("metric", "sum")
            )
        
        elif step.tool_name == "_internal_transform":
            return {"status": "transformed", "data": dep_results}
        
        elif step.tool_name == "_internal_aggregate":
            return {"status": "aggregated", "data": dep_results}
        
        elif step.tool_name == "_internal_filter":
            return {"status": "filtered", "data": dep_results}
        
        return {"status": "unknown_internal_operation"}
    
    def _compare_results(self, results: Dict, comparison_type: str) -> Dict:
        """Compare results from multiple sources/periods."""
        comparison = {
            "type": comparison_type,
            "sources": list(results.keys()),
            "summary": {}
        }
        
        for key, result in results.items():
            if isinstance(result, dict) and "data" in result:
                data = result["data"]
                if isinstance(data, dict):
                    comparison["summary"][key] = {
                        "total": sum(data.values()),
                        "count": len(data)
                    }
                elif isinstance(data, list):
                    comparison["summary"][key] = {
                        "count": len(data)
                    }
        
        return comparison
    
    def _sort_results(self, results: Dict, top_n: int, order: str) -> Dict:
        """Sort and get top N results."""
        combined = []
        
        for step_id, result in results.items():
            if isinstance(result, dict) and "data" in result:
                data = result["data"]
                if isinstance(data, dict):
                    combined.extend(data.items())
                elif isinstance(data, list):
                    combined.extend(enumerate(data))
        
        reverse = order == "desc"
        sorted_data = sorted(
            combined,
            key=lambda x: x[1] if isinstance(x[1], (int, float)) else 0,
            reverse=reverse
        )
        
        return {
            "top_n": top_n,
            "order": order,
            "data": dict(sorted_data[:top_n])
        }
    
    def _compute_metric(self, results: Dict, metric: str) -> Dict:
        """Compute metrics from results."""
        if metric == "growth_rate":
            values = []
            for step_id, result in sorted(results.items()):
                if isinstance(result, dict) and "total" in result:
                    values.append(result["total"])
            
            if len(values) >= 2:
                growth = (values[-1] - values[0]) / values[0] * 100 if values[0] != 0 else 0
                return {
                    "metric": "growth_rate",
                    "value": growth,
                    "start_value": values[0],
                    "end_value": values[-1]
                }
        
        return {"metric": metric, "status": "computed"}
