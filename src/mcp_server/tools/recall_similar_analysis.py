"""
Tool 7: recall_similar_analysis
===============================

Purpose: Memory-based Similar Analysis Recall (Limitation #6)

Provides two search modes:
1. Keyword-based (original SQLite) - Fast, simple
2. Semantic-based (holographic) - Understands meaning

The holographic mode can:
- Find similar analyses even with different wording
- Rank by semantic similarity
- Learn from usage patterns
"""

from typing import Dict, List, Tuple, Optional, Any
import json
import logging

logger = logging.getLogger(__name__)

# Try to import holographic memory
try:
    from ..holographic import AnalysisMemory as HolographicMemory
    from ..holographic import QueryParser
    HOLOGRAPHIC_AVAILABLE = True
except ImportError:
    HOLOGRAPHIC_AVAILABLE = False
    HolographicMemory = None
    QueryParser = None
    logger.info("Holographic memory not available, using keyword-only mode")


# Singleton holographic instance
_holographic_instance: Optional[Any] = None
_parser_instance: Optional[Any] = None


def get_holographic_instance(storage_path: str = None) -> Optional[Any]:
    """Get or create holographic memory instance."""
    global _holographic_instance
    
    if not HOLOGRAPHIC_AVAILABLE:
        return None
    
    if _holographic_instance is None:
        try:
            import os
            path = storage_path or os.environ.get(
                "MCP_HOLOGRAPHIC_MEMORY_PATH",
                "./data/holographic_memory"
            )
            _holographic_instance = HolographicMemory(storage_path=path)
            logger.info(f"Initialized holographic memory at {path}")
        except Exception as e:
            logger.error(f"Failed to initialize holographic memory: {e}")
    
    return _holographic_instance


def get_parser_instance() -> Optional[Any]:
    """Get or create query parser instance."""
    global _parser_instance
    
    if not HOLOGRAPHIC_AVAILABLE:
        return None
    
    if _parser_instance is None:
        try:
            _parser_instance = QueryParser()
            logger.info("Initialized query parser")
        except Exception as e:
            logger.error(f"Failed to initialize parser: {e}")
    
    return _parser_instance


