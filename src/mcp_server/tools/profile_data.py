"""
Profile Data Tool
=================
MCP tool for data profiling and quality analysis.

Provides comprehensive data profiling, quality checks,
and validation capabilities through MCP interface.
"""

from typing import Dict, Any, Optional, List
import logging
import json

logger = logging.getLogger(__name__)


def format_profile_summary(profile: Dict[str, Any]) -> str:
    """
    Format profile for MCP response.
    
    Args:
        profile: Profile dictionary from DataProfiler
        
    Returns:
        Formatted markdown string
    """
    lines = [
        f"## Data Profile: {profile.get('name', 'dataset')}",
        "",
        "### Overview",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Rows | {profile.get('row_count', 0):,} |",
        f"| Columns | {profile.get('column_count', 0)} |",
        f"| Memory | {profile.get('memory_usage_mb', 0):.2f} MB |",
        f"| Missing | {profile.get('total_missing_percent', 0):.1f}% |",
        f"| Duplicates | {profile.get('duplicate_rows', 0):,} ({profile.get('duplicate_percent', 0):.1f}%) |",
        ""
    ]
    
    # Column type distribution
    col_types = profile.get('column_types', {})
    if col_types:
        lines.extend([
            "### Column Types",
            "",
            f"- Numeric: {col_types.get('numeric', 0)}",
            f"- String: {col_types.get('string', 0)}",
            f"- Datetime: {col_types.get('datetime', 0)}",
            f"- Boolean: {col_types.get('boolean', 0)}",
            f"- Other: {col_types.get('other', 0)}",
            ""
        ])
    
    # Warnings
    warnings = profile.get('warnings', [])
    if warnings:
        lines.extend([
            "### Warnings",
            ""
        ])
        for warning in warnings[:10]:
            lines.append(f"- {warning}")
        lines.append("")
    
    # Column summary (top 10)
    columns = profile.get('columns', {})
    if columns:
        lines.extend([
            "### Column Summary (Top 10)",
            "",
            "| Column | Type | Missing% | Unique% |",
            "|--------|------|----------|---------|"
        ])
        
        for col_name, col_info in list(columns.items())[:10]:
            lines.append(
                f"| {col_name[:20]} | {col_info.get('dtype', 'N/A')[:15]} | "
                f"{col_info.get('missing_percent', 0):.1f}% | "
                f"{col_info.get('unique_percent', 0):.1f}% |"
            )
        
        if len(columns) > 10:
            lines.append(f"\n*... and {len(columns) - 10} more columns*")
        lines.append("")
    
    return "\n".join(lines)


def format_quality_summary(report: Dict[str, Any]) -> str:
    """
    Format quality report for MCP response.
    
    Args:
        report: Quality report dictionary
        
    Returns:
        Formatted markdown string
    """
    scores = report.get('scores', {})
    issue_counts = report.get('issue_counts', {})
    
    def score_status(score):
        if score >= 90: return "[OK]"
        elif score >= 70: return "[!]"
        else: return "[X]"
    
    lines = [
        f"## Data Quality Report: {report.get('dataset_name', 'dataset')}",
        "",
        "### Quality Scores",
        "",
        f"| Dimension | Score | Status |",
        f"|-----------|-------|--------|",
        f"| Overall | {scores.get('overall', 0):.1f} | {score_status(scores.get('overall', 0))} |",
        f"| Completeness | {scores.get('completeness', 0):.1f} | {score_status(scores.get('completeness', 0))} |",
        f"| Uniqueness | {scores.get('uniqueness', 0):.1f} | {score_status(scores.get('uniqueness', 0))} |",
        f"| Validity | {scores.get('validity', 0):.1f} | {score_status(scores.get('validity', 0))} |",
        f"| Consistency | {scores.get('consistency', 0):.1f} | {score_status(scores.get('consistency', 0))} |",
        "",
        "### Issue Summary",
        "",
        f"- **Critical:** {issue_counts.get('critical', 0)}",
        f"- **Errors:** {issue_counts.get('error', 0)}",
        f"- **Warnings:** {issue_counts.get('warning', 0)}",
        f"- **Info:** {issue_counts.get('info', 0)}",
        f"- **Total:** {issue_counts.get('total', 0)}",
        ""
    ]
    
    # Top issues
    issues = report.get('issues', [])
    if issues:
        lines.extend([
            "### Top Issues",
            ""
        ])
        
        # Sort by severity
        severity_order = {"critical": 0, "error": 1, "warning": 2, "info": 3}
        sorted_issues = sorted(issues, key=lambda x: severity_order.get(x.get('severity', 'info'), 4))
        
        for issue in sorted_issues[:10]:
            severity = issue.get('severity', 'info').upper()
            col = f" - `{issue.get('column')}`" if issue.get('column') else ""
            lines.append(f"- **[{severity}]** {issue.get('issue_type', 'unknown')}{col}")
            lines.append(f"  - {issue.get('message', 'No message')}")
            if issue.get('suggestion'):
                lines.append(f"  - *Suggestion:* {issue.get('suggestion')}")
        
        if len(issues) > 10:
            lines.append(f"\n*... and {len(issues) - 10} more issues*")
        lines.append("")
    
    return "\n".join(lines)


