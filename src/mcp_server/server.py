"""
MCP Analytics Server v2.5
Enhanced MCP Server with Dynamic Source Registration and Visualization capabilities.

This server provides AI-assisted data analytics with persistent context,
multi-source coordination, schema drift detection, semantic memory, and
intelligent visualization suggestions.

New in v2.5:
- Visualization Tools (suggest_visualization, generate_chart_code)
- Smart chart type suggestions based on data analysis
- Code generation for Matplotlib and Plotly

Tools (14 total):
1. get_context_summary - Context persistence
2. query_multi_source - Multi-source coordination (enhanced)
3. check_schema_drift - Schema evolution detection
4. generate_analysis_code - Template-based code generation
5. plan_analysis - Complex query decomposition
6. execute_analysis_step - Step execution
7. recall_similar_analysis - Semantic memory recall
8. load_data - Multi-format data loading
9. profile_data - Data quality profiling
10. validate_data - Data validation rules
11. register_data_source - Dynamic source registration
12. list_data_sources - List registered sources
13. suggest_visualization - NEW: Smart chart suggestions
14. generate_chart_code - NEW: Generate visualization code

Author: MCP Analytics Server
Version: 2.5
"""

import os
import sys
import json
import hashlib
import asyncio
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any, Union

import pyarrow.parquet as pq
from data_loaders.sql_loader import SQLFileLoader, SQLParser
# MCP imports
from mcp.server import Server
from mcp.types import TextContent, Tool
from mcp.server.stdio import stdio_server

# === INTELLIGENCE LAYER IMPORTS ===
from intelligence.analysis_memory import AnalysisMemory
from intelligence.schema_gravity import SchemaGravity
from intelligence.embeddings import create_encoder
from intelligence.config import IntelligenceConfig

# ============================================================================
# PATH SETUP - CRITICAL FOR IMPORTS
# ============================================================================

def find_project_root() -> Path:
    """Find project root by looking for key markers"""
    current = Path(__file__).resolve().parent
    
    # Look for project markers
    markers = ['data', 'notebooks', 'pyproject.toml', '.git']
    
    # Go up from src/mcp_server/ to project root
    while current != current.parent:
        if any((current / marker).exists() for marker in markers):
            return current
        current = current.parent
    
    # Fallback: assume we're in src/mcp_server, go up 2 levels
    return Path(__file__).resolve().parent.parent.parent


PROJECT_ROOT = find_project_root()

# Add paths for imports - your structure has modules in src/ and src/mcp_server/subfolders
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "src" / "mcp_server"))

# ============================================================================
# LOGGING SETUP
# ============================================================================

LOG_DIR = PROJECT_ROOT / "data" / "artifacts" / "mcp" / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / "server.log", encoding='utf-8'),
        logging.StreamHandler(sys.stderr)
    ]
)
logger = logging.getLogger("mcp_analytics")

# ============================================================
# INTELLIGENCE LAYER - HOOKS
# ============================================================

async def intelligence_pre_process(
    tool_name: str, 
    arguments: dict,
    awam_engine
) -> dict:
    """
    Intelligence layer pre-processing (BEFORE tool execution).
    
    CRITICAL: This runs BEFORE tool, so it can't read tool's results.
    It provides advisory context only - no score recalculation.
    """
    
    context = {}
    
    # Only process recall_similar_analysis
    if tool_name != "recall_similar_analysis":
        return context
    
    query = arguments.get("query", "")
    if not query:
        return context
    
    if not awam_engine:
        logger.warning("[Intelligence] AWAM engine not available")
        return context
    
    try:
        # ========================================================
        # PRE-EXECUTION CONTEXT ONLY
        # ========================================================
        # This just tells Claude what analyses exist
        # The tool will do the actual scoring
        
        # Get memory statistics (NOT recall - no score recalculation!)
        stats = awam_engine.get_statistics()
        
        context["memory_stats"] = {
            "total_analyses": stats.get("total", 0),
            "by_type": stats.get("by_type", {}),
            "avg_access": stats.get("avg_access", 0),
        }
        
        logger.info(
            f"[Intelligence] Pre-context for recall: "
            f"{stats.get('total', 0)} analyses available"
        )
        
    except Exception as e:
        logger.warning(f"[Intelligence] Pre-process failed: {e}")
    
    return context


async def intelligence_post_process(
    tool_name: str, 
    arguments: dict, 
    result: dict
) -> None:
    """
    Intelligence layer post-processing.
    
    Pure learning. No return value.
    Does NOT modify result.
    """
    
    # --- AWAM: Store analysis ---
    if tool_name in ("query_multi_source", "query_database", "generate_analysis_code"):
        try:
            query = arguments.get("query", "")
            raw_code = result.get("code", result.get("generated_code", ""))
            sources = arguments.get("sources", [])
            # Normalize empty code
            code = raw_code.strip() if isinstance(raw_code, str) else ""
            if not code:
                code = "<template_generated_empty>"

            if query and awam_engine:
                # Infer analysis type
                analysis_type = "general"
                if query_parser:
                    try:
                        parsed = query_parser.parse(query)
                        if parsed.time_period:
                            analysis_type = "time_series"
                        elif parsed.action == "compare":
                            analysis_type = "comparison"
                        elif parsed.metrics and parsed.dimensions:
                            analysis_type = "aggregated_analysis"
                    except:
                        pass

            awam_engine.add(
                query=query,
                code=code,
                sources=sources,
                analysis_type=analysis_type,
                success=result.get("success", True)
            )

            logger.debug(f"[AWAM] Stored analysis (type={analysis_type})")
        except Exception as e:
            logger.warning(f"[AWAM] Storage failed: {e}")

"""
    # --- Schema Gravity: Record usage ---
    if schema_gravity:
        columns_used = result.get("columns_accessed", result.get("columns_used", []))
        source = arguments.get("source", "")
        
        if not source and "sources" in arguments:
            sources = arguments.get("sources", [])
            if sources:
                source = sources[0]
        
        if columns_used and source:
            try:
                schema_gravity.record_usage(
                    table=source,
                    columns=columns_used,
                    success=result.get("success", True)
                )
                logger.debug(f"[Schema Gravity] Recorded {len(columns_used)} columns in {source}")
            except Exception as e:
                logger.warning(f"[Schema Gravity] Recording failed: {e}")
"""
# ============================================================================
# MODULE IMPORTS - Adapted for your modular structure
# ============================================================================
# Import recall_similar_analysis
# ============================================================================
# FIX FOR: name 'recall_similar_analysis_impl' is not defined
# ============================================================================

# IMPORT STRATEGY:
# 1. Try direct import from tools.recall_similar_analysis
# 2. If that fails, define a fallback handler
# 3. Set flag to indicate availability

# ============================================================================
# IMMEDIATE FIX: Add this to server.py (around line 380, BEFORE other imports)
# ============================================================================

# Initialize recall_similar_analysis_impl BEFORE trying to import
recall_similar_analysis_impl = None
RECALL_ANALYSIS_AVAILABLE = False

# Now try to import
try:
    from tools.recall_similar_analysis import (
        recall_similar_analysis_impl,
        handle_recall_similar_analysis
    )
    RECALL_ANALYSIS_AVAILABLE = True
    logger.info("[✅ OK] recall_similar_analysis imported successfully")

except ImportError as e:
    logger.error(f"[❌ FAIL] Direct import failed: {e}")
    
    try:
        # Try alternative import path
        from tools import recall_similar_analysis as recall_module
        if hasattr(recall_module, 'recall_similar_analysis_impl'):
            recall_similar_analysis_impl = recall_module.recall_similar_analysis_impl
            RECALL_ANALYSIS_AVAILABLE = True
            logger.info("[✅ OK] recall_similar_analysis imported (alternative path)")
        else:
            logger.warning("[⚠️  WARN] Module found but function not exported")
    
    except ImportError as e2:
        logger.error(f"[❌ FAIL] Alternative import failed: {e2}")

except SyntaxError as e:
    logger.error(f"[❌ FAIL] Syntax error in recall_similar_analysis.py: {e}")
    RECALL_ANALYSIS_AVAILABLE = False

except Exception as e:
    logger.error(f"[❌ FAIL] Unexpected error: {e}", exc_info=True)
    RECALL_ANALYSIS_AVAILABLE = False

# ============================================================================
# FALLBACK: If import failed, define inline version
# ============================================================================

if not RECALL_ANALYSIS_AVAILABLE or recall_similar_analysis_impl is None:
    logger.warning("[⚠️  FALLBACK] Using inline recall_similar_analysis_impl")
    
    async def recall_similar_analysis_impl(arguments: dict, awam_engine):
        """
        Fallback implementation of recall_similar_analysis
        Used if import from tools module failed
        """
        if awam_engine is None:
            logger.warning("[Recall-Fallback] AWAM engine not initialized")
            return {
                "success": False,
                "error": "AWAM engine not available",
                "results": []
            }
        
        query = arguments.get("query", "")
        if not query or not query.strip():
            return {
                "success": False,
                "error": "Query required",
                "results": []
            }
        
        try:
            top_k = arguments.get("top_k", 5)
            source_filter = arguments.get("source_filter")
            type_filter = arguments.get("type_filter")
            min_similarity = arguments.get("min_similarity")
            use_activation = arguments.get("use_activation", True)
            
            # Call AWAM recall
            recalls = awam_engine.recall(
                query=query,
                top_k=top_k,
                min_similarity=min_similarity if min_similarity is not None else 0.3,
                source_filter=source_filter,
                type_filter=type_filter,
                use_activation=use_activation
            )
            
            # Build results from RecallResult objects
            results = []
            for recall_result in recalls:
                record = recall_result.record
                result_entry = {
                    "query": record.query,
                    "analysis_type": record.analysis_type,
                    "sources": record.sources,
                    "similarity": round(recall_result.similarity, 4),
                    "activation_score": round(recall_result.activation_score, 4),
                    "final_score": round(recall_result.final_score, 4),
                    "created_at": record.created_at,
                    "last_accessed": record.last_accessed,
                    "access_count": record.access_count,
                    "success": record.success,
                }
                results.append(result_entry)
            
            ranking_mode = "activation_weighted" if use_activation else "semantic_only"
            
            return {
                "success": True,
                "query": query,
                "found": len(results),
                "results": results,
                "search_mode": "semantic_awam",
                "ranking": ranking_mode,
                "use_activation": use_activation,
                "note": "Using FALLBACK implementation (import from tools module failed)"
            }
        
        except Exception as e:
            logger.error(f"[Recall-Fallback] Error: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "results": []
            }
    
    # Mark that we're using fallback
    RECALL_ANALYSIS_AVAILABLE = True  # Set to True so tool can be called
    logger.info("[✅ OK] Fallback recall_similar_analysis_impl is now available")


