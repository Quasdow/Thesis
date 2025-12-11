"""
Verify Data Loaders
===================
Script to test all data format loaders.

Run: python scripts/verify_data_loaders.py
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))

import json
import pandas as pd
from datetime import datetime


def print_header(title: str):
    """Print formatted header."""
    print("\n" + "=" * 60)
    print(f" {title}")
    print("=" * 60)


def print_result(name: str, success: bool, message: str = ""):
    """Print test result."""
    status = "[OK]" if success else "[X]"
    print(f"  {status} {name}: {message}")


def test_imports():
    """Test all imports work correctly."""
    print_header("1. Testing Imports")
    
    results = {}
    
    # Test base imports
    try:
        from src.mcp_server.data_loaders.base import (
            BaseDataLoader, LoadResult, SchemaInfo
        )
        print_result("base.py", True, "BaseDataLoader, LoadResult, SchemaInfo")
        results['base'] = True
    except Exception as e:
        print_result("base.py", False, str(e))
        results['base'] = False
    
    # Test individual loaders
    loaders = [
        ("csv_loader", "CSVLoader"),
        ("excel_loader", "ExcelLoader"),
        ("json_loader", "JSONLoader"),
        ("xml_loader", "XMLLoader"),
        ("parquet_loader", "ParquetLoader"),
    ]
    
    for module, class_name in loaders:
        try:
            exec(f"from src.mcp_server.data_loaders.{module} import {class_name}")
            print_result(f"{module}.py", True, class_name)
            results[module] = True
        except Exception as e:
            print_result(f"{module}.py", False, str(e))
            results[module] = False
    
    # Test factory
    try:
        from src.mcp_server.data_loaders.loader_factory import (
            LoaderFactory, load_data, detect_format, get_supported_formats
        )
        print_result("loader_factory.py", True, "LoaderFactory, load_data, detect_format")
        results['factory'] = True
    except Exception as e:
        print_result("loader_factory.py", False, str(e))
        results['factory'] = False
    
    # Test main __init__
    try:
        from src.mcp_server.data_loaders import (
            LoaderFactory, load_data, CSVLoader, ExcelLoader, 
            JSONLoader, XMLLoader, ParquetLoader
        )
        print_result("__init__.py", True, "All exports working")
        results['init'] = True
    except Exception as e:
        print_result("__init__.py", False, str(e))
        results['init'] = False
    
    return all(results.values())


def test_format_detection():
    """Test format detection."""
    print_header("2. Testing Format Detection")
    
    from src.mcp_server.data_loaders import detect_format
    
    test_cases = [
        ("data.csv", "csv"),
        ("data.tsv", "csv"),
        ("report.xlsx", "excel"),
        ("report.xls", "excel"),
        ("config.json", "json"),
        ("events.jsonl", "json"),
        ("data.xml", "xml"),
        ("data.parquet", "parquet"),
        ("data.pq", "parquet"),
    ]
    
    all_passed = True
    for filename, expected in test_cases:
        try:
            result = detect_format(filename)
            success = result == expected
            print_result(filename, success, f"detected: {result}")
            if not success:
                all_passed = False
        except Exception as e:
            print_result(filename, False, str(e))
            all_passed = False
    
    return all_passed


def test_supported_formats():
    """Test get_supported_formats."""
    print_header("3. Testing Supported Formats")
    
    from src.mcp_server.data_loaders import get_supported_formats
    
    formats = get_supported_formats()
    
    expected_formats = ["csv", "excel", "json", "xml", "parquet"]
    all_present = True
    
    for fmt in expected_formats:
        if fmt in formats:
            info = formats[fmt]
            print_result(fmt, True, f"{info['name']} - {info['extensions']}")
        else:
            print_result(fmt, False, "Format not found")
            all_present = False
    
    return all_present


def create_test_files(test_dir: Path):
    """Create test files for each format."""
    print_header("4. Creating Test Files")
    
    test_dir.mkdir(parents=True, exist_ok=True)
    
    # Sample data
    sample_data = {
        "id": [1, 2, 3],
        "name": ["Alice", "Bob", "Charlie"],
        "value": [100.5, 200.0, 150.75],
        "active": [True, False, True]
    }
    df = pd.DataFrame(sample_data)
    
    files_created = {}
    
    # CSV
    try:
        csv_path = test_dir / "test_data.csv"
        df.to_csv(csv_path, index=False)
        print_result("test_data.csv", True, f"Created at {csv_path}")
        files_created['csv'] = csv_path
    except Exception as e:
        print_result("test_data.csv", False, str(e))
    
    # JSON
    try:
        json_path = test_dir / "test_data.json"
        df.to_json(json_path, orient='records', indent=2)
        print_result("test_data.json", True, f"Created at {json_path}")
        files_created['json'] = json_path
    except Exception as e:
        print_result("test_data.json", False, str(e))
    
    # JSON Lines
    try:
        jsonl_path = test_dir / "test_data.jsonl"
        df.to_json(jsonl_path, orient='records', lines=True)
        print_result("test_data.jsonl", True, f"Created at {jsonl_path}")
        files_created['jsonl'] = jsonl_path
    except Exception as e:
        print_result("test_data.jsonl", False, str(e))
    
    # Excel (requires openpyxl)
    try:
        excel_path = test_dir / "test_data.xlsx"
        df.to_excel(excel_path, index=False, engine='openpyxl')
        print_result("test_data.xlsx", True, f"Created at {excel_path}")
        files_created['excel'] = excel_path
    except Exception as e:
        print_result("test_data.xlsx", False, f"openpyxl required: {e}")
    
    # Parquet (requires pyarrow)
    try:
        parquet_path = test_dir / "test_data.parquet"
        df.to_parquet(parquet_path, index=False)
        print_result("test_data.parquet", True, f"Created at {parquet_path}")
        files_created['parquet'] = parquet_path
    except Exception as e:
        print_result("test_data.parquet", False, f"pyarrow required: {e}")
    
    # XML
    try:
        xml_path = test_dir / "test_data.xml"
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<data>
    <record>
        <id>1</id>
        <name>Alice</name>
        <value>100.5</value>
        <active>true</active>
    </record>
    <record>
        <id>2</id>
        <name>Bob</name>
        <value>200.0</value>
        <active>false</active>
    </record>
    <record>
        <id>3</id>
        <name>Charlie</name>
        <value>150.75</value>
        <active>true</active>
    </record>
</data>"""
        with open(xml_path, 'w') as f:
            f.write(xml_content)
        print_result("test_data.xml", True, f"Created at {xml_path}")
        files_created['xml'] = xml_path
    except Exception as e:
        print_result("test_data.xml", False, str(e))
    
    return files_created


