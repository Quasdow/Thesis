"""
Tool: store_analysis_memory
===========================
Explicit memory store for AWAM (Activation-Weighted Analytical Memory).

PURPOSE:
  Store analysis records into AWAM memory after a successful analysis.
  This tool creates an explicit audit trail of stored analyses.

INTEGRATION POINT:
  Called EXPLICITLY by Claude after using tools like:
  - query_multi_source
  - generate_analysis_code
  - generate_chart_code
  
  This is part of the Intelligence Layer's learning mechanism.

PARAMETERS:
  - query (str, required): Natural language description of analysis
  - analysis_type (str): Type of analysis (revenue_by_category, time_series, etc.)
  - sources (list[str], required): Data sources used
  - code (str, required): Generated or used code
  - timestamp (float, optional): Unix timestamp (auto-generated if missing)
  - metadata (dict, optional): Additional context (success, user_id, etc.)
"""

import json
import logging
import time
import hashlib
from typing import Dict, List, Optional, Any
from datetime import datetime

logger = logging.getLogger("mcp_analytics")


def validate_store_parameters(args: Dict[str, Any]) -> tuple:
    """
    Validate store_analysis_memory parameters.
    
    Returns:
        (is_valid: bool, error_message: Optional[str])
    """
    required_fields = ["query", "analysis_type", "sources", "code"]
    
    # Check required fields
    for field in required_fields:
        if field not in args:
            return False, f"Missing required parameter: '{field}'"
    
    # Validate types
    if not isinstance(args["query"], str) or not args["query"].strip():
        return False, "'query' must be non-empty string"
    
    if not isinstance(args["analysis_type"], str):
        return False, "'analysis_type' must be string"
    
    if not isinstance(args["sources"], list):
        return False, "'sources' must be list of strings"
    
    if not all(isinstance(s, str) for s in args["sources"]):
        return False, "All items in 'sources' must be strings"
    
    if not isinstance(args["code"], str) or not args["code"].strip():
        return False, "'code' must be non-empty string"
    
    # Optional: timestamp
    if "timestamp" in args:
        if not isinstance(args["timestamp"], (int, float)):
            return False, "'timestamp' must be number (unix timestamp)"
    
    # Optional: metadata
    if "metadata" in args:
        if not isinstance(args["metadata"], dict):
            return False, "'metadata' must be dictionary"
    
    return True, None


def format_store_result(
    analysis_id: str,
    query: str,
    analysis_type: str,
    sources: List[str],
    memory_size: int,
    success: bool = True,
    error: Optional[str] = None
) -> Dict[str, Any]:
    """
    Format the result of a store_analysis_memory operation.
    
    Returns:
        Dictionary with storage status and metadata
    """
    result = {
        "success": success,
        "status": "stored" if success else "failed",
        "analysis_id": analysis_id,
        "query": query,
        "analysis_type": analysis_type,
        "sources": sources,
        "memory_size": memory_size,
        "timestamp": datetime.now().isoformat(),
    }
    
    if error:
        result["error"] = error
    
    return result


# ======================================================================
# TOOL IMPLEMENTATION
# ======================================================================

async def handle_store_analysis_memory(
    args: Dict[str, Any],
    awam_engine
) -> Dict[str, Any]:
    """
    Explicitly store an analysis into AWAM.
    AWAM engine MUST be injected by server.
    """

    if awam_engine is None:
        return format_store_result(
            analysis_id="",
            query=args.get("query", ""),
            analysis_type=args.get("analysis_type", "unknown"),
            sources=args.get("sources", []),
            memory_size=0,
            success=False,
            error="AWAM engine not injected"
        )

    # ---- Extract parameters (STRICT) ----
    query = args["query"].strip()
    analysis_type = args.get("analysis_type", "general").strip()
    sources = args.get("sources", [])
    code = args["code"].strip()
    timestamp = args.get("timestamp", time.time())

    try:
        logger.info(
            f"[AWAM] Explicit store | "
            f"type={analysis_type} | "
            f"sources={sources}"
        )

        # === CORE AWAM CALL (MATCHES REAL API) ===
        awam_engine.add(
            query=query,
            code=code,
            sources=sources,
            analysis_type=analysis_type,
            success=True
        )

        # Best-effort memory size
        memory_size = (
            len(awam_engine.memory)
            if hasattr(awam_engine, "memory")
            else 0
        )

        analysis_id = hashlib.md5(
            f"{query}{analysis_type}{timestamp}".encode()
        ).hexdigest()[:12]

        return format_store_result(
            analysis_id=analysis_id,
            query=query,
            analysis_type=analysis_type,
            sources=sources,
            memory_size=memory_size,
            success=True
        )

    except Exception as e:
        logger.error(
            f"[AWAM] Store failed: {e}",
            exc_info=True
        )

        return format_store_result(
            analysis_id="",
            query=query,
            analysis_type=analysis_type,
            sources=sources,
            memory_size=0,
            success=False,
            error=str(e)
        )