try:
    from tools.store_analysis_memory import (
        handle_store_analysis_memory,
        validate_store_parameters,
        format_store_result
    )
    STORE_ANALYSIS_AVAILABLE = True
    logger.info("[OK] store_analysis_memory tool imported")
except ImportError as e:
    STORE_ANALYSIS_AVAILABLE = False
    logger.warning(f"store_analysis_memory tool not available: {e}")
# Context Manager - in core/
try:
    from core.context_manager import ContextManager
    CONTEXT_MANAGER_AVAILABLE = True
    logger.info("[OK] ContextManager imported from core/")
except ImportError as e:
    CONTEXT_MANAGER_AVAILABLE = False
    logger.warning(f"ContextManager not available: {e}")

# Code Generator - in services/
try:
    from services.code_generator import CodeGenerator
    CODE_GENERATOR_AVAILABLE = True
    logger.info("[OK] CodeGenerator imported from services/")
except ImportError as e:
    CODE_GENERATOR_AVAILABLE = False
    logger.warning(f"CodeGenerator not available: {e}")

# Multi Source Coordinator (original) - in services/
try:
    from services.multi_source import MultiSourceCoordinator
    MULTI_SOURCE_AVAILABLE = True
    logger.info("[OK] MultiSourceCoordinator imported from services/")
except ImportError as e:
    MULTI_SOURCE_AVAILABLE = False
    logger.warning(f"MultiSourceCoordinator not available: {e}")

# Schema Monitor - in services/
try:
    from services.schema_monitor import SchemaMonitor
    SCHEMA_MONITOR_AVAILABLE = True
    logger.info("[OK] SchemaMonitor imported from services/")
except ImportError as e:
    SCHEMA_MONITOR_AVAILABLE = False
    logger.warning(f"SchemaMonitor not available: {e}")

# Query Parser - in holographic/
try:
    from intelligence.query_parser import QueryParser
    QUERY_PARSER_AVAILABLE = True
    logger.info("[OK] QueryParser imported from holographic/")
except ImportError as e:
    QUERY_PARSER_AVAILABLE = False
    logger.warning(f"QueryParser not available: {e}")

# Dynamic Source Registration modules (NEW in v2.4) - in src/
try:
    from source_registry import (
        SourceRegistry,
        SourceType,
        SourceStatus,
        SourceConfig,
        get_registry
    )
    from source_connectors import (
        ConnectorFactory,
        DataConnector,
        get_factory
    )
    from multi_source_enhanced import (
        EnhancedMultiSourceCoordinator,
        get_coordinator
    )
    DYNAMIC_SOURCE_AVAILABLE = True
    logger.info("[OK] Dynamic Source modules imported from src/")
except ImportError as e:
    DYNAMIC_SOURCE_AVAILABLE = False
    logger.warning(f"Dynamic Source modules not available: {e}")

# Holographic modules - in holographic/
try:
    from intelligence.analysis_memory import AnalysisMemory
    from intelligence.schema_gravity import SchemaGravity
    from intelligence.embeddings import SemanticEncoder
    
    # Create wrapper class for compatibility
    class HolographicMemory:
        def __init__(self):
            self.memory = AnalysisMemory()
            self.encoder = SemanticEncoder()
        
        def recall_similar(self, query, top_k=5, min_similarity=0.3, 
                          source_filter=None, type_filter=None):
            return self.memory.search_similar(query, top_k=top_k)
        
        def store(self, analysis_data):
            return self.memory.store(analysis_data)
    
    def get_holographic_memory():
        return HolographicMemory()
    
    logger.info("[OK] Analytical Memory (AWAM) initialized")
    logger.info("[OK] Schema Gravity initialized")

except ImportError as e:
    HOLOGRAPHIC_AVAILABLE = False
    logger.warning(f"Holographic module not available: {e}")

# Data loaders - in data_loaders/
try:
    from data_loaders.loader_factory import LoaderFactory
    
    def get_loader_factory():
        return LoaderFactory()
    
    DATA_LOADERS_AVAILABLE = True
    logger.info("[OK] Data loaders imported from data_loaders/")
except ImportError as e:
    DATA_LOADERS_AVAILABLE = False
    logger.warning(f"Data loaders not available: {e}")

# Data quality - in data_quality/
try:
    from data_quality.profiler import DataProfiler
    from data_quality.validators import DataValidator
    DATA_QUALITY_AVAILABLE = True
    logger.info("[OK] Data quality module imported from data_quality/")
except ImportError as e:
    DATA_QUALITY_AVAILABLE = False
    logger.warning(f"Data quality module not available: {e}")

# Sequential thinking - in sequential_thinking/
try:
    from sequential_thinking.planner import AnalysisPlanner
    from sequential_thinking.executor import StepExecutor
    SEQUENTIAL_THINKING_AVAILABLE = True
    logger.info("[OK] Sequential thinking imported")
except ImportError as e:
    SEQUENTIAL_THINKING_AVAILABLE = False
    logger.warning(f"Sequential thinking not available: {e}")

# Memory module - in memory/
try:
    from memory import AnalysisMemory as MemoryAnalysisMemory, SimilaritySearcher
    KnowledgeGraph = MemoryAnalysisMemory
    SimilaritySearch = SimilaritySearcher
    MEMORY_MODULE_AVAILABLE = True
    logger.info("[OK] Memory module imported")
except ImportError as e:
    MEMORY_MODULE_AVAILABLE = False
    logger.warning(f"Memory module not available: {e}")

# Visualization module (NEW in v2.5) - in src/visualization/
try:
    from visualization import (
        ChartSuggester,
        VisualizationCodeGenerator,
        ChartConfig,
        PlotBackend,
        suggest_charts,
        generate_chart_code
    )
    VISUALIZATION_AVAILABLE = True
    logger.info("[OK] Visualization module imported from src/visualization/")
except ImportError as e:
    VISUALIZATION_AVAILABLE = False
    logger.warning(f"Visualization module not available: {e}")

# ============================================================================
# SERVER INITIALIZATION
# ============================================================================

server = Server("mcp-analytics")

logger.info("=" * 60)
logger.info("MCP Analytics Server v2.5 Starting...")
logger.info(f"Project Root: {PROJECT_ROOT}")
logger.info("=" * 60)

# Initialize component references
context_manager = None
code_generator = None
multi_source_coordinator = None
schema_monitor = None
query_parser = None
source_registry = None
connector_factory = None
enhanced_coordinator = None
holographic_memory = None
schema_gravity = None
loader_factory = None
data_profiler = None
data_validator = None
analysis_planner = None
step_executor = None
knowledge_graph = None
similarity_search = None
chart_suggester = None
viz_code_generator = None
HOLOGRAPHIC_AVAILABLE = False
# === INTELLIGENCE LAYER COMPONENTS (NEW) ===
intelligence_config = None
awam_engine = None
schema_gravity = None

# Analysis plans storage
analysis_plans: Dict[str, Any] = {}

# ============================================================================
# COMPONENT INITIALIZATION
# ============================================================================