def validate_recall_parameters(
    query: str,
    limit: int,
    min_similarity: float
) -> Tuple[bool, str]:
    """
    Validate recall_similar_analysis parameters.
    
    Args:
        query: Analysis query to search for
        limit: Maximum number of matches
        min_similarity: Minimum similarity score
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not query or not query.strip():
        return False, "query is required"
    
    if len(query.strip()) < 3:
        return False, "query is too short"
    
    if limit < 1 or limit > 20:
        return False, "limit must be between 1 and 20"
    
    if min_similarity < 0 or min_similarity > 1:
        return False, "min_similarity must be between 0 and 1"
    
    return True, ""


def format_recall_result(result: Dict, format_type: str = "markdown") -> str:
    """
    Format recall result for output.
    
    Args:
        result: Recall result dictionary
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
    output = "# 🔍 Similar Analysis Search Results\n\n"
    
    # Search mode indicator (NEW)
    if result.get('search_mode') == 'holographic':
        output += "**Search Mode:** 🔮 Holographic (Semantic)\n"
    else:
        output += "**Search Mode:** 📋 Keyword-based\n"
    
    # Summary
    matches = result.get('matches', [])
    output += f"**Matches Found:** {len(matches)}\n"
    output += f"**Best Match Score:** {result.get('best_match_score', 0):.1%}\n"
    output += f"**Exact Match Found:** {'✅ Yes' if result.get('exact_match_found') else '❌ No'}\n"
    output += f"**Total in Memory:** {result.get('total_in_memory', 0)} analyses\n\n"
    
    # Query understanding (NEW - if holographic)
    if result.get('parsed_query'):
        parsed = result['parsed_query']
        output += "## 🧠 Query Understanding\n\n"
        output += f"- **Action:** {parsed.get('action', 'unknown')}\n"
        if parsed.get('metrics'):
            output += f"- **Metrics:** {', '.join(m.get('text', '') for m in parsed['metrics'])}\n"
        if parsed.get('dimensions'):
            output += f"- **Dimensions:** {', '.join(d.get('text', '') for d in parsed['dimensions'])}\n"
        if parsed.get('suggested_chart'):
            output += f"- **Suggested Chart:** {parsed['suggested_chart']}\n"
        output += "\n"
    
    # Recommendation
    if result.get('recommendation'):
        output += "## 💡 Recommendation\n\n"
        output += f"> {result['recommendation']}\n\n"
    
    # Matches table
    if matches:
        output += "## Matches\n\n"
        output += "| Rank | Similarity | Type | Original Query | Analysis Type |\n"
        output += "|------|------------|------|----------------|---------------|\n"
        
        for i, match in enumerate(matches, 1):
            score = match.get('similarity_score', 0)
            match_type = match.get('match_type', 'unknown')
            orig_query = match.get('original_query', '')[:40]
            if len(match.get('original_query', '')) > 40:
                orig_query += "..."
            analysis_type = match.get('analysis_type', 'unknown')
            
            # Score color indicator
            if score >= 0.8:
                score_indicator = "🟢"
            elif score >= 0.5:
                score_indicator = "🟡"
            else:
                score_indicator = "🔵"
            
            output += f"| {i} | {score_indicator} {score:.1%} | {match_type} | {orig_query} | {analysis_type} |\n"
        
        output += "\n"
        
        # Best match details
        if matches:
            best = matches[0]
            output += "### Best Match Details\n\n"
            output += f"**Record ID:** `{best.get('record_id', 'N/A')}`\n"
            output += f"**Original Query:** {best.get('original_query', 'N/A')}\n"
            output += f"**Analysis Type:** {best.get('analysis_type', 'N/A')}\n"
            output += f"**Execution Time:** {best.get('execution_time', 0):.3f}s\n"
            output += f"**Created At:** {best.get('created_at', 'N/A')}\n"
            
            # Reuse stats (NEW)
            if best.get('reused_count', 0) > 0:
                output += f"**Times Reused:** {best.get('reused_count', 0)} ⭐\n"
            
            output += "\n"
            
            # Code preview
            if best.get('code_preview'):
                output += "**Code Preview:**\n"
                output += "```python\n"
                output += best['code_preview']
                output += "\n```\n\n"
    else:
        output += "## No Matches Found\n\n"
        output += "No similar analyses found in memory. Generate new code recommended.\n\n"
    
    # Usage hint
    output += "## How to Use\n\n"
    if result.get('exact_match_found'):
        output += "An exact match was found. You can reuse the cached code directly.\n"
    elif result.get('best_match_score', 0) >= 0.7:
        output += "A high-similarity match was found. Consider adapting the existing code.\n"
    else:
        output += "No highly similar matches found. Generate new code with `generate_analysis_code`.\n"
    
    return output


def _format_as_text(result: Dict) -> str:
    """Format as plain text."""
    lines = [
        "Similar Analysis Search Results",
        "=" * 40,
        f"Search Mode: {result.get('search_mode', 'keyword')}",
        f"Matches: {len(result.get('matches', []))}",
        f"Best Score: {result.get('best_match_score', 0):.1%}",
        f"Exact Match: {result.get('exact_match_found', False)}",
        f"Total in Memory: {result.get('total_in_memory', 0)}",
    ]
    
    if result.get('recommendation'):
        lines.append(f"\nRecommendation: {result['recommendation']}")
    
    matches = result.get('matches', [])
    if matches:
        lines.append("\nMatches:")
        lines.append("-" * 20)
        for i, match in enumerate(matches, 1):
            lines.append(
                f"  {i}. {match.get('similarity_score', 0):.1%} - "
                f"{match.get('original_query', '')[:50]}"
            )
    
    return "\n".join(lines)


# ============================================================================
# NEW: Holographic search functions
# ============================================================================

