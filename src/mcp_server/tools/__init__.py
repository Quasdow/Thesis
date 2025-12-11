"""
Tools Module
============
MCP Tool handlers for formatting and validation.

Tools:
    Tool 1: get_context_summary - Context persistence
    Tool 2: query_multi_source - Multi-source orchestration
    Tool 3: check_schema_drift - Schema evolution detection
    Tool 4: plan_analysis - Query decomposition (Sequential Thinking)
    Tool 5: execute_analysis_step - Step execution
    Tool 6: generate_analysis_code - Template-based code generation
    Tool 7: recall_similar_analysis - Memory-based recall
"""

from .get_context_summary import format_context_summary
from .query_multi_source import format_comparison_result, validate_query_parameters
from .check_schema_drift import format_drift_report, validate_drift_check_parameters
from .generate_analysis_code import format_code_generation_result, validate_generation_parameters
from .plan_analysis import format_plan_result, validate_plan_parameters
from .execute_analysis_step import format_execution_result, validate_execution_parameters
from .recall_similar_analysis import format_recall_result, validate_recall_parameters

__all__ = [
    # Tool 1
    'format_context_summary',
    # Tool 2
    'format_comparison_result',
    'validate_query_parameters',
    # Tool 3
    'format_drift_report',
    'validate_drift_check_parameters',
    # Tool 4
    'format_plan_result',
    'validate_plan_parameters',
    # Tool 5
    'format_execution_result',
    'validate_execution_parameters',
    # Tool 6
    'format_code_generation_result',
    'validate_generation_parameters',
    # Tool 7
    'format_recall_result',
    'validate_recall_parameters',
]
