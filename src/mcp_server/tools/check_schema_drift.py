"""
Tool 3: check_schema_drift
==========================

Purpose: Solve Limitation #3 - Schema Evolution Detection

Provides:
1. Checksum-based drift detection (original)
2. Gravity-based semantic drift detection (NEW - holographic)

The gravity-based approach can detect:
- Semantic drift (column meaning changed)
- Similar columns across sources
- Suggested join conditions
"""

from typing import Dict, List, Tuple, Optional, Any
import json
import logging

logger = logging.getLogger(__name__)

# Try to import holographic gravity
try:
    from ..holographic import SchemaGravity, DriftReport, DriftEvent
    GRAVITY_AVAILABLE = True
except ImportError:
    GRAVITY_AVAILABLE = False
    SchemaGravity = None
    logger.info("Holographic gravity not available, using checksum-only mode")


# Singleton gravity instance
_gravity_instance: Optional[Any] = None


def get_gravity_instance(storage_path: str = None) -> Optional[Any]:
    """Get or create gravity instance."""
    global _gravity_instance
    
    if not GRAVITY_AVAILABLE:
        return None
    
    if _gravity_instance is None:
        try:
            import os
            path = storage_path or os.environ.get(
                "MCP_SCHEMA_GRAVITY_PATH",
                "./data/schema_gravity"
            )
            _gravity_instance = SchemaGravity(storage_path=path)
            logger.info(f"Initialized schema gravity at {path}")
        except Exception as e:
            logger.error(f"Failed to initialize gravity: {e}")
    
    return _gravity_instance


def validate_drift_check_parameters(
    sources: List[str],
    auto_update: bool
) -> Tuple[bool, str]:
    """
    Validate drift check parameters.
    
    Args:
        sources: List of sources to check
        auto_update: Auto-update flag
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    valid_sources = ['olist', 'retail']
    
    if not sources:
        return False, "At least one source is required"
    
    for source in sources:
        if source not in valid_sources:
            return False, f"Invalid source: {source}. Valid sources: {valid_sources}"
    
    if not isinstance(auto_update, bool):
        return False, "auto_update must be a boolean"
    
    return True, ""


def format_drift_report(report: Dict, format_type: str = "markdown") -> str:
    """
    Format schema drift report.
    
    Args:
        report: Drift detection report
        format_type: Output format ('markdown', 'json', 'text')
    
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(report, indent=2, ensure_ascii=False)
    
    if format_type == "text":
        return _format_as_text(report)
    
    # Default: markdown
    return _format_as_markdown(report)


