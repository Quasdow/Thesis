"""
Test Script: Holographic Integration Verification
=================================================

Run this script to verify that the holographic integration is working correctly.

Usage:
    python scripts/test_holographic_integration.py
    
    OR from project root:
    python -m scripts.test_holographic_integration

Expected output:
    All tests should pass with green checkmarks.
"""

import sys
import os
from pathlib import Path

# Determine project root (go up from scripts/ to project root)
script_path = Path(__file__).resolve()
# Handle both scripts/ and tests/ locations
if script_path.parent.name in ("scripts", "tests"):
    project_root = script_path.parent.parent
else:
    project_root = script_path.parent

# Add project root to path for imports
sys.path.insert(0, str(project_root))

print(f"Project root: {project_root}")
print(f"Python path: {sys.path[0]}")

# Test results
results = []

def test_passed(name: str, details: str = ""):
    """Record passed test."""
    results.append(("✅", name, details))
    print(f"✅ PASS: {name}")
    if details:
        print(f"         {details}")

def test_failed(name: str, error: str):
    """Record failed test."""
    results.append(("❌", name, error))
    print(f"❌ FAIL: {name}")
    print(f"         Error: {error}")

def test_skipped(name: str, reason: str):
    """Record skipped test."""
    results.append(("⏭️", name, reason))
    print(f"⏭️ SKIP: {name}")
    print(f"         Reason: {reason}")


# ============================================================================
# Test 1: Holographic Module Import
# ============================================================================
print("\n" + "=" * 60)
print("TEST 1: Holographic Module Import")
print("=" * 60)

HOLOGRAPHIC_AVAILABLE = False
AnalysisMemory = None
SchemaGravity = None
QueryParser = None
create_encoder = None

# Try different import paths
try:
    # Try mcp_server.holographic first (if installed as package)
    from mcp_server.holographic import (
        AnalysisMemory,
        SchemaGravity,
        QueryParser,
        create_encoder
    )
    test_passed("Holographic module imports (mcp_server.holographic)", "All core classes imported")
    HOLOGRAPHIC_AVAILABLE = True
except ImportError as e1:
    try:
        # Try src.mcp_server.holographic (development path)
        from src.mcp_server.holographic import (
            AnalysisMemory,
            SchemaGravity,
            QueryParser,
            create_encoder
        )
        test_passed("Holographic module imports (src.mcp_server.holographic)", "All core classes imported")
        HOLOGRAPHIC_AVAILABLE = True
    except ImportError as e2:
        test_failed("Holographic module imports", f"Path 1: {e1} | Path 2: {e2}")


# ============================================================================
# Test 2: Encoder Creation
# ============================================================================
print("\n" + "=" * 60)
print("TEST 2: Encoder Creation")
print("=" * 60)

if HOLOGRAPHIC_AVAILABLE:
    try:
        # Test hash encoder (always works)
        encoder = create_encoder("hash")
        assert encoder.dimension == 384, f"Expected 384, got {encoder.dimension}"
        assert encoder.encoder_type == "hash"
        test_passed("Hash encoder creation", f"dim={encoder.dimension}, type={encoder.encoder_type}")
        
        # Test encoding
        vec = encoder.encode("test query")
        assert len(vec) == 384, f"Expected 384-dim vector, got {len(vec)}"
        test_passed("Hash encoder encoding", f"vector shape: {vec.shape}")
        
        # Test similarity
        vec1 = encoder.encode("revenue by category")
        vec2 = encoder.encode("sales by product type")
        sim = encoder.similarity(vec1, vec2)
        assert 0 <= sim <= 1, f"Similarity should be 0-1, got {sim}"
        test_passed("Hash encoder similarity", f"similarity: {sim:.3f}")
        
    except Exception as e:
        test_failed("Encoder tests", str(e))
else:
    test_skipped("Encoder tests", "Holographic module not available")


# ============================================================================
# Test 3: Analysis Memory
# ============================================================================
print("\n" + "=" * 60)
print("TEST 3: Analysis Memory")
print("=" * 60)

