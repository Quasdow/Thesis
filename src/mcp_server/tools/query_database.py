"""
Tool: query_database (v2 - Conservative)
========================================

Purpose:
- Execute SQL queries against a single database
- Provide rich execution metadata for downstream intelligence layer

Design principles:
- No learning here
- No schema inference
- Emit execution + access metadata only
"""

from typing import Dict, Any, Optional, List, Tuple
import logging
import json

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_query_database_parameters(
    dsn: Optional[str],
    connection_name: Optional[str],
    query: str,
    supported_databases: List[str]
) -> Tuple[bool, str]:
    if not dsn and not connection_name:
        return False, "Either 'dsn' or 'connection_name' must be provided"

    if not query or not query.strip():
        return False, "Query cannot be empty"

    return True, ""


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def format_query_result(
    result: Dict[str, Any],
    format_type: str = "markdown"
) -> str:
    """
    Format query execution result.
    """
    if format_type == "json":
        return json.dumps(result, indent=2, default=str)

    if not result.get("success"):
        return f"## [X] Query Failed\n\n**Error:** {result.get('error', 'Unknown error')}"

    md = "## [OK] Query Executed Successfully\n\n"

    # Execution metadata
    md += "### Execution Info\n\n"
    md += f"- **Database Type:** {result.get('database_type', 'N/A')}\n"
    md += f"- **Execution Time:** {result.get('execution_time_seconds', 0):.4f}s\n"

    # Row / effect summary
    if result.get("row_count", 0) > 0:
        md += f"- **Rows Returned:** {result['row_count']:,}\n"
    elif result.get("affected_rows", 0) > 0:
        md += f"- **Rows Affected:** {result['affected_rows']:,}\n"
    else:
        md += "- **Result:** Query executed (no rows returned)\n"

    # Columns
    columns = result.get("columns", [])
    if columns:
        md += f"\n### Columns ({len(columns)})\n\n"
        md += ", ".join(f"`{c}`" for c in columns[:20])
        if len(columns) > 20:
            md += f", ... (+{len(columns) - 20} more)"
        md += "\n"

    # Data preview
    data = result.get("data", [])
    if data:
        md += "\n### Data Preview\n\n"
        display_cols = columns[:8]
        md += "| " + " | ".join(display_cols) + " |\n"
        md += "|" + "|".join(["---"] * len(display_cols)) + "|\n"

        for row in data[:10]:
            md += "| " + " | ".join(str(row.get(c, ""))[:30] for c in display_cols) + " |\n"

        if len(data) > 10:
            md += f"\n*... and {len(data) - 10} more rows*\n"

    # Warnings
    warnings = result.get("warnings", [])
    if warnings:
        md += "\n### Warnings\n\n"
        for w in warnings:
            md += f"- ⚠️ {w}\n"

    return md


# ---------------------------------------------------------------------------
# Intelligence metadata helper (NEW, conservative)
# ---------------------------------------------------------------------------

def attach_intelligence_metadata(
    result: Dict[str, Any],
    query: str,
    source: Optional[str]
) -> Dict[str, Any]:
    """
    Attach read-only intelligence metadata.
    This does NOT modify execution result semantics.
    """

    if not isinstance(result, dict):
        return result

    columns = result.get("columns", [])

    result["_intelligence"] = {
        "query": query,
        "source": source,
        "columns_accessed": columns,
        "row_count": result.get("row_count", 0),
        "success": result.get("success", False)
    }

    return result
