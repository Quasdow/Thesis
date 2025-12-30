"""
Tool: recall_similar_analysis - IMMUTABLE SCORES (FIXED v2)

CRITICAL FIX FOR: name 'recall_similar_analysis_impl' is not defined

The issue is that recall_similar_analysis_impl function must be DEFINED
and EXPORTED at module level so that server.py can import it.

This version provides BOTH:
1. handle_recall_similar_analysis() - main logic
2. recall_similar_analysis_impl() - MCP adapter (THIS WAS MISSING!)
"""

from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger("mcp_analytics")


async def handle_recall_similar_analysis(
    awam_engine,
    query: str,
    top_k: int = 5,
    source_filter: Optional[List[str]] = None,
    type_filter: Optional[str] = None,
    min_similarity: Optional[float] = None,
    use_activation: bool = True,
) -> Dict[str, Any]:
    """
    Recall similar analyses using AWAM.
    
    CRITICAL: Returns stored scores from RecallResult objects.
    Does NOT recalculate activation or final_score.
    """
    
    if awam_engine is None:
        logger.warning("[Recall] AWAM engine not initialized")
        return {
            "success": False,
            "error": "AWAM engine not available",
            "results": []
        }
    
    if not query or not query.strip():
        return {
            "success": False,
            "error": "Query required",
            "results": []
        }
    
    try:
        # Call recall - get RecallResult objects with scores
        recalls = awam_engine.recall(
            query=query,
            top_k=top_k,
            min_similarity=min_similarity if min_similarity is not None else 0.3,
            source_filter=source_filter,
            type_filter=type_filter,
            use_activation=use_activation
        )
        
        # ========================================================
        # CRITICAL: Extract stored scores from RecallResult
        # DO NOT recalculate
        # ========================================================
        results: List[Dict[str, Any]] = []
        for recall_result in recalls:
            record = recall_result.record
            
            # Use STORED scores directly (immutable)
            result_entry = {
                "query": record.query,
                "analysis_type": record.analysis_type,
                "sources": record.sources,
                
                # ✅ These are the STORED scores from RecallResult
                # NOT recalculated
                "similarity": round(recall_result.similarity, 4),
                "activation_score": round(recall_result.activation_score, 4),
                "final_score": round(recall_result.final_score, 4),
                
                # Metadata
                "created_at": record.created_at,
                "last_accessed": record.last_accessed,
                "access_count": record.access_count,
                "success": record.success,
            }
            
            results.append(result_entry)
        
        # Return with ranking mode info
        ranking_mode = "activation_weighted" if use_activation else "semantic_only"
        
        return {
            "success": True,
            "query": query,
            "found": len(results),
            "results": results,
            "search_mode": "semantic_awam",
            "ranking": ranking_mode,
            "use_activation": use_activation,
            "note": (
                "Results ranked by activation-weighted score "
                "(similarity × (0.4 + 0.6·activation))"
                if use_activation
                else "Results ranked by semantic similarity only"
            )
        }
    
    except Exception as e:
        logger.error("[Recall] Failed", exc_info=True)
        return {
            "success": False,
            "error": str(e),
            "results": []
        }


# ============================================================================
# ✅ THIS WAS MISSING! - MCP Adapter function
# ============================================================================

async def recall_similar_analysis_impl(
    arguments: Dict[str, Any],
    awam_engine
) -> Dict[str, Any]:
    """
    ✅ CRITICAL: This function MUST be defined and exported.
    
    MCP adapter that wraps handle_recall_similar_analysis.
    This is what server.py imports and calls.
    
    Arguments from MCP client are passed directly.
    """
    
    # Extract arguments
    query = arguments.get("query", "")
    top_k = arguments.get("top_k", 5)
    source_filter = arguments.get("source_filter")
    type_filter = arguments.get("type_filter")
    min_similarity = arguments.get("min_similarity")
    use_activation = arguments.get("use_activation", True)
    
    # Call main handler
    return await handle_recall_similar_analysis(
        awam_engine=awam_engine,
        query=query,
        top_k=top_k,
        source_filter=source_filter,
        type_filter=type_filter,
        min_similarity=min_similarity,
        use_activation=use_activation
    )


# ============================================================================
# Export for server
# ============================================================================

__all__ = [
    "handle_recall_similar_analysis",
    "recall_similar_analysis_impl",  # ✅ THIS MUST BE EXPORTED
]