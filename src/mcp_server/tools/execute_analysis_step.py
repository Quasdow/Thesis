"""
Tool 5: execute_analysis_step
=============================
Purpose: Sequential Thinking - Step Execution

Executes individual steps from an analysis plan.
Part of the NEW Sequential Thinking module.
"""

from typing import Dict, Tuple, Optional
import json


def validate_execution_parameters(
    plan_id: str,
    step_id: Optional[int],
    execute_all: bool
) -> Tuple[bool, str]:
    """
    Validate execute_analysis_step parameters.
    
    Args:
        plan_id: ID of the plan
        step_id: Specific step to execute
        execute_all: Execute all steps flag
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not plan_id or not plan_id.strip():
        return False, "plan_id is required"
    
    if step_id is not None and step_id < 1:
        return False, "step_id must be a positive integer"
    
    if not isinstance(execute_all, bool):
        return False, "execute_all must be a boolean"
    
    return True, ""


def format_execution_result(result: Dict, format_type: str = "markdown") -> str:
    """
    Format step execution result.
    
    Args:
        result: Execution result dictionary
        format_type: Output format ('markdown', 'json', 'text')
    
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(result, indent=2, ensure_ascii=False)
    
    if format_type == "text":
        return _format_as_text(result)
    
    # Default: markdown
    return _format_as_markdown(result)


def _format_as_markdown(result: Dict) -> str:
    """Format as markdown."""
    output = "# ⚡ Step Execution Result\n\n"
    
    # Status indicator
    status = result.get('status', 'unknown')
    if status == 'completed':
        status_icon = "✅"
    elif status == 'failed':
        status_icon = "❌"
    elif status == 'pending':
        status_icon = "⏳"
    else:
        status_icon = "❓"
    
    output += f"**Status:** {status_icon} {status.upper()}\n"
    
    # Step info
    if 'step_id' in result:
        output += f"**Step ID:** {result['step_id']}\n"
    
    if 'execution_time' in result:
        output += f"**Execution Time:** {result['execution_time']:.3f}s\n"
    
    if 'progress' in result:
        output += f"**Progress:** {result['progress']}\n"
    
    if 'plan_status' in result:
        output += f"**Plan Status:** {result['plan_status']}\n"
    
    output += "\n"
    
    # Error
    if 'error' in result:
        output += "## ❌ Error\n\n"
        output += f"```\n{result['error']}\n```\n\n"
    
    # Result data
    if 'result' in result and result['result']:
        output += "## Result Data\n\n"
        
        res = result['result']
        if isinstance(res, dict):
            output += "```json\n"
            output += json.dumps(res, indent=2, ensure_ascii=False)[:1000]  # Truncate if too long
            if len(json.dumps(res)) > 1000:
                output += "\n... (truncated)"
            output += "\n```\n\n"
        else:
            output += f"```\n{str(res)[:500]}\n```\n\n"
    
    # Next steps
    if 'next_steps' in result and result['next_steps']:
        output += "## Next Steps Available\n\n"
        output += f"Ready to execute: {result['next_steps']}\n\n"
        output += "```python\n"
        output += f"# Execute next step:\n"
        output += f"execute_analysis_step(plan_id=\"...\", step_id={result['next_steps'][0]})\n"
        output += "```\n"
    
    # All steps completed
    if result.get('plan_status') == 'completed':
        output += "## 🎉 Plan Completed!\n\n"
        output += "All steps have been executed successfully.\n"
        
        if 'results' in result:
            output += "\n### Final Results Summary\n\n"
            output += "```json\n"
            output += json.dumps(result['results'], indent=2, ensure_ascii=False)[:2000]
            output += "\n```\n"
    
    return output


def _format_as_text(result: Dict) -> str:
    """Format as plain text."""
    lines = [
        "Step Execution Result",
        "=" * 40,
        f"Status: {result.get('status', 'unknown').upper()}",
    ]
    
    if 'step_id' in result:
        lines.append(f"Step ID: {result['step_id']}")
    
    if 'execution_time' in result:
        lines.append(f"Time: {result['execution_time']:.3f}s")
    
    if 'progress' in result:
        lines.append(f"Progress: {result['progress']}")
    
    if 'error' in result:
        lines.append(f"\nError: {result['error']}")
    
    if 'next_steps' in result and result['next_steps']:
        lines.append(f"\nNext steps: {result['next_steps']}")
    
    return "\n".join(lines)
