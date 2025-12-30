"""
Tool: query_multi_source (v2 - Conservative)
============================================

Purpose:
- Execute analytical queries across multiple data sources
- Preserve original behavior
- Emit structured metadata for intelligence layer (post-processing only)

Design principles:
- No learning logic here
- No schema mutation
- No control flow decisions
"""

from typing import Dict, List, Tuple, Any
import json
import logging

logger = logging.getLogger(__name__)


def validate_query_parameters(
    query: str,
    sources: List[str],
    output_format: str = "json"
) -> Tuple[bool, str]:
    """
    Validate multi-source query parameters.
    """

    if not query or not query.strip():
        return False, "Query is required"

    if not sources or not isinstance(sources, list):
        return False, "At least one source is required"

    valid_formats = {"json", "text", "markdown"}
    if output_format not in valid_formats:
        return False, f"Invalid output format: {output_format}"

    return True, ""


async def query_multi_source_impl(
    sources: List[str],
    query: str,
    output_format: str = "json",
    **kwargs
) -> Dict[str, Any]:
    """
    Execute query across multiple sources.

    Args:
        sources: List of source identifiers
        query: Analytical query description
        output_format: json | text | markdown

    Returns:
        dict: Query results + metadata
    """

    is_valid, error = validate_query_parameters(query, sources, output_format)
    if not is_valid:
        return {
            "success": False,
            "error": error
        }

    try:
        # Import coordinator lazily (already initialized in server.py)
        from mcp_server.server import multi_source

        if multi_source is None:
            return {
                "success": False,
                "error": "MultiSourceCoordinator not initialized"
            }

        # Execute query
        raw_result = await multi_source.query(
            sources=sources,
            query=query
        )

        # Standardized metadata for intelligence layer
        metadata = {
            "sources": sources,
            "query": query,
            "tool": "query_multi_source",
            "row_counts": {
                src: len(raw_result.get(src, []))
                for src in sources
                if isinstance(raw_result.get(src), list)
            }
        }

        result = {
            "success": True,
            "data": raw_result,
            "metadata": metadata
        }

        if output_format == "json":
            return result

        if output_format == "text":
            return {
                "success": True,
                "text": _format_as_text(raw_result),
                "metadata": metadata
            }

        # markdown
        return {
            "success": True,
            "markdown": _format_as_markdown(raw_result),
            "metadata": metadata
        }

    except Exception as e:
        logger.error(f"query_multi_source failed: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e)
        }


# ---------------------------------------------------------------------------
# Formatting helpers (unchanged logic, simplified)
# ---------------------------------------------------------------------------

def _format_as_markdown(result: Dict[str, Any]) -> str:
    """Minimal markdown formatter."""
    output = "# Multi-Source Query Results\n\n"

    for source, rows in result.items():
        output += f"## Source: {source}\n\n"

        if isinstance(rows, dict) and "error" in rows:
            output += f"⚠️ Error: {rows['error']}\n\n"
            continue

        if not rows:
            output += "_No results_\n\n"
            continue

        headers = rows[0].keys()
        output += "| " + " | ".join(headers) + " |\n"
        output += "| " + " | ".join(["---"] * len(headers)) + " |\n"

        for row in rows:
            output += "| " + " | ".join(str(row[h]) for h in headers) + " |\n"

        output += "\n"

    return output


def _format_as_text(result: Dict[str, Any]) -> str:
    """Plain text formatter."""
    lines = ["Multi-Source Query Results", "=" * 40]

    for source, rows in result.items():
        lines.append(f"\nSource: {source}")
        lines.append("-" * 30)

        if isinstance(rows, dict) and "error" in rows:
            lines.append(f"Error: {rows['error']}")
            continue

        for row in rows:
            lines.append(", ".join(f"{k}={v}" for k, v in row.items()))

    return "\n".join(lines)
