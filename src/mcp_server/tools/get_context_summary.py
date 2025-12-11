"""
Tool 1: get_context_summary
===========================
Purpose: Solve Limitation #1 - Context Persistence

Provides formatting utilities for context summary output.
"""

from typing import Dict
import json


def format_context_summary(summary: Dict, format_type: str = "markdown") -> str:
    """
    Format context summary for output.
    
    Args:
        summary: Context summary dictionary
        format_type: Output format ('markdown', 'json', 'text')
    
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(summary, indent=2, ensure_ascii=False)
    
    if format_type == "text":
        return _format_as_text(summary)
    
    # Default: markdown
    return _format_as_markdown(summary)


def _format_as_markdown(summary: Dict) -> str:
    """Format as markdown."""
    response = "# Analytics Context Summary\n\n"
    response += f"**Last Updated:** {summary['last_updated']}\n"
    response += f"**Total Datasets:** {summary['metadata'].get('total_datasets', 0)}\n"
    response += f"**Total Rows:** {summary['metadata'].get('total_rows', 0):,}\n"
    response += f"**Cached Queries:** {summary['cached_queries']}\n\n"
    
    response += "## Data Sources\n\n"
    
    for source_name, source_data in summary['sources'].items():
        response += f"### {source_name.upper()}\n"
        response += f"- **Type:** {source_data.get('type', 'unknown')}\n"
        response += f"- **Loaded:** {source_data.get('loaded_at', 'N/A')}\n"
        
        if source_data.get('type') == 'csv':
            datasets = source_data.get('datasets', {})
            response += f"- **Datasets:** {len(datasets)}\n\n"
            
            for dataset_name, dataset in datasets.items():
                response += f"#### {dataset_name}\n"
                response += f"- Rows: {dataset.get('row_count', 0):,}\n"
                response += f"- Columns: {dataset.get('column_count', 0)}\n"
                response += f"- Fingerprint: `{dataset.get('schema_fingerprint', 'N/A')}`\n"
                columns = dataset.get('columns', [])
                if columns:
                    response += f"- Columns: `{', '.join(str(c) for c in columns)}`\n"
                response += "\n"
        
        elif source_data.get('type') == 'postgresql':
            response += f"- **Database:** {source_data.get('database', 'N/A')}\n"
            response += f"- **Rows:** {source_data.get('row_count', 0):,}\n"
            response += f"- **Columns:** {source_data.get('column_count', 0)}\n"
            response += f"- **Fingerprint:** `{source_data.get('schema_fingerprint', 'N/A')}`\n"
            columns = source_data.get('columns', [])
            if columns:
                response += f"- **Columns:** `{', '.join(str(c) for c in columns)}`\n"
            response += "\n"
    
    response += "## Known Relationships\n\n"
    for rel_name, rel_data in summary.get('relationships', {}).items():
        response += f"- **{rel_name}**\n"
        response += f"  - Key: `{rel_data.get('key', 'N/A')}`\n"
        response += f"  - Type: {rel_data.get('type', 'N/A')}\n"
    
    return response


def _format_as_text(summary: Dict) -> str:
    """Format as plain text."""
    lines = [
        "Analytics Context Summary",
        "=" * 40,
        f"Last Updated: {summary['last_updated']}",
        f"Total Datasets: {summary['metadata'].get('total_datasets', 0)}",
        f"Total Rows: {summary['metadata'].get('total_rows', 0):,}",
        f"Cached Queries: {summary['cached_queries']}",
        "",
        "Data Sources:",
        "-" * 20,
    ]
    
    for source_name, source_data in summary['sources'].items():
        lines.append(f"\n{source_name.upper()}:")
        lines.append(f"  Type: {source_data.get('type', 'unknown')}")
        lines.append(f"  Loaded: {source_data.get('loaded_at', 'N/A')}")
        
        if source_data.get('type') == 'csv':
            for dataset_name, dataset in source_data.get('datasets', {}).items():
                lines.append(f"  {dataset_name}: {dataset.get('row_count', 0):,} rows")
        elif source_data.get('type') == 'postgresql':
            lines.append(f"  Database: {source_data.get('database', 'N/A')}")
            lines.append(f"  Rows: {source_data.get('row_count', 0):,}")
    
    return "\n".join(lines)