def search_holographic(
    query: str,
    limit: int = 5,
    min_similarity: float = 0.3,
    source_filter: List[str] = None,
    type_filter: str = None
) -> Dict[str, Any]:
    """
    Search using holographic memory (semantic search).
    
    Args:
        query: Search query
        limit: Max results
        min_similarity: Minimum similarity threshold
        source_filter: Filter by data sources
        type_filter: Filter by analysis type
    
    Returns:
        Search result with matches
    """
    holographic = get_holographic_instance()
    parser = get_parser_instance()
    
    if holographic is None:
        return {
            "success": False,
            "error": "Holographic memory not available",
            "search_mode": "keyword",
            "matches": []
        }
    
    try:
        # Parse query for understanding (NEW)
        parsed_query = None
        if parser:
            try:
                parsed = parser.parse(query)
                parsed_query = parsed.to_dict()
            except Exception as e:
                logger.warning(f"Query parsing failed: {e}")
        
        # Search
        results = holographic.recall(
            query=query,
            top_k=limit,
            min_similarity=min_similarity,
            source_filter=source_filter,
            type_filter=type_filter
        )
        
        # Format matches
        matches = []
        for r in results:
            # Similarity indicator
            if r.similarity >= 0.8:
                indicator = "🟢"
                match_type = "high"
            elif r.similarity >= 0.5:
                indicator = "🟡"
                match_type = "medium"
            else:
                indicator = "🔵"
                match_type = "low"
            
            matches.append({
                "record_id": r.record.id,
                "original_query": r.record.query,
                "similarity_score": round(r.similarity, 3),
                "indicator": indicator,
                "match_type": match_type,
                "analysis_type": r.record.analysis_type,
                "code_preview": r.record.code[:200] if r.record.code else "",
                "sources": r.record.sources,
                "created_at": r.record.created_at,
                "reused_count": r.record.reused_count
            })
        
        # Stats
        stats = holographic.get_statistics()
        
        return {
            "success": True,
            "search_mode": "holographic",
            "matches": matches,
            "best_match_score": matches[0]["similarity_score"] if matches else 0,
            "exact_match_found": any(m["similarity_score"] >= 0.95 for m in matches),
            "total_in_memory": stats.get("total", 0),
            "parsed_query": parsed_query,
            "recommendation": _generate_recommendation(matches)
        }
        
    except Exception as e:
        logger.error(f"Holographic search failed: {e}")
        return {
            "success": False,
            "error": str(e),
            "search_mode": "holographic",
            "matches": []
        }


def store_analysis_holographic(
    query: str,
    code: str,
    result: Dict = None,
    sources: List[str] = None,
    tools_used: List[str] = None,
    analysis_type: str = "general",
    success: bool = True
) -> Dict[str, Any]:
    """
    Store an analysis in holographic memory.
    
    Args:
        query: Analysis query
        code: Generated/executed code
        result: Execution result
        sources: Data sources used
        tools_used: MCP tools used
        analysis_type: Type of analysis
        success: Whether analysis succeeded
    
    Returns:
        Storage result with record_id
    """
    holographic = get_holographic_instance()
    
    if holographic is None:
        return {
            "success": False,
            "error": "Holographic memory not available"
        }
    
    try:
        record_id = holographic.add(
            query=query,
            code=code,
            result=result,
            sources=sources,
            tools_used=tools_used,
            analysis_type=analysis_type,
            success=success
        )
        
        return {
            "success": True,
            "record_id": record_id,
            "message": f"Analysis stored: {record_id}"
        }
        
    except Exception as e:
        logger.error(f"Failed to store analysis: {e}")
        return {
            "success": False,
            "error": str(e)
        }


def mark_analysis_reused(record_id: str) -> Dict[str, Any]:
    """Mark an analysis as reused (increases ranking)."""
    holographic = get_holographic_instance()
    
    if holographic is None:
        return {"success": False, "error": "Holographic memory not available"}
    
    try:
        holographic.mark_reused(record_id)
        return {"success": True, "message": f"Marked {record_id} as reused"}
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_holographic_statistics() -> Dict[str, Any]:
    """Get holographic memory statistics."""
    holographic = get_holographic_instance()
    
    if holographic is None:
        return {
            "holographic_available": False,
            "total": 0
        }
    
    try:
        stats = holographic.get_statistics()
        return {
            "holographic_available": True,
            **stats
        }
    except Exception as e:
        return {
            "holographic_available": False,
            "error": str(e)
        }


def _generate_recommendation(matches: List[Dict]) -> str:
    """Generate recommendation based on matches."""
    if not matches:
        return "No similar analyses found. Use generate_analysis_code to create new code."
    
    best_score = matches[0]["similarity_score"]
    
    if best_score >= 0.9:
        return "Excellent match found! You can reuse this code directly."
    elif best_score >= 0.7:
        return "Good match found. Consider adapting the existing code with minor modifications."
    elif best_score >= 0.5:
        return "Partial match found. Review the code for relevant patterns to adapt."
    else:
        return "Only weak matches found. Consider generating new code with generate_analysis_code."