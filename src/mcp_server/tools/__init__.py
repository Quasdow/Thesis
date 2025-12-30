"""
MCP Server Tools Package (v2 - Conservative)
============================================

Design principles:
- Explicit exports only
- No side-effect imports
- No cross-tool dependencies
- Server owns all shared state (AWAM, SchemaGravity, etc.)
"""
from .store_analysis_memory import (
    handle_store_analysis_memory,
    format_store_result,
    validate_store_parameters
)

# ---------------------------------------------------------------------------
# recall_similar_analysis
# ---------------------------------------------------------------------------

from .recall_similar_analysis import (
    recall_similar_analysis_impl,
)

# ---------------------------------------------------------------------------
# check_schema_drift
# ---------------------------------------------------------------------------

from .check_schema_drift import (
    check_schema_drift_impl,
)

# ---------------------------------------------------------------------------
# query_multi_source
# ---------------------------------------------------------------------------

from .query_multi_source import (
    query_multi_source_impl,
    validate_query_parameters as validate_query_multi_source_parameters,
)

# ---------------------------------------------------------------------------
# get_context_summary
# ---------------------------------------------------------------------------

from .get_context_summary import (
    get_context_summary_impl,
)

# ---------------------------------------------------------------------------
# query_database
# ---------------------------------------------------------------------------

from .query_database import (
    validate_query_database_parameters,
    format_query_result,
    attach_intelligence_metadata,
)

# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

__all__ = [
    'handle_store_analysis_memory',
    'format_store_result',
    'validate_store_parameters',

    # recall_similar_analysis
    "recall_similar_analysis_impl",

    # check_schema_drift
    "check_schema_drift_impl",

    # query_multi_source
    "query_multi_source_impl",
    "validate_query_multi_source_parameters",

    # get_context_summary
    "get_context_summary_impl",

    # query_database
    "validate_query_database_parameters",
    "format_query_result",
    "attach_intelligence_metadata",
]
