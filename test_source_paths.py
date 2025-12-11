"""
Test Script: Verify Dynamic Source Registration and Path Resolution
===================================================================
Run this from your project root: python test_source_paths.py

This script will:
1. Check if files exist at expected paths
2. Test path resolution logic
3. Verify data source connectivity
"""

import os
import sys
from pathlib import Path

def main():
    print("=" * 70)
    print("MCP Analytics - Source Path Verification")
    print("=" * 70)
    print()
    
    # Detect project root
    project_root = Path.cwd()
    print(f"Current Directory: {project_root}")
    print()
    
    # Check data directory
    data_dir = project_root / "data"
    print(f"Data Directory: {data_dir}")
    print(f"  Exists: {data_dir.exists()}")
    print()
    
    # Check Olist dataset
    olist_dir = data_dir / "Brazilian_E-Commerce_Public_Dataset"
    print(f"Olist Directory: {olist_dir}")
    print(f"  Exists: {olist_dir.exists()}")
    
    if olist_dir.exists():
        csv_files = list(olist_dir.glob("*.csv"))
        print(f"  CSV Files Found: {len(csv_files)}")
        for f in csv_files[:5]:
            print(f"    - {f.name}")
        if len(csv_files) > 5:
            print(f"    ... and {len(csv_files) - 5} more")
    print()
    
    # Check specific files
    expected_files = [
        "data/Brazilian_E-Commerce_Public_Dataset/olist_orders_dataset.csv",
        "data/Brazilian_E-Commerce_Public_Dataset/olist_order_items_dataset.csv",
        "data/Brazilian_E-Commerce_Public_Dataset/olist_products_dataset.csv",
        "data/Brazilian_E-Commerce_Public_Dataset/product_category_name_translation.csv",
        "data/2022_USDomestic_Flights_Parquet_Dataset/flight_parquet",
    ]
    
    print("Expected Files Check:")
    for rel_path in expected_files:
        abs_path = project_root / rel_path
        exists = abs_path.exists()
        status = "✓" if exists else "✗"
        print(f"  {status} {rel_path}")
        if not exists:
            print(f"      Full path: {abs_path}")
    print()
    
    # Check source_connectors.py version
    print("Source Connectors Check:")
    connectors_path = project_root / "src" / "source_connectors.py"
    if connectors_path.exists():
        with open(connectors_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for resolve_path function
        if 'def resolve_path' in content:
            print("  ✓ source_connectors.py has resolve_path function (FIXED version)")
        else:
            print("  ✗ source_connectors.py missing resolve_path function (OLD version)")
            print("    → Please copy source_connectors_fixed.py to src/source_connectors.py")
        
        # Check version
        if 'Version: 2.4.1' in content:
            print("  ✓ Version 2.4.1 (latest)")
        else:
            print("  ? Version unknown or older")
    else:
        print(f"  ✗ Not found: {connectors_path}")
    print()
    
    # Check multi_source_enhanced.py version
    print("Multi Source Enhanced Check:")
    mse_path = project_root / "src" / "multi_source_enhanced.py"
    if mse_path.exists():
        with open(mse_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Check for fixed version features
        if '_query_csv_revenue' in content:
            print("  ✓ multi_source_enhanced.py has _query_csv_revenue (FIXED version)")
        else:
            print("  ✗ multi_source_enhanced.py missing _query_csv_revenue (OLD version)")
            print("    → Please copy multi_source_enhanced_fixed.py to src/multi_source_enhanced.py")
        
        if 'Version: 2.4.1' in content:
            print("  ✓ Version 2.4.1 (latest)")
        else:
            print("  ? Version unknown or older")
    else:
        print(f"  ✗ Not found: {mse_path}")
    print()
    
    # Check source_registry.json
    print("Source Registry Check:")
    registry_path = project_root / "data" / "artifacts" / "mcp" / "source_registry.json"
    if registry_path.exists():
        import json
        with open(registry_path, 'r', encoding='utf-8') as f:
            registry = json.load(f)
        
        sources = registry.get('sources', {})
        print(f"  Registered Sources: {len(sources)}")
        for name, info in list(sources.items())[:5]:
            source_type = info.get('config', {}).get('source_type', 'unknown')
            status = info.get('status', 'unknown')
            print(f"    - {name}: {source_type} ({status})")
        
        # Check olist source paths
        if 'olist' in sources:
            olist_config = sources['olist'].get('config', {}).get('connection_params', {})
            base_path = olist_config.get('base_path', '')
            print(f"\n  Olist base_path in registry: {base_path}")
            
            # Check if path is absolute or relative
            if os.path.isabs(base_path):
                print(f"    Path type: Absolute")
                print(f"    Exists: {os.path.exists(base_path)}")
            else:
                print(f"    Path type: Relative")
                abs_path = project_root / base_path
                print(f"    Resolved to: {abs_path}")
                print(f"    Exists: {abs_path.exists()}")
    else:
        print(f"  ✗ Not found: {registry_path}")
    print()
    
    # Test actual loading
    print("=" * 70)
    print("Attempting to Load Data...")
    print("=" * 70)
    print()
    
    try:
        import pandas as pd
        
        # Try to load olist orders
        orders_path = project_root / "data" / "Brazilian_E-Commerce_Public_Dataset" / "olist_orders_dataset.csv"
        if orders_path.exists():
            df = pd.read_csv(orders_path, nrows=5)
            print(f"✓ Successfully loaded olist_orders_dataset.csv")
            print(f"  Columns: {list(df.columns)}")
            print(f"  Sample row count: {len(df)}")
        else:
            print(f"✗ Cannot load orders - file not found: {orders_path}")
        
        # Try to load order items
        items_path = project_root / "data" / "Brazilian_E-Commerce_Public_Dataset" / "olist_order_items_dataset.csv"
        if items_path.exists():
            df = pd.read_csv(items_path, nrows=5)
            print(f"✓ Successfully loaded olist_order_items_dataset.csv")
            print(f"  Columns: {list(df.columns)}")
            
            # Check for revenue-related columns
            revenue_cols = [c for c in df.columns if any(x in c.lower() for x in ['price', 'value', 'amount'])]
            print(f"  Revenue columns: {revenue_cols}")
        else:
            print(f"✗ Cannot load order items - file not found: {items_path}")
            
    except Exception as e:
        print(f"✗ Error loading data: {e}")
    
    print()
    print("=" * 70)
    print("Summary")
    print("=" * 70)
    
    issues = []
    
    if not olist_dir.exists():
        issues.append("Olist dataset directory not found")
    
    if connectors_path.exists():
        with open(connectors_path, 'r') as f:
            if 'def resolve_path' not in f.read():
                issues.append("source_connectors.py needs to be updated to fixed version")
    else:
        issues.append("source_connectors.py not found")
    
    if mse_path.exists():
        with open(mse_path, 'r') as f:
            if '_query_csv_revenue' not in f.read():
                issues.append("multi_source_enhanced.py needs to be updated to fixed version")
    else:
        issues.append("multi_source_enhanced.py not found")
    
    if issues:
        print("\n⚠️ Issues Found:")
        for issue in issues:
            print(f"  - {issue}")
        print("\n📋 To Fix:")
        print("  1. Copy source_connectors_fixed.py → src/source_connectors.py")
        print("  2. Copy multi_source_enhanced_fixed.py → src/multi_source_enhanced.py")
        print("  3. Delete __pycache__ folders")
        print("  4. Restart server")
    else:
        print("\n✓ All checks passed!")
    
    print()


if __name__ == "__main__":
    main()