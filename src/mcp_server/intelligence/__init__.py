"""
Intelligence Layer for MCP Analytics Server
==========================================

Provides adaptive intelligence for analytics workflows:
- Activation-Weighted Analytical Memory (AWAM)
- Schema-aware drift detection with impact weighting
- Lightweight query intent parsing

Designed for:
- Local-only execution
- Interpretability-first analytics
- MCP-based tool orchestration
"""

from .analysis_memory import AnalysisMemory, AnalysisRecord
from .schema_gravity import SchemaGravity, DriftEvent, DriftReport
from .query_parser import QueryParser, ParsedQuery
from .embeddings import create_encoder, HashEncoder
from .config import IntelligenceConfig   # đổi tên

__all__ = [
    "AnalysisMemory",
    "AnalysisRecord",
    "SchemaGravity",
    "DriftEvent",
    "DriftReport",
    "QueryParser",
    "ParsedQuery",
    "create_encoder",
    "HashEncoder",
    "IntelligenceConfig",
]