if HOLOGRAPHIC_AVAILABLE:
    try:
        import tempfile
        
        with tempfile.TemporaryDirectory() as tmpdir:
            memory = AnalysisMemory(storage_path=tmpdir)
            
            # Test add
            record_id = memory.add(
                query="Show revenue by category",
                code="df.groupby('category')['revenue'].sum()",
                sources=["olist_orders"],
                analysis_type="revenue_by_category"
            )
            assert record_id is not None
            test_passed("Analysis memory add", f"record_id: {record_id}")
            
            # Test recall
            results_list = memory.recall("sales by product type", top_k=5)
            assert len(results_list) > 0, "Should find at least one match"
            test_passed("Analysis memory recall", f"found {len(results_list)} matches")
            
            # Test statistics
            stats = memory.get_statistics()
            assert stats["total"] == 1
            test_passed("Analysis memory stats", f"total: {stats['total']}")
            
    except Exception as e:
        test_failed("Analysis memory tests", str(e))
else:
    test_skipped("Analysis memory tests", "Holographic module not available")


# ============================================================================
# Test 4: Schema Gravity
# ============================================================================
print("\n" + "=" * 60)
print("TEST 4: Schema Gravity")
print("=" * 60)

if HOLOGRAPHIC_AVAILABLE:
    try:
        import tempfile
        
        with tempfile.TemporaryDirectory() as tmpdir:
            gravity = SchemaGravity(storage_path=tmpdir)
            
            # Test register schema
            schema = {
                "columns": [
                    {"name": "order_id", "dtype": "string"},
                    {"name": "customer_id", "dtype": "string"},
                    {"name": "amount", "dtype": "float"}
                ]
            }
            report = gravity.register_schema(schema, "orders")
            test_passed("Schema gravity register", f"registered {len(schema['columns'])} columns")
            
            # Test find similar columns
            matches = gravity.find_similar_columns("customer identifier", top_k=3)
            assert len(matches) > 0, "Should find matches"
            test_passed("Schema gravity find similar", f"found {len(matches)} matches")
            
            # Test statistics
            stats = gravity.get_statistics()
            assert stats["total_columns"] == 3
            test_passed("Schema gravity stats", f"total columns: {stats['total_columns']}")
            
    except Exception as e:
        test_failed("Schema gravity tests", str(e))
else:
    test_skipped("Schema gravity tests", "Holographic module not available")


# ============================================================================
# Test 5: Query Parser
# ============================================================================
print("\n" + "=" * 60)
print("TEST 5: Query Parser")
print("=" * 60)

if HOLOGRAPHIC_AVAILABLE:
    try:
        parser = QueryParser()
        
        # Test parse
        result = parser.parse("Show monthly revenue by category")
        assert result.action == "show"
        test_passed("Query parser action", f"action: {result.action}")
        
        assert len(result.metrics) > 0, "Should extract metrics"
        test_passed("Query parser metrics", f"metrics: {[m.text for m in result.metrics]}")
        
        assert len(result.dimensions) > 0, "Should extract dimensions"
        test_passed("Query parser dimensions", f"dimensions: {[d.text for d in result.dimensions]}")
        
        assert result.time_period is not None, "Should extract time period"
        test_passed("Query parser time", f"time: {result.time_period.text}")
        
        assert result.suggested_chart == "line", "Should suggest line chart for time series"
        test_passed("Query parser chart", f"suggested: {result.suggested_chart}")
        
    except Exception as e:
        test_failed("Query parser tests", str(e))
else:
    test_skipped("Query parser tests", "Holographic module not available")


# ============================================================================
# Test 6: Tool Integration
# ============================================================================
print("\n" + "=" * 60)
print("TEST 6: Tool Integration")
print("=" * 60)

TOOLS_AVAILABLE = False
GRAVITY_AVAILABLE = False
TOOL_HOLO = False

try:
    # Try mcp_server.tools path first
    from mcp_server.tools.check_schema_drift import (
        GRAVITY_AVAILABLE,
        format_drift_report
    )
    from mcp_server.tools.recall_similar_analysis import (
        HOLOGRAPHIC_AVAILABLE as TOOL_HOLO,
        format_recall_result
    )
    test_passed("Tool integration imports (mcp_server.tools)", f"GRAVITY: {GRAVITY_AVAILABLE}, HOLO: {TOOL_HOLO}")
    TOOLS_AVAILABLE = True
