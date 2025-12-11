"""
Tool 4: plan_analysis
=====================
Purpose: Sequential Thinking - Query Decomposition

Decomposes complex analytical queries into executable steps.
Part of the NEW Sequential Thinking module.
"""

from typing import Dict, List, Tuple, Optional
import json


def validate_plan_parameters(
    query: str,
    available_sources: Optional[List[str]],
    max_steps: int
) -> Tuple[bool, str]:
    """
    Validate plan_analysis parameters.
    
    Args:
        query: User's analytical query
        available_sources: Data sources to consider
        max_steps: Maximum number of steps
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not query or not query.strip():
        return False, "Query is required"
    
    if len(query.strip()) < 5:
        return False, "Query is too short. Please provide a more detailed analysis request."
    
    valid_sources = ['olist', 'retail']
    if available_sources:
        for source in available_sources:
            if source not in valid_sources:
                return False, f"Invalid source: {source}. Valid sources: {valid_sources}"
    
    if max_steps < 1 or max_steps > 20:
        return False, "max_steps must be between 1 and 20"
    
    return True, ""


def format_plan_result(plan: Dict, format_type: str = "markdown") -> str:
    """
    Format analysis plan for output.
    
    Args:
        plan: Analysis plan dictionary
        format_type: Output format ('markdown', 'json', 'text')
    
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(plan, indent=2, ensure_ascii=False)
    
    if format_type == "text":
        return _format_as_text(plan)
    
    # Default: markdown
    return _format_as_markdown(plan)


def _format_as_markdown(plan: Dict) -> str:
    """Format as markdown."""
    output = "# 📋 Analysis Plan\n\n"
    
    # Header info
    output += f"**Plan ID:** `{plan.get('plan_id', 'N/A')}`\n"
    output += f"**Original Query:** {plan.get('original_query', 'N/A')}\n"
    output += f"**Status:** {plan.get('status', 'pending')}\n"
    output += f"**Created:** {plan.get('created_at', 'N/A')}\n"
    output += f"**Total Steps:** {plan.get('total_steps', 0)}\n"
    output += f"**Estimated Time:** {plan.get('estimated_total_time', 0):.1f}s\n\n"
    
    # Steps
    output += "## Execution Steps\n\n"
    
    steps = plan.get('steps', [])
    if not steps:
        output += "_No steps generated._\n\n"
    else:
        output += "```mermaid\nflowchart TD\n"
        
        for step in steps:
            step_id = step.get('step_id', 0)
            desc = step.get('description', 'Unknown')[:30]
            tool = step.get('tool_name', 'unknown')
            
            output += f"    S{step_id}[\"{step_id}. {desc}\"]\n"
            
            # Add edges for dependencies
            for dep in step.get('depends_on', []):
                output += f"    S{dep} --> S{step_id}\n"
        
        output += "```\n\n"
        
        # Step details table
        output += "| Step | Description | Tool | Dependencies | Est. Time |\n"
        output += "|------|-------------|------|--------------|----------|\n"
        
        for step in steps:
            step_id = step.get('step_id', 0)
            desc = step.get('description', 'Unknown')
            tool = step.get('tool_name', 'unknown')
            deps = step.get('depends_on', [])
            deps_str = ', '.join(str(d) for d in deps) if deps else '-'
            time = step.get('estimated_time_seconds', 0)
            
            output += f"| {step_id} | {desc} | `{tool}` | {deps_str} | {time:.1f}s |\n"
    
    # Usage
    output += "\n## How to Execute\n\n"
    output += f"```python\n"
    output += f"# Execute all steps at once:\n"
    output += f"execute_analysis_step(plan_id=\"{plan.get('plan_id', 'xxx')}\", execute_all=True)\n\n"
    output += f"# Or step by step:\n"
    output += f"execute_analysis_step(plan_id=\"{plan.get('plan_id', 'xxx')}\", step_id=1)\n"
    output += f"```\n"
    
    return output


def _format_as_text(plan: Dict) -> str:
    """Format as plain text."""
    lines = [
        "Analysis Plan",
        "=" * 40,
        f"Plan ID: {plan.get('plan_id', 'N/A')}",
        f"Query: {plan.get('original_query', 'N/A')}",
        f"Status: {plan.get('status', 'pending')}",
        f"Steps: {plan.get('total_steps', 0)}",
        f"Est. Time: {plan.get('estimated_total_time', 0):.1f}s",
        "",
        "Steps:",
        "-" * 20,
    ]
    
    for step in plan.get('steps', []):
        step_id = step.get('step_id', 0)
        desc = step.get('description', 'Unknown')
        tool = step.get('tool_name', 'unknown')
        deps = step.get('depends_on', [])
        
        deps_str = f" (after: {deps})" if deps else ""
        lines.append(f"  {step_id}. {desc} [{tool}]{deps_str}")
    
    return "\n".join(lines)