def initialize_components():
    """Initialize all server components"""
    global context_manager, code_generator, multi_source_coordinator
    global schema_monitor, query_parser
    global source_registry, connector_factory, enhanced_coordinator
    global holographic_memory, schema_gravity
    global loader_factory, data_profiler, data_validator
    global analysis_planner, step_executor
    global knowledge_graph, similarity_search
    global chart_suggester, viz_code_generator
    
    logger.info("Initializing components...")
    
    # Context Manager
    if CONTEXT_MANAGER_AVAILABLE:
        try:
            context_manager = ContextManager(project_root=str(PROJECT_ROOT))
            context_manager.load_from_artifacts()
            sources_count = len(context_manager.context.get('sources', {}))
            logger.info(f"[OK] ContextManager: {sources_count} sources loaded")
        except Exception as e:
            logger.error(f"[FAIL] ContextManager: {e}")
    
    # Code Generator
    if CODE_GENERATOR_AVAILABLE and context_manager:
        try:
            try:
                code_generator = CodeGenerator(str(PROJECT_ROOT), context_manager)
            except TypeError:
                code_generator = CodeGenerator(context_manager, str(PROJECT_ROOT))
            templates_count = len(code_generator.templates) if hasattr(code_generator, 'templates') else 0
            logger.info(f"[OK] CodeGenerator: {templates_count} templates")
        except Exception as e:
            logger.error(f"[FAIL] CodeGenerator: {e}")
    
    # Multi Source Coordinator (original)
    if MULTI_SOURCE_AVAILABLE:
        try:
            multi_source_coordinator = MultiSourceCoordinator(str(PROJECT_ROOT))
            logger.info("[OK] MultiSourceCoordinator initialized")
        except Exception as e:
            logger.error(f"[FAIL] MultiSourceCoordinator: {e}")
    
    # Schema Monitor
    if SCHEMA_MONITOR_AVAILABLE and context_manager:
        try:
            try:
                schema_monitor = SchemaMonitor(str(PROJECT_ROOT), context_manager)
            except TypeError:
                schema_monitor = SchemaMonitor(context_manager, str(PROJECT_ROOT))
            logger.info("[OK] SchemaMonitor initialized")
        except Exception as e:
            logger.error(f"[FAIL] SchemaMonitor: {e}")
    
    # Query Parser
    if QUERY_PARSER_AVAILABLE:
        try:
            query_parser = QueryParser()
            logger.info("[OK] QueryParser initialized")
        except Exception as e:
            logger.error(f"[FAIL] QueryParser: {e}")
    
    # === INTELLIGENCE LAYER INITIALIZATION (NEW) ===
    logger.info("=" * 60)
    logger.info("[Intelligence] Initializing Analysis Memory + Schema Gravity...")
    
    global intelligence_config, awam_engine, schema_gravity, HOLOGRAPHIC_AVAILABLE
    
    # Load config
    intelligence_config = IntelligenceConfig()
    
    # Ensure storage paths exist
    awam_path = PROJECT_ROOT / "data" / "artifacts" / "awam"
    schema_gravity_path = PROJECT_ROOT / "data" / "artifacts" / "schema_gravity"
    awam_path.mkdir(parents=True, exist_ok=True)
    schema_gravity_path.mkdir(parents=True, exist_ok=True)
    
    # Initialize AWAM Engine
    try:
        awam_engine = AnalysisMemory(
            encoder=create_encoder(intelligence_config.encoder_mode),
            storage_path=str(awam_path)
        )
        logger.info("[OK] AWAM (Analytical Memory) initialized")
    except Exception as e:
        logger.error(f"[FAIL] AWAM initialization: {e}")
        awam_engine = None
    
    # Initialize Schema Gravity
    try:
        schema_gravity = SchemaGravity(
            storage_path=str(schema_gravity_path)
        )
        logger.info("[OK] Schema Gravity initialized")
    except Exception as e:
        logger.error(f"[FAIL] Schema Gravity initialization: {e}")
        schema_gravity = None
    
    # Set feature flag (for status reporting)
    HOLOGRAPHIC_AVAILABLE = (awam_engine is not None and schema_gravity is not None)
    
    if awam_engine and schema_gravity:
        logger.info(
            f"[OK] Analysis Memory initialized "
            f"(min_similarity={intelligence_config.min_similarity}, "
            f"max_results={intelligence_config.max_results})"
        )

    # Dynamic Source Registration
    if DYNAMIC_SOURCE_AVAILABLE:
        try:
            registry_path = str(PROJECT_ROOT / "data" / "artifacts" / "mcp" / "source_registry.json")
            source_registry = get_registry(registry_path)
            connector_factory = get_factory()
            enhanced_coordinator = get_coordinator()
            sources_count = len(source_registry.sources)
            logger.info(f"[OK] Dynamic Source Registry: {sources_count} sources")
        except Exception as e:
            logger.error(f"[FAIL] Dynamic Source: {e}")
    
    # Data Loaders
    if DATA_LOADERS_AVAILABLE:
        try:
            loader_factory = get_loader_factory()
            logger.info("[OK] Data Loaders initialized")
        except Exception as e:
            logger.error(f"[FAIL] Data Loaders: {e}")
    
    # Data Quality
    if DATA_QUALITY_AVAILABLE:
        try:
            data_profiler = DataProfiler()
            data_validator = DataValidator()
            logger.info("[OK] Data Quality initialized")
        except Exception as e:
            logger.error(f"[FAIL] Data Quality: {e}")
    
    # Sequential Thinking
    if SEQUENTIAL_THINKING_AVAILABLE:
        try:
            analysis_planner = AnalysisPlanner()
            try:
                step_executor = StepExecutor(planner=analysis_planner)
            except TypeError:
                step_executor = StepExecutor(analysis_planner)
            logger.info("[OK] Sequential Thinking initialized")
        except Exception as e:
            logger.error(f"[FAIL] Sequential Thinking: {e}")
    
    # Memory Module
    if MEMORY_MODULE_AVAILABLE:
        try:
            knowledge_graph = KnowledgeGraph()
            similarity_search = SimilaritySearch(memory=knowledge_graph)
            logger.info("[OK] Memory Module initialized")
        except Exception as e:
            logger.error(f"[FAIL] Memory Module: {e}")
    
    # Visualization (NEW in v2.5)
    if VISUALIZATION_AVAILABLE:
        try:
            chart_suggester = ChartSuggester()
            viz_code_generator = VisualizationCodeGenerator()
            logger.info("[OK] Visualization Module initialized")
        except Exception as e:
            logger.error(f"[FAIL] Visualization: {e}")
    
    logger.info("Component initialization complete")

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def format_schema_preview(schema: dict, max_tables: int = 3, max_cols: int = 5) -> str:
    """Format schema for preview display"""
    if not schema:
        return "No schema available"
    
    lines = []
    for i, (table, info) in enumerate(schema.items()):
        if i >= max_tables:
            lines.append(f"... and {len(schema) - max_tables} more tables")
            break
        
        if isinstance(info, dict) and 'columns' in info:
            cols = info['columns'][:max_cols]
            more = len(info['columns']) - max_cols
            col_str = ", ".join(str(c) for c in cols)
            if more > 0:
                col_str += f" ... (+{more} more)"
            lines.append(f"- {table}: [{col_str}]")
        elif isinstance(info, dict) and 'error' in info:
            lines.append(f"- {table}: Error - {info['error']}")
        else:
            lines.append(f"- {table}: {info}")
    
    return "\n".join(lines)


def resolve_path(path: str) -> str:
    """
    Resolve relative paths to absolute.
    """
    path = path.replace('\\', '/')
    
    if os.path.isabs(path):
        return path
    return str(PROJECT_ROOT / path)

# ============================================================================
# TOOL DEFINITIONS
# ============================================================================