except ImportError as e1:
    try:
        # Try src.mcp_server.tools path
        from src.mcp_server.tools.check_schema_drift import (
            GRAVITY_AVAILABLE,
            format_drift_report
        )
        from src.mcp_server.tools.recall_similar_analysis import (
            HOLOGRAPHIC_AVAILABLE as TOOL_HOLO,
            format_recall_result
        )
        test_passed("Tool integration imports (src.mcp_server.tools)", f"GRAVITY: {GRAVITY_AVAILABLE}, HOLO: {TOOL_HOLO}")
        TOOLS_AVAILABLE = True
    except ImportError as e2:
        test_failed("Tool integration imports", f"Path 1: {e1} | Path 2: {e2}")


# ============================================================================
# Test 7: Server File Exists
# ============================================================================
print("\n" + "=" * 60)
print("TEST 7: Server File Check")
print("=" * 60)

try:
    # Check various possible server locations
    possible_paths = [
        project_root / "src" / "mcp_server" / "server.py",
        project_root / "mcp_server" / "server.py",
    ]
    
    server_found = False
    for server_path in possible_paths:
        if server_path.exists():
            test_passed("Server file exists", str(server_path))
            server_found = True
            
            # Check for holographic imports in server
            content = server_path.read_text()
            if "holographic" in content.lower():
                test_passed("Server has holographic integration", "Found 'holographic' in server.py")
            else:
                test_skipped("Server holographic integration", "No 'holographic' found in server.py")
            break
    
    if not server_found:
        test_failed("Server file exists", f"Not found in: {[str(p) for p in possible_paths]}")
        
except Exception as e:
    test_failed("Server file check", str(e))


# ============================================================================
# Test 8: Semantic Encoder (Optional)
# ============================================================================
print("\n" + "=" * 60)
print("TEST 8: Semantic Encoder (Optional)")
print("=" * 60)

if HOLOGRAPHIC_AVAILABLE:
    try:
        encoder = create_encoder("semantic")
        if encoder.encoder_type == "semantic":
            test_passed("Semantic encoder available", "sentence-transformers installed")
            
            # Test semantic similarity
            vec1 = encoder.encode("revenue by category")
            vec2 = encoder.encode("sales by product type")
            sim = encoder.similarity(vec1, vec2)
            test_passed("Semantic similarity", f"'revenue by category' vs 'sales by product type': {sim:.3f}")
        else:
            test_skipped("Semantic encoder", f"Fallback to {encoder.encoder_type} (install sentence-transformers for semantic)")
    except Exception as e:
        test_skipped("Semantic encoder", f"Not available: {e}")
else:
    test_skipped("Semantic encoder", "Holographic module not available")


# ============================================================================
# Summary
# ============================================================================
print("\n" + "=" * 60)
print("TEST SUMMARY")
print("=" * 60)

passed = sum(1 for r in results if r[0] == "✅")
failed = sum(1 for r in results if r[0] == "❌")
skipped = sum(1 for r in results if r[0] == "⏭️")

print(f"\n✅ Passed:  {passed}")
print(f"❌ Failed:  {failed}")
print(f"⏭️ Skipped: {skipped}")
print(f"📊 Total:   {len(results)}")

if failed == 0:
    if skipped > 0:
        print("\n🎉 Core tests passed! Some optional features skipped.")
    else:
        print("\n🎉 All tests passed! Holographic integration is ready.")
else:
    print(f"\n⚠️ {failed} test(s) failed. Please check the errors above.")
    print("\nTroubleshooting:")
    print("  1. Make sure holographic/ folder is in src/mcp_server/")
    print("  2. Check that tools/check_schema_drift.py and tools/recall_similar_analysis.py are updated")
    print("  3. Run from project root: python scripts/test_holographic_integration.py")

# Exit with appropriate code
sys.exit(0 if failed == 0 else 1)