def _format_as_markdown(report: Dict) -> str:
    """Format as markdown."""
    output = "# Schema Drift Detection Report\n\n"
    
    # Status
    if report.get('drift_detected'):
        output += "## ⚠️ Status: DRIFT DETECTED\n\n"
    else:
        output += "## ✅ Status: NO DRIFT\n\n"
    
    output += f"**Check Timestamp:** {report.get('check_timestamp', 'N/A')}\n"
    output += f"**Sources Checked:** {', '.join(report.get('sources_checked', []))}\n"
    output += f"**Auto-Updated:** {'Yes' if report.get('auto_updated') else 'No'}\n"
    
    # Detection method indicator (NEW)
    if report.get('gravity_enabled'):
        output += f"**Detection Mode:** 🔮 Holographic (Checksum + Gravity)\n"
    else:
        output += f"**Detection Mode:** 📋 Checksum Only\n"
    
    output += "\n"
    
    # Changes
    if report.get('changes'):
        output += "## Changes Detected\n\n"
        
        for i, change in enumerate(report['changes'], 1):
            output += f"### Change {i}: {change.get('source', 'unknown')}.{change.get('dataset', 'unknown')}\n\n"
            output += f"- **Type:** {change.get('type', 'unknown')}\n"
            output += f"- **Impact:** {change.get('impact', 'UNKNOWN')}\n"
            
            # Checksum info
            if change.get('checksum_before'):
                output += f"- **Checksum Before:** `{change.get('checksum_before', 'N/A')}`\n"
                output += f"- **Checksum After:** `{change.get('checksum_after', 'N/A')}`\n"
            
            # Gravity info (NEW)
            if change.get('drift_distance'):
                output += f"- **Semantic Distance:** {change['drift_distance']:.2f}\n"
            
            if change.get('severity'):
                severity_icons = {
                    'info': 'ℹ️',
                    'warning': '⚠️',
                    'critical': '🚨'
                }
                icon = severity_icons.get(change['severity'], '')
                output += f"- **Severity:** {icon} {change['severity'].upper()}\n"
            
            # Details
            details = change.get('details', {})
            if details:
                output += f"- **Details:**\n"
                if 'row_count' in details:
                    output += f"  - Row count: {details['row_count']:,}\n"
                if 'column_count' in details:
                    output += f"  - Column count: {details['column_count']}\n"
                if 'columns_added' in details and details['columns_added']:
                    output += f"  - Columns added: `{', '.join(details['columns_added'])}`\n"
                if 'columns_removed' in details and details['columns_removed']:
                    output += f"  - Columns removed: `{', '.join(details['columns_removed'])}`\n"
            
            output += "\n"
    else:
        output += "## No Changes Detected\n\n"
        output += "All schemas match stored checksums.\n\n"
    
    # Gravity-specific section (NEW)
    if report.get('gravity_events'):
        output += "## 🔮 Semantic Analysis (Gravity-Based)\n\n"
        
        for event in report['gravity_events']:
            drift_type = event.get('drift_type', 'unknown')
            type_icons = {
                'added': '➕',
                'removed': '➖',
                'type_change': '🔄',
                'semantic': '🔀'
            }
            icon = type_icons.get(drift_type, '•')
            
            output += f"- {icon} **{event.get('column', 'unknown')}**: {drift_type}"
            if event.get('drift_distance'):
                output += f" (distance: {event['drift_distance']:.2f})"
            if event.get('message'):
                output += f" - {event['message']}"
            output += "\n"
        
        output += "\n"
    
    # Recommendations
    if report.get('recommendations'):
        output += "## Recommendations\n\n"
        for rec in report['recommendations']:
            output += f"- {rec}\n"
        output += "\n"
    
    return output


def _format_as_text(report: Dict) -> str:
    """Format as plain text."""
    lines = [
        "Schema Drift Detection Report",
        "=" * 40,
        f"Status: {'DRIFT DETECTED' if report.get('drift_detected') else 'NO DRIFT'}",
        f"Timestamp: {report.get('check_timestamp', 'N/A')}",
        f"Sources: {', '.join(report.get('sources_checked', []))}",
        f"Auto-updated: {report.get('auto_updated', False)}",
        f"Gravity enabled: {report.get('gravity_enabled', False)}",
    ]
    
    if report.get('changes'):
        lines.append("\nChanges:")
        lines.append("-" * 20)
        for change in report['changes']:
            lines.append(
                f"  {change.get('source', '?')}.{change.get('dataset', '?')}: "
                f"{change.get('type', '?')} ({change.get('impact', 'UNKNOWN')})"
            )
    
    if report.get('gravity_events'):
        lines.append("\nSemantic Events:")
        lines.append("-" * 20)
        for event in report['gravity_events']:
            lines.append(f"  {event.get('column', '?')}: {event.get('drift_type', '?')}")
    
    if report.get('recommendations'):
        lines.append("\nRecommendations:")
        lines.append("-" * 20)
        for rec in report['recommendations']:
            lines.append(f"  - {rec}")
    
    return "\n".join(lines)


# ============================================================================
# NEW: Gravity-based functions
# ============================================================================