@server.list_tools()
async def list_tools() -> List[Tool]:
    """List all available tools"""
    tools = [
        Tool(
            name="store_analysis_memory",
            description="Explicitly store an analysis result into AWAM memory. "
                        "Called after a successful analysis to enable learning and future recall.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Natural language description of the analysis performed"
                    },
                    "analysis_type": {
                        "type": "string",
                        "description": "Type of analysis performed (revenue_by_category, time_series, comparison, etc.)",
                        "default": "general"
                    },
                    "sources": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of data sources used in this analysis (e.g., ['olist', 'amazon'])"
                    },
                    "code": {
                        "type": "string",
                        "description": "Generated Python code or code used in the analysis"
                    },
                    "timestamp": {
                        "type": "number",
                        "description": "Unix timestamp of analysis (auto-generated if not provided)"
                    },
                    "metadata": {
                        "type": "object",
                        "description": "Optional metadata dictionary (e.g., {'success': True, 'user_id': 'abc'})"
                    }
                },
                "required": ["query", "analysis_type", "sources", "code"]
            }
        ),
        Tool(
            name="get_context_summary",
            description="Get comprehensive analytics context including schemas, relationships, and metadata. Solves Limitation #1: Context Persistence.",
            inputSchema={
                "type": "object",
                "properties": {
                    "include_samples": {
                        "type": "boolean",
                        "description": "Include sample data values",
                        "default": False
                    },
                    "reload": {
                        "type": "boolean",
                        "description": "Force reload context from artifacts",
                        "default": False
                    }
                }
            }
        ),
        Tool(
            name="query_multi_source",
            description="Execute analytical queries across multiple registered data sources with automatic coordination. Supports dynamically registered sources.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query_description": {
                        "type": "string",
                        "description": "Natural language description of what to query"
                    },
                    "sources": {
                        "type": "string",
                        "description": "Comma-separated list of source names (empty = all)",
                        "default": ""
                    },
                    "query_type": {
                        "type": "string",
                        "enum": ["revenue_by_category", "custom"],
                        "default": "revenue_by_category"
                    },
                    "top_n": {
                        "type": "integer",
                        "description": "Number of top results",
                        "default": 10
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json", "text"],
                        "default": "markdown"
                    }
                },
                "required": ["query_description"]
            }
        ),
        Tool(
            name="check_schema_drift",
            description="Detect schema changes using checksum comparison and optional gravity-based semantic drift detection.",
            inputSchema={
                "type": "object",
                "properties": {
                    "sources": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Sources to check",
                        "default": ["olist", "retail"]
                    },
                    "use_gravity": {
                        "type": "boolean",
                        "description": "Enable gravity-based semantic drift detection",
                        "default": True
                    },
                    "auto_update": {
                        "type": "boolean",
                        "description": "Automatically update schemas if drift detected",
                        "default": False
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json", "text"],
                        "default": "markdown"
                    }
                }
            }
        ),
        Tool(
            name="generate_analysis_code",
            description="Generate Python code from pre-built templates. 519x faster than LLM API.",
            inputSchema={
                "type": "object",
                "properties": {
                    "analysis_type": {
                        "type": "string",
                        "enum": ["revenue_by_category", "customer_segmentation", "time_series_analysis"],
                        "description": "Type of analysis to generate"
                    },
                    "parameters": {
                        "type": "object",
                        "description": "Analysis-specific parameters",
                        "properties": {
                            "top_n": {"type": "integer", "default": 10},
                            "include_visualization": {"type": "boolean", "default": True},
                            "exchange_rate": {"type": "number", "default": 5.0},
                            "aggregation_level": {
                                "type": "string",
                                "enum": ["daily", "weekly", "monthly"],
                                "default": "monthly"
                            }
                        }
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "code_only", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["analysis_type"]
            }
        ),
        Tool(
            name="plan_analysis",
            description="Decompose complex analytical queries into executable steps with dependency management.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Complex analytical query to decompose"
                    },
                    "available_sources": {
                        "type": "array",
                        "items": {"type": "string"},
                        "default": ["olist", "retail"]
                    },
                    "max_steps": {
                        "type": "integer",
                        "description": "Maximum number of steps",
                        "default": 10
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["query"]
            }
        ),
        Tool(
            name="execute_analysis_step",
            description="Execute steps from an analysis plan.",
            inputSchema={
                "type": "object",
                "properties": {
                    "plan_id": {
                        "type": "string",
                        "description": "ID of the plan to execute"
                    },
                    "step_id": {
                        "type": "integer",
                        "description": "Specific step ID to execute"
                    },
                    "execute_all": {
                        "type": "boolean",
                        "description": "Execute all remaining steps",
                        "default": False
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["plan_id"]
            }
        ),
        Tool(
            name="recall_similar_analysis",
            description="Recall similar past analyses with activation-weighted scoring. ",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                    "type": "string",
                    "description": "Natural language search query"
                    },
                    "top_k": {
                    "type": "integer",
                    "description": "Maximum number of results to return",
                    "default": 5
                    },
                    "type_filter": {
                    "type": "string",
                    "description": "Filter by analysis_type (e.g., 'revenue_by_category')"
                    },
                    "source_filter": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Filter by data sources"
                    },
                    "min_similarity": {
                    "type": "number",
                    "description": "Minimum similarity threshold (0.0-1.0)"
                    },
                    "use_activation": {
                    "type": "boolean",
                    "description": "Use activation-weighted ranking (default: true)",
                    "default": True
                    }
                },
                "required": ["query"]
            }
        ),
        Tool(
            name="load_data",
            description="Load data from various file formats (CSV, Excel, JSON, XML, Parquet) with auto-detection and schema extraction.",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to the data file"
                    },
                    "baseline": {
                        "type": "boolean",
                        "description": "Register this schema as baseline for future drift detection",
                        "default": False
                    },
                    "source_name": {
                        "type": "string",
                        "description": "Logical dataset identifier used for schema tracking",
                        "default": ""
                    },   
                    "format_type": {
                        "type": "string",
                        "enum": ["csv", "excel", "json", "xml", "parquet"],
                        "description": "Override auto-detection"
                    },
                    "sheet_name": {
                        "type": "string",
                        "description": "For Excel: sheet name or index"
                    },
                    "encoding": {
                        "type": "string",
                        "description": "File encoding",
                        "default": "utf-8"
                    },
                    "preview_rows": {
                        "type": "integer",
                        "description": "Number of preview rows",
                        "default": 5
                    },
                    "include_profile": {
                        "type": "boolean",
                        "description": "Include data quality profile",
                        "default": False
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["file_path"]
            }
        ),
        Tool(
            name="profile_data",
            description="Profile a dataset with comprehensive statistics, quality checks, and issue detection.",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to data file"
                    },
                    "dataset_name": {
                        "type": "string",
                        "description": "Name for the dataset",
                        "default": "dataset"
                    },
                    "include_quality_check": {
                        "type": "boolean",
                        "description": "Include quality issues detection",
                        "default": True
                    },
                    "top_n_values": {
                        "type": "integer",
                        "description": "Number of top values per column",
                        "default": 5
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json", "html"],
                        "default": "markdown"
                    }
                },
                "required": ["file_path"]
            }
        ),
        Tool(
            name="validate_data",
            description="Validate data against custom rules or predefined rule sets.",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "Path to data file"
                    },
                    "dataset_name": {
                        "type": "string",
                        "description": "Name for the dataset",
                        "default": "dataset"
                    },
                    "rules": {
                        "type": "array",
                        "description": "List of validation rules",
                        "items": {
                            "type": "object",
                            "properties": {
                                "type": {
                                    "type": "string",
                                    "enum": ["not_null", "unique", "range", "in_set", "regex", "length"]
                                },
                                "column": {"type": "string"},
                                "params": {"type": "object"}
                            },
                            "required": ["type", "column"]
                        }
                    },
                    "preset": {
                        "type": "string",
                        "enum": ["ecommerce", "financial", "custom"],
                        "description": "Use predefined rule set",
                        "default": "custom"
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["file_path"]
            }
        ),
        Tool(
            name="list_data_sources",
            description="List all registered data sources with optional filtering.",
            inputSchema={
                "type": "object",
                "properties": {
                    "source_type": {
                        "type": "string",
                        "description": "Filter by source type",
                        "default": ""
                    },
                    "tags": {
                        "type": "string",
                        "description": "Filter by tags (comma-separated)",
                        "default": ""
                    },
                    "show_details": {
                        "type": "boolean",
                        "description": "Show detailed information",
                        "default": False
                    }
                }
            }
        ),
        # NEW IN v2.5: Visualization Tools
        Tool(
            name="suggest_visualization",
            description="Analyzes data columns and suggests appropriate chart types with confidence scores. Helps users choose the best visualization for their data.",
            inputSchema={
                "type": "object",
                "properties": {
                    "data_source": {
                        "type": "string",
                        "description": "Path to data file (CSV, Parquet, Excel) or registered source name"
                    },
                    "columns": {
                        "type": "string",
                        "description": "Comma-separated list of columns to analyze (optional, analyzes all if not specified)"
                    },
                    "purpose": {
                        "type": "string",
                        "enum": ["comparison", "trend", "distribution", "composition", "relationship"],
                        "description": "Optional hint about analysis purpose to filter suggestions"
                    },
                    "max_suggestions": {
                        "type": "integer",
                        "default": 5,
                        "description": "Maximum number of suggestions to return"
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["markdown", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["data_source"]
            }
        ),
        Tool(
            name="generate_chart_code",
            description="Generates Python code for creating charts using Matplotlib or Plotly. Returns ready-to-run code.",
            inputSchema={
                "type": "object",
                "properties": {
                    "chart_type": {
                        "type": "string",
                        "enum": ["line", "bar", "horizontal_bar", "pie", "scatter", "histogram", "box", "heatmap", "area", "grouped_bar", "stacked_bar"],
                        "description": "Type of chart to generate"
                    },
                    "data_source": {
                        "type": "string",
                        "description": "Path to data file"
                    },
                    "x": {
                        "type": "string",
                        "description": "Column name for X-axis"
                    },
                    "y": {
                        "type": "string",
                        "description": "Column name for Y-axis (values)"
                    },
                    "color": {
                        "type": "string",
                        "description": "Optional column for color grouping"
                    },
                    "title": {
                        "type": "string",
                        "description": "Chart title"
                    },
                    "x_label": {
                        "type": "string",
                        "description": "X-axis label"
                    },
                    "y_label": {
                        "type": "string",
                        "description": "Y-axis label"
                    },
                    "aggregation": {
                        "type": "string",
                        "enum": ["sum", "mean", "count", "max", "min", "median"],
                        "default": "sum",
                        "description": "Aggregation function for grouping"
                    },
                    "top_n": {
                        "type": "integer",
                        "default": 10,
                        "description": "Limit to top N values"
                    },
                    "sort_ascending": {
                        "type": "boolean",
                        "default": False,
                        "description": "Sort in ascending order"
                    },
                    "save_path": {
                        "type": "string",
                        "description": "Optional path to save the chart image"
                    },
                    "backend": {
                        "type": "string",
                        "enum": ["matplotlib", "plotly"],
                        "default": "matplotlib",
                        "description": "Plotting library to use"
                    },
                    "figsize_width": {
                        "type": "integer",
                        "default": 12,
                        "description": "Figure width in inches"
                    },
                    "figsize_height": {
                        "type": "integer",
                        "default": 6,
                        "description": "Figure height in inches"
                    },
                    "palette": {
                        "type": "string",
                        "default": "viridis",
                        "description": "Color palette"
                    },
                    "output_format": {
                        "type": "string",
                        "enum": ["code", "markdown", "json"],
                        "default": "markdown"
                    }
                },
                "required": ["chart_type", "data_source", "x", "y"]
            }
        )
    ]
    
    return tools

# ============================================================================
# TOOL IMPLEMENTATIONS
# ============================================================================
DISABLED_TOOLS = {
    "register_data_source",
    "list_data_sources"
}
@server.call_tool()
async def call_tool(name: str, arguments: Dict[str, Any]) -> List[TextContent]:
    """Handle tool calls with intelligence layer"""
    logger.info(f"Tool called: {name}")
    logger.debug(f"Arguments: {arguments}")

    if name in DISABLED_TOOLS:
        return [TextContent(
            type="text",
            text="This tool is disabled in analytics evaluation mode."
        )]

    try:
        # === INTELLIGENCE PRE-PROCESS (SAFE) ===
        intelligence_context = {}
        try:
            intelligence_context = await intelligence_pre_process(name, arguments)
        except Exception as e:
            logger.warning(f"[Intelligence][Pre] Failed: {e}")

        # === EXECUTE TOOL (UNCHANGED LOGIC) ===
        if name == "get_context_summary":
            result = await handle_get_context_summary(arguments)
        elif name == "store_analysis_memory":
            logger.info("[Tool] store_analysis_memory called")
            result = await handle_store_analysis_memory(arguments, awam_engine)
            logger.info("[Tool] store_analysis_memory completed")
        elif name == "query_multi_source":
            result = await handle_query_multi_source(arguments)
        elif name == "check_schema_drift":
            result = await handle_check_schema_drift(arguments)
        elif name == "generate_analysis_code":
            result = await handle_generate_analysis_code(arguments)
        elif name == "plan_analysis":
            result = await handle_plan_analysis(arguments)
        elif name == "execute_analysis_step":
            result = await handle_execute_analysis_step(arguments)
        elif name == "recall_similar_analysis":
            if not RECALL_ANALYSIS_AVAILABLE or recall_similar_analysis_impl is None:
                result = {
                    "success": False,
                    "error": "recall_similar_analysis tool not available"
                }
            else:
                result = await recall_similar_analysis_impl(arguments, awam_engine)
        elif name == "load_data":
            result = await handle_load_data(arguments)
        elif name == "profile_data":
            result = await handle_profile_data(arguments)
        elif name == "validate_data":
            result = await handle_validate_data(arguments)
        elif name == "register_data_source":
            result = await handle_register_data_source(arguments)
        elif name == "list_data_sources":
            result = await handle_list_data_sources(arguments)
        elif name == "suggest_visualization":
            result = await handle_suggest_visualization(arguments)
        elif name == "generate_chart_code":
            result = await handle_generate_chart_code(arguments)
        else:
            result = f"Unknown tool: {name}"

        # === INTELLIGENCE POST-PROCESS (LEARNING ONLY) ===
        try:
            if isinstance(result, dict):
                await intelligence_post_process(name, arguments, result)
        except Exception as e:
            logger.warning(f"[Intelligence][Post] Failed: {e}")

        # === ATTACH METADATA (NON-INTRUSIVE) ===
        if isinstance(result, dict) and intelligence_context:
            result["_intelligence"] = intelligence_context

        return [TextContent(type="text", text=json.dumps(result, default=str))]

    except Exception as e:
        logger.error(f"Tool error ({name}): {e}", exc_info=True)
        return [TextContent(type="text", text=f"Error: {str(e)}")]

# ============================================================================
# TOOL HANDLERS (Original 12 tools)
# ============================================================================

async def handle_get_context_summary(args: Dict[str, Any]) -> Dict[str, Any]:
    """Handle get_context_summary tool - Return comprehensive context summary"""
    include_samples = args.get("include_samples", False)
    reload_ctx = args.get("reload", False)
    
    if not context_manager:
        return {
            "success": False,
            "error": "Context manager not available. Please check server initialization."
        }
    
    try:
        if reload_ctx:
            context_manager.load_from_artifacts(force_reload=True)
        
        context = context_manager.context
        sources_info = context.get("sources", {})
        
        # Build context summary
        context_summary = {
            "success": True,
            "sources": {},
            "intelligence_layer": {
                "awam": {
                    "available": awam_engine is not None,
                    "status": "initialized" if awam_engine else "not_initialized"
                },
                "schema_gravity": {
                    "available": schema_gravity is not None,
                    "status": "initialized" if schema_gravity else "not_initialized"
                }
            },
            "features": {
                "dynamic_sources": DYNAMIC_SOURCE_AVAILABLE,
                "code_generator": CODE_GENERATOR_AVAILABLE,
                "data_loaders": DATA_LOADERS_AVAILABLE,
                "data_quality": DATA_QUALITY_AVAILABLE,
                "sequential_thinking": SEQUENTIAL_THINKING_AVAILABLE,
                "visualization": VISUALIZATION_AVAILABLE
            }
        }
        
        # Add source details
        for source_name, source_info in sources_info.items():
            if isinstance(source_info, dict):
                schema = source_info.get("schema", {})
                if isinstance(schema, dict) and "columns" in schema:
                    col_count = len(schema["columns"])
                elif isinstance(schema, dict):
                    col_count = len(schema)
                else:
                    col_count = 0
                
                context_summary["sources"][source_name] = {
                    "type": source_info.get("type", "unknown"),
                    "columns": col_count,
                    "has_baseline": "schema" in source_info
                }
        
        # Add AWAM statistics if available
        if awam_engine:
            try:
                stats = awam_engine.get_statistics()
                context_summary["intelligence_layer"]["awam"]["statistics"] = stats
            except Exception as e:
                logger.warning(f"Could not get AWAM statistics: {e}")
        
        # Add Schema Gravity statistics if available
        if schema_gravity:
            try:
                stats = schema_gravity.get_statistics()
                context_summary["intelligence_layer"]["schema_gravity"]["statistics"] = stats
            except Exception as e:
                logger.warning(f"Could not get Schema Gravity statistics: {e}")
        
        return context_summary
        
    except Exception as e:
        logger.error(f"Error in get_context_summary: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e)
        }


async def handle_query_multi_source(args: Dict[str, Any]) -> str:
    """Handle query_multi_source tool"""
    query_description = args.get("query_description", "")
    sources_str = args.get("sources", "")
    query_type = args.get("query_type", "revenue_by_category")
    top_n = args.get("top_n", 10)
    output_format = args.get("output_format", "markdown")
    
    if DYNAMIC_SOURCE_AVAILABLE and enhanced_coordinator:
        if sources_str:
            source_list = [s.strip() for s in sources_str.split(",") if s.strip()]
        else:
            source_list = [s['name'] for s in source_registry.list_sources()]
        
        if query_type == "revenue_by_category":
            result = enhanced_coordinator.query_revenue_by_category(
                sources=source_list,
                top_n=top_n,
                normalize_currency=True,
                target_currency='USD'
            )
        else:
            result = {"message": "Custom query type - use original coordinator"}
        
    elif MULTI_SOURCE_AVAILABLE and multi_source_coordinator:
        if query_type == "revenue_by_category":
            result = multi_source_coordinator.query_revenue_by_category(top_n=top_n)
        else:
            result = {"message": "Query type not supported"}
    else:
        return "Multi-source coordinator not available"
    
    if output_format == "json":
        return json.dumps(result, indent=2, default=str)
    
    lines = ["## Multi-Source Query Results\n"]
    lines.append(f"**Query:** {query_description}")
    lines.append(f"**Type:** {query_type}\n")
    
    if isinstance(result, dict):
        if 'by_source' in result:
            for source, data in result.get('by_source', {}).items():
                lines.append(f"### {source}")
                if isinstance(data, dict) and 'error' in data:
                    lines.append(f"Error: {data['error']}")
                elif isinstance(data, dict):
                    lines.append(f"**Total:** ${data.get('total', 0):,.2f}")
                lines.append("")
        else:
            lines.append(f"Result: {result}")
    
    return "\n".join(lines)


async def handle_check_schema_drift(args: Dict[str, Any]) -> str:
    """Handle check_schema_drift tool - COMPLETE with impact details"""

    sources = args.get("sources", [])
    output_format = args.get("output_format", "markdown")

    if not schema_gravity:
        return "Schema Gravity not initialized"

    if not context_manager:
        return "Context manager not available"

    results = {
        "sources": {},
        "drift_detected": False
    }

    # 🔑 Runtime schemas ONLY
    runtime_sources = context_manager.context.get("sources", {})

    for source in sources:
        try:
            current_schema = None
            schema_origin = None

            # 1️⃣ Try runtime schema (if available)
            source_info = runtime_sources.get(source)
            if isinstance(source_info, dict):
                current_schema = source_info.get("schema")
                if current_schema:
                    schema_origin = "runtime"

            # 2️⃣ Fallback to Schema Gravity baseline (PERSISTENT)
            if not current_schema:
                try:
                    baseline_schema = schema_gravity.get_baseline(source)
                    if baseline_schema:
                        current_schema = baseline_schema
                        schema_origin = "baseline"
                except Exception as e:
                    logger.warning(
                        f"[SchemaDrift] Cannot load baseline for '{source}': {e}"
                    )

            # 3️⃣ No schema anywhere → error
            if not current_schema:
                results["sources"][source] = {
                    "error": (
                        f"No schema available for source '{source}' "
                        f"(neither runtime nor baseline)"
                    )
                }
                continue

            # 4️⃣ Perform drift check
            report = schema_gravity.check_drift(
                schema=current_schema,
                source=source
            )

            # ✅ FIXED: Extract ALL fields including impact details from report
            results["sources"][source] = {
                "has_drift": report.has_drift,
                "severity": report.severity,
                "total_impact": round(getattr(report, "total_impact", 0.0), 4),  # ✅ NEW
                "event_count": len(report.events or []),
                "schema_used": schema_origin,
                "events": [
                    {
                        "column": e.column,
                        "drift_type": e.drift_type,
                        "severity": e.severity,
                        # ✅ NEW: Extract impact fields
                        "column_importance": round(getattr(e, "column_importance", 0.0), 4),
                        "change_severity": round(getattr(e, "change_severity", 0.0), 4),
                        "impact_score": round(getattr(e, "impact_score", 0.0), 4),
                        "message": getattr(e, "message", "")
                    }
                    for e in (report.events or [])
                ]
            }

            if report.has_drift:
                results["drift_detected"] = True

        except Exception as e:
            results["sources"][source] = {"error": str(e)}

    if output_format == "json":
        return json.dumps(results, indent=2)

    # ================================================================
    # ✅ MARKDOWN OUTPUT WITH COMPLETE IMPACT DETAILS (Section 4.6)
    # ================================================================
    lines = ["## Schema Drift Detection\n"]
    status = "DRIFT DETECTED" if results["drift_detected"] else "NO DRIFT"
    lines.append(f"**Status:** {status}\n")

    for source, info in results["sources"].items():
        if "error" in info:
            lines.append(f"- **{source}:** ❌ {info['error']}")
        else:
            icon = "⚠️" if info["has_drift"] else "✅"
            total_impact = info.get("total_impact", 0.0)  # ✅ NEW: Get total_impact
            
            # ✅ NEW: Show source header with total impact
            lines.append(
                f"- **{source}:** {icon} {info['severity']} "
                f"({info['event_count']} events, total_impact: {total_impact:.2f})"
            )
            
            # ✅ DETAILED: Show impact breakdown per event
            for e in info["events"]:
                lines.append(
                    f"  - [{e['severity']}] {e['drift_type']} → {e['column']}"
                )
                # ✅ NEW: Show impact calculation formula
                lines.append(
                    f"    Impact: w_c={e['column_importance']:.2f} × s_c={e['change_severity']:.2f} = {e['impact_score']:.2f}"
                )
                # Show message if available
                if e.get("message"):
                    lines.append(f"    {e['message']}")

    return "\n".join(lines)


async def handle_generate_analysis_code(args: Dict[str, Any]) -> str:
    """Handle generate_analysis_code tool"""
    analysis_type = args.get("analysis_type", "revenue_by_category")
    parameters = args.get("parameters", {})
    output_format = args.get("output_format", "markdown")
    
    if not code_generator:
        return "Code generator not available."
    
    start_time = datetime.now()
    
    try:
        result = code_generator.generate_code(
            template_name=analysis_type,
            parameters=parameters
        )
        code = result.get("code", "") if isinstance(result, dict) else str(result)
        execution_time = (datetime.now() - start_time).total_seconds()
    except Exception as e:
        return f"Code generation failed: {e}"
    
    if output_format == "code_only":
        return code
    
    if output_format == "json":
        return json.dumps({
            "analysis_type": analysis_type,
            "code": code,
            "execution_time": execution_time
        }, indent=2)
    
    lines = ["## Generated Analysis Code\n"]
    lines.append(f"**Type:** {analysis_type}")
    lines.append(f"**Time:** {execution_time:.3f}s\n")
    lines.append("```python")
    lines.append(code)
    lines.append("```")
    
    return "\n".join(lines)


async def handle_plan_analysis(args: Dict[str, Any]) -> str:
    """Handle plan_analysis tool"""
    query = args.get("query", "")
    available_sources = args.get("available_sources", ["olist", "retail"])
    max_steps = args.get("max_steps", 10)
    output_format = args.get("output_format", "markdown")
    
    if SEQUENTIAL_THINKING_AVAILABLE and analysis_planner:
        try:
            plan = analysis_planner.create_plan(query, available_sources, max_steps)
            plan_id = plan.get("plan_id", hashlib.md5(f"{query}{datetime.now()}".encode()).hexdigest()[:8])
            analysis_plans[plan_id] = plan
        except Exception as e:
            plan_id = hashlib.md5(f"{query}{datetime.now()}".encode()).hexdigest()[:8]
            plan = _create_basic_plan(query, available_sources, plan_id)
            analysis_plans[plan_id] = plan
    else:
        plan_id = hashlib.md5(f"{query}{datetime.now()}".encode()).hexdigest()[:8]
        plan = _create_basic_plan(query, available_sources, plan_id)
        analysis_plans[plan_id] = plan
    
    plan_dir = PROJECT_ROOT / "data" / "artifacts" / "mcp" / "plans"
    plan_dir.mkdir(parents=True, exist_ok=True)
    with open(plan_dir / f"{plan_id}.json", 'w', encoding='utf-8') as f:
        json.dump(plan, f, indent=2)
    
    if output_format == "json":
        return json.dumps({"plan_id": plan_id, **plan}, indent=2)
    
    steps = plan.get("steps", [])
    lines = ["## Analysis Plan\n"]
    lines.append(f"**Plan ID:** `{plan_id}`")
    lines.append(f"**Query:** {query}\n")
    
    for step in steps:
        lines.append(f"{step['id']}. **{step['type']}**: {step['description']}")
    
    lines.append(f"\nUse `execute_analysis_step(plan_id=\"{plan_id}\")` to execute.")
    
    return "\n".join(lines)


def _create_basic_plan(query: str, sources: List[str], plan_id: str) -> Dict:
    """Create a basic analysis plan"""
    return {
        "plan_id": plan_id,
        "query": query,
        "sources": sources,
        "steps": [
            {"id": 1, "type": "query", "description": f"Query from {', '.join(sources)}", "status": "pending", "dependencies": []},
            {"id": 2, "type": "code_generation", "description": "Generate analysis code", "status": "pending", "dependencies": [1]}
        ],
        "created_at": datetime.now().isoformat(),
        "status": "created"
    }


async def handle_execute_analysis_step(args: Dict[str, Any]) -> str:
    """Handle execute_analysis_step tool"""
    plan_id = args.get("plan_id", "")
    step_id = args.get("step_id")
    execute_all = args.get("execute_all", False)
    output_format = args.get("output_format", "markdown")
    
    if plan_id not in analysis_plans:
        plan_file = PROJECT_ROOT / "data" / "artifacts" / "mcp" / "plans" / f"{plan_id}.json"
        if plan_file.exists():
            with open(plan_file, encoding='utf-8') as f:
                analysis_plans[plan_id] = json.load(f)
        else:
            return f"Plan '{plan_id}' not found"
    
    plan = analysis_plans[plan_id]
    results = []
    
    steps_to_execute = plan["steps"] if execute_all else [
        s for s in plan["steps"] if s["id"] == step_id or (step_id is None and s["status"] == "pending")
    ][:1]
    
    for step in steps_to_execute:
        start_time = datetime.now()
        step["result"] = "Executed (basic mode)"
        step["status"] = "completed"
        step["execution_time"] = (datetime.now() - start_time).total_seconds()
        results.append(step)
    
    plan_file = PROJECT_ROOT / "data" / "artifacts" / "mcp" / "plans" / f"{plan_id}.json"
    with open(plan_file, 'w', encoding='utf-8') as f:
        json.dump(plan, f, indent=2)
    
    if output_format == "json":
        return json.dumps({"plan_id": plan_id, "executed_steps": results}, indent=2)
    
    lines = [f"## Execution Results for `{plan_id}`\n"]
    for step in results:
        lines.append(f"### Step {step['id']}: {step['type']}")
        lines.append(f"- **Status:** {step['status']}")
        lines.append(f"- **Result:** {step.get('result', 'N/A')}\n")
    
    return "\n".join(lines)


async def handle_load_data(args: Dict[str, Any]) -> str:
    """Handle load_data tool - NOW SUPPORTS SQL FILES!"""
    import pandas as pd
    import pyarrow.parquet as pq
    
    file_path = resolve_path(args.get("file_path", ""))
    format_type = args.get("format_type")
    sheet_name = args.get("sheet_name")
    encoding = args.get("encoding", "utf-8")
    preview_rows = args.get("preview_rows", 5)
    output_format = args.get("output_format", "markdown")
    baseline = bool(args.get("baseline", False))
    source_name = args.get("source_name") or Path(file_path).stem  # Use filename without extension
    
    # ============================================================
    # CHECK IF PATH EXISTS
    # ============================================================
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
    
    path = Path(file_path)
    is_directory = path.is_dir()
    is_sql = path.suffix.lower() == '.sql'
    
    # ============================================================
    # HANDLE SQL FILES (NEW!)
    # ============================================================
    if is_sql:
        logger.info(f"[LoadData] Loading SQL schema file: {path.name}")
        
        try:
            result = SQLFileLoader.load(path)
            
            if not result.get("success"):
                return f"SQL Error: {result.get('error', 'Unknown error')}"
            
            # Convert SQL schema to DataFrame schema format
            sql_schema = result.get("schema", {})
            df_schema = SQLFileLoader.to_dataframe_schema(sql_schema)
            
            # Create a pseudo-DataFrame for context storage
            # (SQL schema doesn't have actual rows)
            table_names = list(sql_schema.get("tables", {}).keys())
            table_count = len(table_names)
            total_columns = df_schema.get("column_count", 0)
            
            # Build schema for context
            schema = {
                "columns": df_schema.get("columns", []),
                "tables": sql_schema.get("tables", {}),
                "source_type": "database_schema"
            }
            
            # ============================================================
            # UPDATE RUNTIME CONTEXT
            # ============================================================
            if context_manager:
                ctx = context_manager.context
                ctx.setdefault("sources", {})
                
                ctx["sources"][source_name] = {
                    "schema": schema,
                    "file_path": file_path,
                    "is_directory": False,
                    "is_sql_schema": True,
                    "row_count": 0,  # No actual rows for schema
                    "column_count": total_columns,
                    "table_count": table_count,
                    "tables": table_names
                }
                
                try:
                    context_manager.save_context()
                except Exception as e:
                    logger.warning(f"[ContextManager] Save failed: {e}")
            
            # ============================================================
            # SCHEMA GRAVITY: REGISTER BASELINE (SQL SCHEMA)
            # ============================================================
            if schema_gravity:
                try:
                    if baseline:
                        report = schema_gravity.register_schema(
                            schema=schema,
                            source=source_name
                        )
                        logger.info(
                            f"[SchemaGravity] SQL baseline registered for '{source_name}' "
                            f"({table_count} tables, {total_columns} columns)"
                        )
                    else:
                        report = schema_gravity.check_drift(
                            schema=schema,
                            source=source_name
                        )
                        logger.info(
                            f"[SchemaGravity] SQL drift checked for '{source_name}'"
                        )
                except Exception as e:
                    logger.warning(f"[SchemaGravity] Error: {e}")
            
            # ============================================================
            # OUTPUT
            # ============================================================
            if output_format == "json":
                return json.dumps(
                    {
                        "file": file_path,
                        "source": source_name,
                        "baseline": baseline,
                        "type": "SQL Schema",
                        "tables": table_count,
                        "columns": total_columns,
                        "table_names": table_names
                    },
                    indent=2
                )
            
            # Markdown format
            lines = ["## SQL Schema Loaded\n"]
            lines.append(f"**File:** {path.name}")
            lines.append(f"**Type:** 📊 SQL Schema Definition")
            lines.append(f"**Source:** {source_name}")
            lines.append(f"**Baseline:** {'YES' if baseline else 'NO'}")
            lines.append(f"**Tables:** {table_count} | **Columns:** {total_columns}\n")
            
            lines.append("### Tables\n")
            for table_name, table_info in sql_schema.get("tables", {}).items():
                cols = table_info.get("columns", [])
                col_names = [c["name"] for c in cols]
                lines.append(f"#### {table_name} ({len(cols)} columns)")
                lines.append("| Column | Type | Nullable |\n|--------|------|----------|")
                for col in cols:
                    nullable_icon = "✓" if col.get("nullable", True) else "✗"
                    lines.append(
                        f"| {col['name']} | {col['dtype']} | {nullable_icon} |"
                    )
                lines.append("")
            
            return "\n".join(lines)
        
        except Exception as e:
            logger.error(f"[LoadData] SQL Error: {e}")
            return f"Error loading SQL file: {e}"
    
    # ============================================================
    # HANDLE DIRECTORIES (EXISTING)
    # ============================================================
    elif is_directory:
        logger.info(f"[LoadData] Loading directory: {path.name}")
        
        try:
            # Check what files are in directory
            parquet_files = list(path.glob("**/*.parquet")) + list(path.glob("**/*.pq"))
            csv_files = list(path.glob("**/*.csv"))
            json_files = list(path.glob("**/*.json"))
            xml_files = list(path.glob("**/*.xml"))  # ✅ NEW: Find XML files
            
            if parquet_files:
                logger.info(f"[LoadData] Found {len(parquet_files)} parquet files")
                try:
                    df = pq.read_table(file_path).to_pandas()
                except Exception as e:
                    logger.warning(f"PyArrow failed, falling back to manual concat: {e}")
                    dfs = []
                    for pf in parquet_files[:100]:
                        try:
                            temp_df = pd.read_parquet(pf)
                            dfs.append(temp_df)
                        except Exception as e2:
                            logger.warning(f"Skipped {pf}: {e2}")
                    
                    if not dfs:
                        return f"Could not load any Parquet files from {file_path}"
                    
                    df = pd.concat(dfs, ignore_index=True)
            
            elif csv_files:
                logger.info(f"[LoadData] Found {len(csv_files)} CSV files")
                dfs = []
                for cf in csv_files[:50]:
                    try:
                        temp_df = pd.read_csv(cf, encoding=encoding)
                        dfs.append(temp_df)
                    except Exception as e:
                        logger.warning(f"Skipped {cf}: {e}")
                
                if not dfs:
                    return f"Could not load any CSV files from {file_path}"
                
                df = pd.concat(dfs, ignore_index=True)
            
            elif xml_files:
                logger.info(f"[LoadData] Found {len(xml_files)} XML files")
                from data_loaders.xml_loader import XMLLoader
                
                dfs = []
                loader = XMLLoader()
                
                for xf in xml_files[:50]:  # Limit to first 50 XML files
                    try:
                        result = loader.load(xf)
                        if result.success:
                            dfs.append(result.dataframe)
                            logger.info(f"[LoadData] Loaded XML: {xf.name}")
                        else:
                            logger.warning(f"[LoadData] Failed to load {xf.name}: {result.error}")
                    except Exception as e:
                        logger.warning(f"[LoadData] Skipped {xf.name}: {e}")
                
                if not dfs:
                    return f"Could not load any XML files from {file_path}"
                
                df = pd.concat(dfs, ignore_index=True)
            
            elif json_files:
                logger.info(f"[LoadData] Found {len(json_files)} JSON files")
                dfs = []
                for jf in json_files[:50]:
                    try:
                        temp_df = pd.read_json(jf)
                        dfs.append(temp_df)
                    except Exception as e:
                        logger.warning(f"Skipped {jf}: {e}")
                
                if not dfs:
                    return f"Could not load any JSON files from {file_path}"
                
                df = pd.concat(dfs, ignore_index=True)
            
            else:
                return f"No supported files found in directory: {file_path}\nSupported: *.parquet, *.csv, *.json, *.xml"
            
            df = df.head(preview_rows * 10)
        
        except Exception as e:
            logger.error(f"[LoadData] Directory error: {e}")
            return f"Error loading directory: {e}"    
    # ============================================================
    # HANDLE SINGLE FILES (EXISTING)
    # ============================================================
    else:
        logger.info(f"[LoadData] Loading file: {path.name}")
        
        try:
            ext = path.suffix.lower()
            format_map = {
                ".csv": "csv",
                ".parquet": "parquet",
                ".pq": "parquet",
                ".xlsx": "excel",
                ".xls": "excel",
                ".json": "json",
                ".xml": "xml",  # ✅ NEW: XML support
            }
            
            detected_format = format_type or format_map.get(ext, "csv")
            
            if detected_format == "csv":
                df = pd.read_csv(file_path, encoding=encoding, nrows=preview_rows)
            elif detected_format == "parquet":
                df = pd.read_parquet(file_path).head(preview_rows)
            elif detected_format == "excel":
                df = pd.read_excel(file_path, sheet_name=sheet_name or 0, nrows=preview_rows)
            elif detected_format == "json":
                df = pd.read_json(file_path).head(preview_rows)
            elif detected_format == "xml":  # ✅ NEW: XML handler
                # Use pandas read_xml if available, otherwise use XMLLoader
                try:
                    df = pd.read_xml(file_path, xpath=None).head(preview_rows)
                except Exception as xml_err:
                    logger.warning(f"pd.read_xml failed: {xml_err}. Trying XMLLoader...")
                    from data_loaders.xml_loader import XMLLoader
                    loader = XMLLoader()
                    result = loader.load(file_path)
                    if not result.success:
                        return f"XML Error: {result.error}"
                    df = result.dataframe.head(preview_rows)
            else:
                return f"Unsupported format: {detected_format}"
        
        except Exception as e:
            logger.error(f"[LoadData] Error loading: {e}")
            return f"Error loading file: {e}"
    
    # ============================================================
    # BUILD SCHEMA (for non-SQL files)
    # ============================================================
    if not is_sql:
        schema = {
            "columns": [
                {
                    "name": col,
                    "dtype": str(df[col].dtype),
                    "sample_values": (
                        df[col]
                        .dropna()
                        .astype(str)
                        .head(3)
                        .tolist()
                    ),
                }
                for col in df.columns
            ]
        }
        
        # Update context
        if context_manager:
            ctx = context_manager.context
            ctx.setdefault("sources", {})
            ctx["sources"][source_name] = {
                "schema": schema,
                "file_path": file_path,
                "is_directory": is_directory,
                "row_count": len(df),
                "column_count": len(df.columns)
            }
            
            try:
                context_manager.save_context()
            except Exception as e:
                logger.warning(f"[ContextManager] Save failed: {e}")
        
        # Schema Gravity
        if schema_gravity:
            try:
                if baseline:
                    report = schema_gravity.register_schema(
                        schema=schema,
                        source=source_name
                    )
                else:
                    report = schema_gravity.check_drift(
                        schema=schema,
                        source=source_name
                    )
            except Exception as e:
                logger.warning(f"[SchemaGravity] Error: {e}")
        
        # Output
        if output_format == "json":
            return json.dumps(
                {
                    "file": file_path,
                    "source": source_name,
                    "baseline": baseline,
                    "is_directory": is_directory,
                    "rows": len(df),
                    "columns": list(df.columns)
                },
                indent=2
            )
        
        lines = ["## Data Loaded\n"]
        lines.append(f"**Path:** {path.name}")
        lines.append(f"**Type:** {'📁 Directory' if is_directory else '📄 File'}")
        lines.append(f"**Source:** {source_name}")
        lines.append(f"**Baseline:** {'YES' if baseline else 'NO'}")
        lines.append(f"**Rows:** {len(df):,} | **Columns:** {len(df.columns)}\n")
        
        lines.append("### Schema\n| Column | Type |\n|--------|------|")
        for col in df.columns:
            lines.append(f"| {col} | {df[col].dtype} |")
        
        return "\n".join(lines)


async def handle_profile_data(args: Dict[str, Any]) -> str:
    """Handle profile_data tool"""
    import pandas as pd
    
    file_path = resolve_path(args.get("file_path", ""))
    dataset_name = args.get("dataset_name", "dataset")
    output_format = args.get("output_format", "markdown")
    
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
    
    ext = Path(file_path).suffix.lower()
    try:
        if ext == '.csv':
            df = pd.read_csv(file_path)
        elif ext == '.parquet':
            df = pd.read_parquet(file_path)
        elif ext in ['.xlsx', '.xls']:
            df = pd.read_excel(file_path)
        else:
            return f"Unsupported format: {ext}"
    except Exception as e:
        return f"Error loading file: {e}"
    
    profile = _create_basic_profile(df)
    
    if output_format == "json":
        return json.dumps(profile, indent=2, default=str)
    
    lines = [f"## Data Profile: {dataset_name}\n"]
    lines.append(f"**Rows:** {profile.get('rows', len(df)):,}")
    lines.append(f"**Columns:** {profile.get('columns', len(df.columns))}")
    lines.append(f"**Quality Score:** {profile.get('quality_score', 100)}/100\n")
    
    if profile.get('quality_issues'):
        lines.append("### Issues\n")
        for issue in profile['quality_issues']:
            lines.append(f"- ⚠️ {issue}")
    
    return "\n".join(lines)


def _create_basic_profile(df) -> Dict:
    """Create basic data profile"""
    import pandas as pd
    
    profile = {
        "rows": len(df),
        "columns": len(df.columns),
        "memory_mb": df.memory_usage(deep=True).sum() / 1024 / 1024,
        "columns_info": {}
    }
    
    quality_issues = []
    quality_score = 100
    
    for col in df.columns:
        null_pct = float(df[col].isnull().mean() * 100)
        profile["columns_info"][col] = {
            "dtype": str(df[col].dtype),
            "null_pct": null_pct,
            "unique_count": int(df[col].nunique())
        }
        if null_pct > 0:
            quality_score -= min(null_pct / 10, 5)
            if null_pct > 50:
                quality_issues.append(f"High nulls in '{col}': {null_pct:.1f}%")
    
    profile["quality_score"] = max(0, round(quality_score, 1))
    profile["quality_issues"] = quality_issues
    
    return profile


async def handle_validate_data(args: Dict[str, Any]) -> str:
    """Handle validate_data tool"""
    import pandas as pd
    
    file_path = resolve_path(args.get("file_path", ""))
    rules = args.get("rules", [])
    preset = args.get("preset", "custom")
    output_format = args.get("output_format", "markdown")
    
    if not os.path.exists(file_path):
        return f"File not found: {file_path}"
    
    ext = Path(file_path).suffix.lower()
    try:
        if ext == '.csv':
            df = pd.read_csv(file_path)
        elif ext == '.parquet':
            df = pd.read_parquet(file_path)
        else:
            df = pd.read_excel(file_path)
    except Exception as e:
        return f"Error loading: {e}"
    
    results, passed, failed = _basic_validate(df, rules, preset)
    
    if output_format == "json":
        return json.dumps({"passed": passed, "failed": failed, "results": results}, indent=2)
    
    lines = [f"## Validation Results\n"]
    lines.append(f"**Passed:** {passed} ✅ | **Failed:** {failed} ❌\n")
    
    for r in results:
        icon = "✅" if r["status"] == "passed" else "❌"
        lines.append(f"- {icon} {r['rule']}: {r.get('reason', 'OK')}")
    
    return "\n".join(lines)


def _basic_validate(df, rules: List, preset: str):
    """Basic data validation"""
    if preset == "ecommerce" and not rules:
        rules = [
            {"type": "not_null", "column": "order_id"},
            {"type": "range", "column": "price", "params": {"min": 0}}
        ]
    
    results = []
    passed = failed = 0
    
    for rule in rules:
        col = rule.get("column")
        if col not in df.columns:
            results.append({"rule": f"{rule['type']} on {col}", "status": "skipped", "reason": "Column not found"})
            continue
        
        if rule["type"] == "not_null":
            nulls = df[col].isnull().sum()
            if nulls == 0:
                results.append({"rule": f"not_null on {col}", "status": "passed"})
                passed += 1
            else:
                results.append({"rule": f"not_null on {col}", "status": "failed", "reason": f"{nulls} nulls"})
                failed += 1
        
        elif rule["type"] == "range":
            params = rule.get("params", {})
            violations = 0
            if params.get("min") is not None:
                violations += (df[col] < params["min"]).sum()
            if violations == 0:
                results.append({"rule": f"range on {col}", "status": "passed"})
                passed += 1
            else:
                results.append({"rule": f"range on {col}", "status": "failed", "reason": f"{violations} violations"})
                failed += 1
    
    return results, passed, failed


async def handle_register_data_source(args: Dict[str, Any]) -> str:
    """Handle register_data_source tool"""
    name = args.get("name", "")
    source_type = args.get("source_type", "")
    connection_params_str = args.get("connection_params", "{}")
    description = args.get("description", "")
    tags_str = args.get("tags", "")
    
    if not DYNAMIC_SOURCE_AVAILABLE or not source_registry:
        return "Dynamic source registration not available."
    
    try:
        connection_params = json.loads(connection_params_str)
    except json.JSONDecodeError as e:
        return f"Invalid JSON: {e}"
    
    if "path" in connection_params:
        connection_params["path"] = resolve_path(connection_params["path"])
    if "base_path" in connection_params:
        connection_params["base_path"] = resolve_path(connection_params["base_path"])
    
    tags = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []
    
    result = source_registry.register(
        name=name,
        source_type=source_type,
        connection_params=connection_params,
        description=description,
        tags=tags
    )
    
    if result["success"]:
        return f"✅ Source '{name}' registered successfully!"
    else:
        return f"❌ Registration failed: {result.get('error', 'Unknown error')}"


async def handle_list_data_sources(args: Dict[str, Any]) -> str:
    """Handle list_data_sources tool"""
    source_type_filter = args.get("source_type", "")
    tags_str = args.get("tags", "")
    show_details = args.get("show_details", False)
    
    if not DYNAMIC_SOURCE_AVAILABLE or not source_registry:
        return "Source registry not available."
    
    type_filter = source_type_filter if source_type_filter else None
    tag_list = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else None
    
    sources = source_registry.list_sources(source_type=type_filter, tags=tag_list)
    
    if not sources:
        return "No data sources found."
    
    lines = [f"## Registered Data Sources ({len(sources)})\n"]
    
    for src in sources:
        icon = {'connected': '🟢', 'registered': '🟡', 'error': '🔴'}.get(src['status'], '⚪')
        lines.append(f"### {icon} {src['name']}")
        lines.append(f"- **Type:** {src['type']} | **Status:** {src['status']}")
        if src.get('tags'):
            lines.append(f"- **Tags:** {', '.join(src['tags'])}")
        lines.append("")
    
    return "\n".join(lines)


# ============================================================================
# NEW VISUALIZATION TOOL HANDLERS (v2.5)
# ============================================================================

async def handle_suggest_visualization(args: Dict[str, Any]) -> str:
    """Handle suggest_visualization tool"""
    import pandas as pd
    
    data_source = args.get("data_source", "")
    columns_str = args.get("columns", "")
    purpose = args.get("purpose")
    max_suggestions = args.get("max_suggestions", 5)
    output_format = args.get("output_format", "markdown")
    
    if not data_source:
        return "Error: data_source is required"
    
    if not VISUALIZATION_AVAILABLE:
        return "Error: Visualization module not available. Please ensure src/visualization/ folder exists."
    
    # Load data
    df = None
    
    # Try different paths
    possible_paths = [
        Path(data_source),
        Path(resolve_path(data_source)),
        PROJECT_ROOT / "data" / data_source,
        PROJECT_ROOT / "data" / "Brazilian_E-Commerce_Public_Dataset" / data_source,
    ]
    
    for p in possible_paths:
        if p.exists():
            try:
                if str(p).endswith('.csv'):
                    df = pd.read_csv(p, nrows=10000)
                elif str(p).endswith('.parquet'):
                    df = pd.read_parquet(p)
                    if len(df) > 10000:
                        df = df.head(10000)
                elif str(p).endswith('.xlsx') or str(p).endswith('.xls'):
                    df = pd.read_excel(p, nrows=10000)
                break
            except Exception as e:
                logger.warning(f"Failed to load {p}: {e}")
    
    if df is None:
        return f"Error: Could not load data from '{data_source}'. Tried paths: {[str(p) for p in possible_paths]}"
    
    # Parse columns
    columns = None
    if columns_str:
        columns = [c.strip() for c in columns_str.split(",") if c.strip()]
        invalid = [c for c in columns if c not in df.columns]
        if invalid:
            return f"Error: Columns not found: {invalid}. Available: {list(df.columns)[:10]}"
    
    # Get suggestions
    suggestions = chart_suggester.suggest(df, columns, max_suggestions, purpose)
    
    if not suggestions:
        return f"No visualization suggestions available.\n\n**Columns:** {list(df.columns)}"
    
    # Format output
    if output_format == "json":
        return json.dumps({
            "suggestions": [s.to_dict() for s in suggestions],
            "columns": list(df.columns),
            "row_count": len(df)
        }, indent=2)
    
    # Markdown format
    lines = ["## Visualization Suggestions\n"]
    lines.append(f"**Data:** {len(df):,} rows, {len(df.columns)} columns")
    if columns:
        lines.append(f"**Analyzed:** {', '.join(columns)}")
    if purpose:
        lines.append(f"**Purpose:** {purpose}")
    lines.append("")
    
    for i, s in enumerate(suggestions, 1):
        confidence_bar = "█" * int(s.confidence * 10) + "░" * (10 - int(s.confidence * 10))
        
        lines.append(f"### {i}. {s.chart_type.value.replace('_', ' ').title()} Chart")
        lines.append(f"**Confidence:** {confidence_bar} {s.confidence:.0%}")
        lines.append(f"**Reason:** {s.reason}")
        
        mapping = []
        if s.x_column:
            mapping.append(f"X: `{s.x_column}`")
        if s.y_column:
            mapping.append(f"Y: `{s.y_column}`")
        if s.color_column:
            mapping.append(f"Color: `{s.color_column}`")
        
        if mapping:
            lines.append(f"**Columns:** {', '.join(mapping)}")
        
        if s.recommended_title:
            lines.append(f"**Title:** \"{s.recommended_title}\"")
        lines.append("")
    
    lines.append("---")
    lines.append("**Next:** Use `generate_chart_code` with your preferred suggestion.")
    
    return "\n".join(lines)


async def handle_generate_chart_code(args: Dict[str, Any]) -> str:
    """Handle generate_chart_code tool"""
    
    chart_type = args.get("chart_type", "bar")
    data_source = args.get("data_source", "")
    x = args.get("x", "")
    y = args.get("y", "")
    color = args.get("color")
    title = args.get("title", "")
    x_label = args.get("x_label", "")
    y_label = args.get("y_label", "")
    aggregation = args.get("aggregation", "sum")
    top_n = args.get("top_n", 10)
    sort_ascending = args.get("sort_ascending", False)
    save_path = args.get("save_path")
    backend = args.get("backend", "matplotlib")
    figsize_width = args.get("figsize_width", 12)
    figsize_height = args.get("figsize_height", 6)
    palette = args.get("palette", "viridis")
    output_format = args.get("output_format", "markdown")
    
    if not VISUALIZATION_AVAILABLE:
        return "Error: Visualization module not available. Please ensure src/visualization/ folder exists."
    
    if not chart_type or not data_source or not x:
        return "Error: chart_type, data_source, and x are required"
    
    if not y and chart_type not in ["histogram"]:
        return "Error: y is required for this chart type"
    
    try:
        # Create config
        config = ChartConfig(
            chart_type=chart_type,
            x_column=x,
            y_column=y,
            color_column=color,
            title=title or f"{y} by {x}",
            x_label=x_label or x,
            y_label=y_label or y,
            figsize=(figsize_width, figsize_height),
            palette=palette,
            save_path=save_path,
            aggregation=aggregation,
            top_n=top_n,
            ascending=sort_ascending
        )
        
        # Select backend
        plot_backend = PlotBackend.PLOTLY if backend == "plotly" else PlotBackend.MATPLOTLIB
        
        # Resolve data source path
        resolved_source = resolve_path(data_source)
        
        # Generate code
        code = viz_code_generator.generate(config, resolved_source, plot_backend)
        
        # Format output
        if output_format == "code":
            return code
        
        if output_format == "json":
            return json.dumps({
                "code": code,
                "config": {
                    "chart_type": chart_type,
                    "data_source": data_source,
                    "x": x,
                    "y": y,
                    "color": color,
                    "backend": backend
                }
            }, indent=2)
        
        # Markdown format
        lines = [
            f"## Generated {chart_type.replace('_', ' ').title()} Chart Code\n",
            f"**Data:** `{data_source}`",
            f"**Chart:** {chart_type} | **Backend:** {backend}",
            f"**Columns:** X=`{x}`, Y=`{y}`" + (f", Color=`{color}`" if color else ""),
            "",
            "### Python Code",
            "```python",
            code,
            "```",
            "",
            "### Usage",
            "Copy and run in Jupyter notebook or Python script.",
            f"**Required:** `pip install pandas {backend}`"
        ]
        
        if save_path:
            lines.append(f"\n**Output:** Chart will be saved to `{save_path}`")
        
        return "\n".join(lines)
        
    except Exception as e:
        logger.error(f"Error in generate_chart_code: {e}")
        return f"Error generating code: {str(e)}"


# ============================================================================
# SERVER STARTUP
# ============================================================================

async def main():
    """Main entry point"""
    initialize_components()
    
    features = {
            "Context Manager": CONTEXT_MANAGER_AVAILABLE,
            "Code Generator": CODE_GENERATOR_AVAILABLE,
            "Multi Source": MULTI_SOURCE_AVAILABLE,
            "Schema Monitor": SCHEMA_MONITOR_AVAILABLE,
            "AWAM (Analytical Memory)": awam_engine is not None,
            "Schema Gravity": schema_gravity is not None,
            "Data Loaders": DATA_LOADERS_AVAILABLE,
            "Data Quality": DATA_QUALITY_AVAILABLE,
            "Sequential Thinking": SEQUENTIAL_THINKING_AVAILABLE,
            "Visualization": VISUALIZATION_AVAILABLE,
            "Store Analysis Memory": STORE_ANALYSIS_AVAILABLE
        }

    enabled_count = sum(1 for v in features.values() if v)
    
    logger.info("=" * 60)
    logger.info("MCP Analytics Server v2.5 Ready")
    logger.info(f"Tools: 14")
    logger.info(f"Features Enabled: {enabled_count}/{len(features)}")
    for name, enabled in features.items():
        status = "[OK]" if enabled else "[--]"
        logger.info(f"  {status} {name}")
    logger.info("=" * 60)
    
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(main())