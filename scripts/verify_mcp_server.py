"""
Quick Verification Script for MCP Analytics Server
===================================================
Run this script BEFORE connecting to Claude Desktop to verify all components work.

Usage:
    cd D:\Projects\mcp
    .venv\Scripts\activate
    python scripts/verify_mcp_server.py
"""

import sys
import time
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

def print_header(text):
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}")

def print_result(name, success, details=""):
    status = "✅" if success else "❌"
    print(f"  {status} {name}")
    if details:
        print(f"     → {details}")

def main():
    print_header("MCP ANALYTICS SERVER - VERIFICATION")
    print(f"Project root: {project_root}")
    
    all_passed = True
    
    # =========================================================================
    # 1. Check Core Imports
    # =========================================================================
    print_header("1. CORE IMPORTS")
    
    try:
        from src.mcp_server.core.context_manager import ContextManager
        from src.mcp_server.core.config import ServerConfig
        print_result("Core modules", True)
    except ImportError as e:
        print_result("Core modules", False, str(e))
        all_passed = False
    
    try:
        from src.mcp_server.services.multi_source import MultiSourceCoordinator
        from src.mcp_server.services.schema_monitor import SchemaMonitor
        from src.mcp_server.services.code_generator import CodeGenerator
        print_result("Service modules", True)
    except ImportError as e:
        print_result("Service modules", False, str(e))
        all_passed = False
    
    try:
        from src.mcp_server.sequential_thinking.planner import AnalysisPlanner
        from src.mcp_server.sequential_thinking.executor import StepExecutor
        print_result("Intelligence modules", True)
    except ImportError as e:
        print_result("Intelligence modules", False, str(e))
        all_passed = False
    
    try:
        from src.mcp_server.memory.knowledge_graph import AnalysisMemory
        from src.mcp_server.memory.similarity_search import SimilaritySearcher
        print_result("Memory modules", True)
    except ImportError as e:
        print_result("Memory modules", False, str(e))
        all_passed = False
    
    try:
        from mcp.server import Server
        from mcp.types import Tool, TextContent
        print_result("MCP SDK", True)
    except ImportError as e:
        print_result("MCP SDK", False, "Run: pip install mcp")
        all_passed = False
        return False
    
    # =========================================================================
    # 2. Check Artifacts
    # =========================================================================
    print_header("2. REQUIRED ARTIFACTS")
    
    artifacts_manual = project_root / "data" / "artifacts" / "manual"
    
    required_files = [
        "schema_snapshots_olist.json",
        "schema_snapshot_retail.json",
        "data_provenance.json"
    ]
    
    for f in required_files:
        exists = (artifacts_manual / f).exists()
        print_result(f, exists, str(artifacts_manual / f) if not exists else "")
        if not exists:
            all_passed = False
    
    # =========================================================================
    # 3. Initialize Components
    # =========================================================================
    print_header("3. COMPONENT INITIALIZATION")
    
    try:
        config = ServerConfig(project_root=str(project_root))
        print_result("ServerConfig", True)
    except Exception as e:
        print_result("ServerConfig", False, str(e))
        all_passed = False
    
    try:
        context_manager = ContextManager(project_root=str(project_root))
        print_result("ContextManager", True)
    except Exception as e:
        print_result("ContextManager", False, str(e))
        all_passed = False
    
    try:
        multi_source = MultiSourceCoordinator(project_root=str(project_root))
        print_result("MultiSourceCoordinator", True)
    except Exception as e:
        print_result("MultiSourceCoordinator", False, str(e))
        all_passed = False
    
    try:
        schema_monitor = SchemaMonitor(
            context_manager=context_manager,
            project_root=str(project_root)
        )
        print_result("SchemaMonitor", True)
    except Exception as e:
        print_result("SchemaMonitor", False, str(e))
        all_passed = False
    
    try:
        code_generator = CodeGenerator(
            context_manager=context_manager,
            project_root=str(project_root)
        )
        print_result("CodeGenerator", True, f"{len(code_generator.templates)} templates")
    except Exception as e:
        print_result("CodeGenerator", False, str(e))
        all_passed = False
    
    try:
        planner = AnalysisPlanner(plans_dir=config.paths.plans_dir)
        print_result("AnalysisPlanner", True)
    except Exception as e:
        print_result("AnalysisPlanner", False, str(e))
        all_passed = False
    
    try:
        memory = AnalysisMemory(db_path=config.paths.memory_db)
        stats = memory.get_stats()
        print_result("AnalysisMemory", True, f"{stats['total_analyses']} stored analyses")
    except Exception as e:
        print_result("AnalysisMemory", False, str(e))
        all_passed = False
    
    # =========================================================================
    # 4. Quick Function Tests
    # =========================================================================
    print_header("4. FUNCTION TESTS")
    
    # Test context loading
    try:
        start = time.time()
        context_manager.load_from_artifacts()
        load_time = time.time() - start
        print_result("Context load", True, f"{load_time:.3f}s")
    except Exception as e:
        print_result("Context load", False, str(e))
        all_passed = False
    
    # Test context retrieval
    try:
        start = time.time()
        summary = context_manager.get_summary()
        retrieval_time = time.time() - start
        datasets = summary.get('metadata', {}).get('total_datasets', 0)
        print_result("Context retrieval", True, f"{retrieval_time:.4f}s, {datasets} datasets")
    except Exception as e:
        print_result("Context retrieval", False, str(e))
        all_passed = False
    
    # Test code generation
    try:
        start = time.time()
        result = code_generator.generate_code(
            template_name="revenue_by_category",
            parameters={"top_n": 10}
        )
        gen_time = time.time() - start
        code_lines = len(result.get("generated_code", "").split("\n"))
        print_result("Code generation", True, f"{gen_time:.4f}s, {code_lines} lines")
    except Exception as e:
        print_result("Code generation", False, str(e))
        all_passed = False
    
    # Test plan creation
    try:
        start = time.time()
        plan = planner.create_plan(
            query="Compare Q1 vs Q2 revenue",
            available_sources=["olist"]
        )
        plan_time = time.time() - start
        print_result("Plan creation", True, f"{plan_time:.4f}s, {len(plan.steps)} steps")
    except Exception as e:
        print_result("Plan creation", False, str(e))
        all_passed = False
    
    # Test schema drift check
    try:
        start = time.time()
        report = schema_monitor.detect_drift(sources=["olist"])
        drift_time = time.time() - start
        status = report.get("status", "UNKNOWN")
        print_result("Schema drift check", True, f"{drift_time:.4f}s, status={status}")
    except Exception as e:
        print_result("Schema drift check", False, str(e))
        all_passed = False
    
    # =========================================================================
    # 5. Summary
    # =========================================================================
    print_header("VERIFICATION SUMMARY")
    
    if all_passed:
        print("""
  ✅ ALL TESTS PASSED!
  
  You can now:
  1. Configure Claude Desktop with claude_desktop_config.json
  2. Restart Claude Desktop
  3. Start using the 7 MCP tools
  
  Quick test in Claude Desktop:
    "What MCP tools are available?"
""")
    else:
        print("""
  ❌ SOME TESTS FAILED!
  
  Please fix the issues above before connecting to Claude Desktop.
  
  Common fixes:
  1. Run manual_analytics.ipynb to create artifacts
  2. Install MCP SDK: pip install mcp
  3. Start PostgreSQL if using Tool 2
""")
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)