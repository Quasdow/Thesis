"""
Tool: get_context_summary (v2 - Conservative)
=============================================

Purpose:
- Provide a comprehensive snapshot of the current analytics context
- Explain available data, schemas, and relationships
- Expose intelligence-layer status (read-only)

Design principles:
- No learning
- No mutation
- No control flow decisions
"""

from typing import Dict, Any
import json
import logging

logger = logging.getLogger(__name__)


async def get_context_summary_impl(
    reload: bool = False,
    format: str = "json",
    **kwargs
) -> Dict[str, Any]:
    """
    Get analytics context summary.

    Args:
        reload: Force reload context from storage
        format: json | markdown | text

    Returns:
        dict: Context summary
    """

    try:
        # Lazy import from server (already initialized)
        from mcp_server.server import context_manager, awam_engine, schema_gravity

        if context_manager is None:
            return {
                "success": False,
                "error": "ContextManager not initialized"
            }

        # Reload if requested
        if reload:
            context_manager.load_context(force_reload=True)

        summary = context_manager.get_context_summary()

        # ------------------------------------------------------------------
        # Intelligence status (READ-ONLY, no inference)
        # ------------------------------------------------------------------
        intelligence_status = {
            "analysis_memory_enabled": awam_engine is not None,
            "schema_gravity_enabled": schema_gravity is not None
        }

        if awam_engine:
            try:
                intelligence_status["analysis_memory_stats"] = awam_engine.get_statistics()
            except Exception as e:
                intelligence_status["analysis_memory_stats"] = {
                    "error": str(e)
                }

        if schema_gravity:
            try:
                intelligence_status["schema_gravity_stats"] = schema_gravity.get_statistics()
            except Exception as e:
                intelligence_status["schema_gravity_stats"] = {
                    "error": str(e)
                }

        result = {
            "success": True,
            "context": summary,
            "intelligence_status": intelligence_status
        }

        if format == "json":
            return result

        if format == "text":
            return {
                "success": True,
                "text": _format_as_text(result)
            }

        # markdown
        return {
            "success": True,
            "markdown": _format_as_markdown(result)
        }

    except Exception as e:
        logger.error(f"get_context_summary failed: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e)
        }


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def _format_as_markdown(payload: Dict[str, Any]) -> str:
    ctx = payload["context"]
    intel = payload["intelligence_status"]

    md = "# Analytics Context Summary\n\n"

    md += f"**Last Updated:** {ctx.get('last_updated', 'N/A')}\n\n"

    meta = ctx.get("metadata", {})
    md += "## Overview\n\n"
    md += f"- **Total Datasets:** {meta.get('total_datasets', 0)}\n"
    md += f"- **Total Rows:** {meta.get('total_rows', 0):,}\n"
    md += f"- **Cached Queries:** {ctx.get('cached_queries', 0)}\n\n"

    md += "## Data Sources\n\n"
    for source, data in ctx.get("sources", {}).items():
        md += f"### {source}\n"
        md += f"- Type: {data.get('type', 'unknown')}\n"
        md += f"- Loaded At: {data.get('loaded_at', 'N/A')}\n"

        if "datasets" in data:
            md += f"- Datasets: {len(data['datasets'])}\n"
            for ds_name, ds in data["datasets"].items():
                md += f"  - **{ds_name}**: {ds.get('row_count', 0):,} rows, "
                md += f"{ds.get('column_count', 0)} columns\n"
        md += "\n"

    md += "## Relationships\n\n"
    for rel, rel_data in ctx.get("relationships", {}).items():
        md += f"- **{rel}**: {rel_data.get('type', 'N/A')} "
        md += f"(key: `{rel_data.get('key', 'N/A')}`)\n"
    md += "\n"

    md += "## Intelligence Layer Status\n\n"
    md += f"- Analysis Memory Enabled: {'✅' if intel['analysis_memory_enabled'] else '❌'}\n"
    md += f"- Schema Gravity Enabled: {'✅' if intel['schema_gravity_enabled'] else '❌'}\n\n"

    if intel.get("analysis_memory_stats"):
        md += "### Analysis Memory Stats\n"
        for k, v in intel["analysis_memory_stats"].items():
            md += f"- {k}: {v}\n"
        md += "\n"

    if intel.get("schema_gravity_stats"):
        md += "### Schema Gravity Stats\n"
        for k, v in intel["schema_gravity_stats"].items():
            md += f"- {k}: {v}\n"
        md += "\n"

    return md


def _format_as_text(payload: Dict[str, Any]) -> str:
    ctx = payload["context"]
    intel = payload["intelligence_status"]

    lines = [
        "Analytics Context Summary",
        "=" * 40,
        f"Last Updated: {ctx.get('last_updated', 'N/A')}",
        "",
        "Overview:",
        f"  Total Datasets: {ctx.get('metadata', {}).get('total_datasets', 0)}",
        f"  Total Rows: {ctx.get('metadata', {}).get('total_rows', 0):,}",
        f"  Cached Queries: {ctx.get('cached_queries', 0)}",
        "",
        "Intelligence Layer:",
        f"  Analysis Memory: {'ENABLED' if intel['analysis_memory_enabled'] else 'DISABLED'}",
        f"  Schema Gravity: {'ENABLED' if intel['schema_gravity_enabled'] else 'DISABLED'}",
    ]

    return "\n".join(lines)