def format_validation_summary(report: Dict[str, Any]) -> str:
    """
    Format validation report for MCP response.
    
    Args:
        report: Validation report dictionary
        
    Returns:
        Formatted markdown string
    """
    lines = [
        f"## Validation Report: {report.get('dataset_name', 'dataset')}",
        "",
        "### Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Rows Validated | {report.get('row_count', 0):,} |",
        f"| Rules Applied | {report.get('rules_count', 0)} |",
        f"| Passed | {report.get('passed_count', 0)} |",
        f"| Failed | {report.get('failed_count', 0)} |",
        f"| Pass Rate | {report.get('pass_rate', 0):.1f}% |",
        ""
    ]
    
    results = report.get('results', [])
    if results:
        # Passed rules
        passed = [r for r in results if r.get('passed')]
        if passed:
            lines.extend([
                "### Passed Rules",
                ""
            ])
            for r in passed[:5]:
                col = f" (`{r.get('column')}`)" if r.get('column') else ""
                lines.append(f"- [OK] {r.get('rule_name', 'unknown')}{col}")
            if len(passed) > 5:
                lines.append(f"- ... and {len(passed) - 5} more passed")
            lines.append("")
        
        # Failed rules
        failed = [r for r in results if not r.get('passed')]
        if failed:
            lines.extend([
                "### Failed Rules",
                ""
            ])
            for r in failed:
                col = f" (`{r.get('column')}`)" if r.get('column') else ""
                lines.append(f"- [X] **{r.get('rule_name', 'unknown')}**{col}")
                lines.append(f"  - {r.get('message', 'No message')}")
                if r.get('failed_count', 0) > 0:
                    lines.append(f"  - Failed: {r.get('failed_count'):,} rows ({r.get('failed_percent', 0):.1f}%)")
            lines.append("")
    
    return "\n".join(lines)


def format_combined_summary(
    profile: Optional[Dict[str, Any]] = None,
    quality: Optional[Dict[str, Any]] = None,
    validation: Optional[Dict[str, Any]] = None
) -> str:
    """
    Format combined analysis summary.
    
    Args:
        profile: Profile dictionary
        quality: Quality report dictionary
        validation: Validation report dictionary
        
    Returns:
        Combined formatted markdown
    """
    sections = []
    
    if profile:
        sections.append(format_profile_summary(profile))
    
    if quality:
        sections.append(format_quality_summary(quality))
    
    if validation:
        sections.append(format_validation_summary(validation))
    
    if not sections:
        return "No analysis results available."
    
    return "\n---\n\n".join(sections)


# Quick profiling helpers
def quick_stats(df) -> Dict[str, Any]:
    """
    Generate quick statistics without full profiling.
    
    Args:
        df: DataFrame to analyze
        
    Returns:
        Dictionary with basic stats
    """
    try:
        import pandas as pd
        
        return {
            "rows": len(df),
            "columns": len(df.columns),
            "memory_mb": round(df.memory_usage(deep=True).sum() / (1024 * 1024), 2),
            "missing_cells": int(df.isna().sum().sum()),
            "missing_percent": round(df.isna().sum().sum() / (len(df) * len(df.columns)) * 100, 2),
            "duplicate_rows": int(df.duplicated().sum()),
            "dtypes": df.dtypes.astype(str).to_dict(),
            "columns_list": list(df.columns)
        }
    except Exception as e:
        logger.error(f"Quick stats failed: {e}")
        return {"error": str(e)}