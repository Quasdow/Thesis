"""
Holographic Memory Module for MCP Analytics Server
===================================================

Provides semantic memory capabilities for data analytics:
- Analysis recall using semantic similarity
- Schema drift detection using gravity-based approach
- Query parsing for analytics intent extraction

Inspired by: https://github.com/loveless2001/hologram
Adapted for: MCP Analytics workflow automation

Usage:
    from mcp_server.holographic import AnalysisMemory, SchemaGravity, QueryParser
    
    # Recall similar analyses
    memory = AnalysisMemory()
    similar = memory.recall("revenue by category")
    
    # Detect schema drift
    gravity = SchemaGravity()
    drift = gravity.check_drift(new_schema, "olist_orders")
    
    # Parse query intent
    parser = QueryParser()
    parsed = parser.parse("Show monthly revenue by category")
"""

from .analysis_memory import AnalysisMemory, AnalysisRecord
from .schema_gravity import SchemaGravity, DriftEvent, DriftReport
from .query_parser import QueryParser, ParsedQuery
from .embeddings import create_encoder, HashEncoder
from .config import HolographicConfig

__version__ = "1.0.0"
__all__ = [
    # Core classes
    "AnalysisMemory",
    "AnalysisRecord",
    "SchemaGravity", 
    "DriftEvent",
    "DriftReport",
    "QueryParser",
    "ParsedQuery",
    # Utilities
    "create_encoder",
    "HashEncoder",
    "HolographicConfig",
]

# Quick access function
def init(storage_path: str = None, encoder_mode: str = "auto"):
    """
    Initialize all holographic components.
    
    Args:
        storage_path: Path for persistent storage
        encoder_mode: "auto", "semantic", or "hash"
    
    Returns:
        Tuple of (AnalysisMemory, SchemaGravity, QueryParser)
    """
    from .config import HolographicConfig
    
    config = HolographicConfig(
        storage_path=storage_path or "./holographic_store",
        encoder_mode=encoder_mode
    )
    
    encoder = create_encoder(encoder_mode)
    
    memory = AnalysisMemory(encoder=encoder, storage_path=config.storage_path)
    gravity = SchemaGravity(encoder=encoder)
    parser = QueryParser()
    
    return memory, gravity, parser