def test_loaders(test_files: dict):
    """Test each loader with test files."""
    print_header("5. Testing Loaders")
    
    from src.mcp_server.data_loaders import load_data
    
    results = {}
    
    for format_name, file_path in test_files.items():
        try:
            result = load_data(file_path)
            
            if result.success:
                df = result.dataframe
                print_result(
                    format_name.upper(),
                    True,
                    f"{len(df)} rows, {len(df.columns)} cols, {result.load_time_seconds:.4f}s"
                )
                results[format_name] = True
                
                # Verify data integrity
                if df is not None and len(df) >= 3:
                    # Check column count matches expected
                    if len(df.columns) >= 3:
                        print(f"      Columns: {list(df.columns)}")
            else:
                print_result(format_name.upper(), False, result.error)
                results[format_name] = False
                
        except Exception as e:
            print_result(format_name.upper(), False, str(e))
            results[format_name] = False
    
    return results


def test_loader_factory():
    """Test LoaderFactory functionality."""
    print_header("6. Testing LoaderFactory")
    
    from src.mcp_server.data_loaders import LoaderFactory
    
    factory = LoaderFactory()
    
    # Test get_loader
    tests_passed = True
    
    for format_type in ["csv", "excel", "json", "xml", "parquet"]:
        try:
            loader = factory.get_loader(format_type)
            print_result(f"get_loader('{format_type}')", True, loader.FORMAT_NAME)
        except Exception as e:
            print_result(f"get_loader('{format_type}')", False, str(e))
            tests_passed = False
    
    # Test invalid format
    try:
        factory.get_loader("invalid_format")
        print_result("Invalid format handling", False, "Should have raised error")
        tests_passed = False
    except ValueError as e:
        print_result("Invalid format handling", True, "Correctly raises ValueError")
    
    return tests_passed