def register_schema_with_gravity(
    schema: Dict[str, Any],
    source: str,
    storage_path: str = None
) -> Dict[str, Any]:
    """
    Register a schema with gravity field for semantic tracking.
    
    Args:
        schema: Schema dictionary with 'columns' list
        source: Source identifier (e.g., 'olist_orders')
        storage_path: Path for gravity storage
    
    Returns:
        Registration result
    """
    gravity = get_gravity_instance(storage_path)
    
    if gravity is None:
        return {
            "success": False,
            "error": "Gravity not available",
            "gravity_enabled": False
        }
    
    try:
        report = gravity.register_schema(schema, source)
        return {
            "success": True,
            "source": source,
            "columns_registered": len(schema.get("columns", [])),
            "events": [e.to_dict() for e in report.events] if report.events else [],
            "gravity_enabled": True
        }
    except Exception as e:
        logger.error(f"Gravity registration failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "gravity_enabled": False
        }


def check_semantic_drift(
    schema: Dict[str, Any],
    source: str
) -> Dict[str, Any]:
    """
    Check for semantic drift using gravity field.
    
    Args:
        schema: Current schema
        source: Source identifier
    
    Returns:
        Drift check result
    """
    gravity = get_gravity_instance()
    
    if gravity is None:
        return {
            "has_drift": False,
            "gravity_enabled": False,
            "events": []
        }
    
    try:
        report = gravity.check_drift(schema, source)
        return {
            "has_drift": report.has_drift,
            "severity": report.severity,
            "events": [e.to_dict() for e in report.events],
            "gravity_enabled": True
        }
    except Exception as e:
        logger.error(f"Gravity drift check failed: {e}")
        return {
            "has_drift": False,
            "gravity_enabled": False,
            "error": str(e),
            "events": []
        }


def find_similar_columns(
    query: str,
    top_k: int = 5,
    source_filter: str = None
) -> Dict[str, Any]:
    """
    Find columns similar to a description using gravity.
    
    Args:
        query: Description to search (e.g., "customer identifier")
        top_k: Number of results
        source_filter: Limit to specific source
    
    Returns:
        Search result with matches
    """
    gravity = get_gravity_instance()
    
    if gravity is None:
        return {
            "success": False,
            "error": "Gravity not available",
            "matches": []
        }
    
    try:
        matches = gravity.find_similar_columns(
            query=query,
            top_k=top_k,
            source_filter=source_filter
        )
        
        return {
            "success": True,
            "query": query,
            "matches": [
                {"source": s, "column": c, "similarity": round(sim, 3)}
                for s, c, sim in matches
            ]
        }
    except Exception as e:
        logger.error(f"Column search failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "matches": []
        }


def match_columns_across_sources(
    source_a: str,
    source_b: str,
    min_similarity: float = 0.7
) -> Dict[str, Any]:
    """
    Find matching columns between two sources.
    
    Useful for:
    - Suggesting join conditions
    - Data integration planning
    
    Args:
        source_a: First source
        source_b: Second source
        min_similarity: Minimum similarity threshold
    
    Returns:
        Matching columns
    """
    gravity = get_gravity_instance()
    
    if gravity is None:
        return {
            "success": False,
            "error": "Gravity not available",
            "matches": []
        }
    
    try:
        matches = gravity.match_columns_across_sources(
            source_a=source_a,
            source_b=source_b,
            min_similarity=min_similarity
        )
        
        return {
            "success": True,
            "source_a": source_a,
            "source_b": source_b,
            "matches": matches,
            "total_matches": len(matches)
        }
    except Exception as e:
        logger.error(f"Column matching failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "matches": []
        }


def get_gravity_statistics() -> Dict[str, Any]:
    """Get gravity field statistics."""
    gravity = get_gravity_instance()
    
    if gravity is None:
        return {
            "gravity_available": False,
            "total_sources": 0,
            "total_columns": 0
        }
    
    try:
        stats = gravity.get_statistics()
        return {
            "gravity_available": True,
            **stats
        }
    except Exception as e:
        return {
            "gravity_available": False,
            "error": str(e)
        }