def test_schema_extraction(test_files: dict):
    """Test schema extraction from loaded data."""
    print_header("7. Testing Schema Extraction")
    
    from src.mcp_server.data_loaders import load_data
    
    # Use CSV as primary test
    if 'csv' not in test_files:
        print_result("Schema test", False, "No CSV test file")
        return False
    
    result = load_data(test_files['csv'])
    
    if not result.success:
        print_result("Schema test", False, result.error)
        return False
    
    schema = result.schema
    
    # Check schema structure
    checks = [
        ("columns" in schema, "Has 'columns' key"),
        ("row_count" in schema, "Has 'row_count' key"),
        ("file_path" in schema, "Has 'file_path' key"),
        ("checksum" in schema, "Has 'checksum' key"),
        (len(schema.get("columns", [])) > 0, "Has column info"),
    ]
    
    all_passed = True
    for passed, message in checks:
        print_result(message, passed)
        if not passed:
            all_passed = False
    
    # Show sample column info
    if schema.get("columns"):
        col = schema["columns"][0]
        print(f"\n    Sample column info:")
        print(f"      - name: {col.get('name')}")
        print(f"      - dtype: {col.get('dtype')}")
        print(f"      - non_null_count: {col.get('non_null_count')}")
    
    return all_passed


def test_with_existing_data():
    """Test with existing project data files."""
    print_header("8. Testing with Existing Project Data")
    
    from src.mcp_server.data_loaders import load_data, LoaderFactory
    
    # Try to load existing Olist CSV
    olist_path = project_root / "data" / "Brazilian_E-Commerce_Public_Dataset" / "olist_orders_dataset.csv"
    
    if olist_path.exists():
        result = load_data(olist_path)
        if result.success:
            print_result(
                "Olist Orders CSV",
                True,
                f"{len(result.dataframe):,} rows, {result.load_time_seconds:.2f}s"
            )
            print(f"      Columns: {list(result.dataframe.columns)[:5]}...")
        else:
            print_result("Olist Orders CSV", False, result.error)
    else:
        print_result("Olist Orders CSV", False, f"File not found: {olist_path}")
    
    # Try to load behavior_aggregated_summary.parquet
    parquet_path = project_root / "data" / "artifacts" / "manual" / "behavior_aggregated_summary.parquet"
    
    if parquet_path.exists():
        result = load_data(parquet_path)
        if result.success:
            print_result(
                "Behavior Summary Parquet",
                True,
                f"{len(result.dataframe):,} rows, {result.load_time_seconds:.4f}s"
            )
        else:
            print_result("Behavior Summary Parquet", False, result.error)
    else:
        print_result("Behavior Summary Parquet", False, "File not found (expected)")
    
    return True


def run_all_tests():
    """Run all verification tests."""
    print("\n" + "=" * 60)
    print(" DATA LOADERS VERIFICATION SCRIPT")
    print(" " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 60)
    
    results = {}
    
    # 1. Test imports
    results['imports'] = test_imports()
    
    # 2. Test format detection
    results['format_detection'] = test_format_detection()
    
    # 3. Test supported formats
    results['supported_formats'] = test_supported_formats()
    
    # 4. Create test files
    test_dir = project_root / "data" / "test_loaders"
    test_files = create_test_files(test_dir)
    
    # 5. Test loaders
    loader_results = test_loaders(test_files)
    results['loaders'] = all(loader_results.values()) if loader_results else False
    
    # 6. Test LoaderFactory
    results['factory'] = test_loader_factory()
    
    # 7. Test schema extraction
    results['schema'] = test_schema_extraction(test_files)
    
    # 8. Test with existing data
    results['existing_data'] = test_with_existing_data()
    
    # Summary
    print_header("SUMMARY")
    
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    
    for test_name, success in results.items():
        status = "[OK]" if success else "[X]"
        print(f"  {status} {test_name}")
    
    print("\n" + "-" * 40)
    print(f"  Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n  [SUCCESS] All data loaders working correctly!")
        return 0
    else:
        print("\n  [WARNING] Some tests failed - check output above")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)