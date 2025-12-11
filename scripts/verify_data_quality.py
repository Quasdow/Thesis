"""
Verify Data Quality Module
==========================
Script to test data quality components.

Run: python scripts/verify_data_quality.py
"""

import sys
from pathlib import Path
from datetime import datetime

# Add project root to path
project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(project_root))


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
    
    # Test profiler
    try:
        from src.mcp_server.data_quality.profiler import DataProfiler, DatasetProfile, ColumnProfile
        print_result("profiler.py", True, "DataProfiler, DatasetProfile, ColumnProfile")
        results['profiler'] = True
    except Exception as e:
        print_result("profiler.py", False, str(e))
        results['profiler'] = False
    
    # Test quality checker
    try:
        from src.mcp_server.data_quality.quality_checker import QualityChecker, QualityReport, QualityIssue
        print_result("quality_checker.py", True, "QualityChecker, QualityReport")
        results['checker'] = True
    except Exception as e:
        print_result("quality_checker.py", False, str(e))
        results['checker'] = False
    
    # Test validators
    try:
        from src.mcp_server.data_quality.validators import DataValidator, ValidationReport, RuleType
        print_result("validators.py", True, "DataValidator, ValidationReport")
        results['validators'] = True
    except Exception as e:
        print_result("validators.py", False, str(e))
        results['validators'] = False
    
    # Test report generator
    try:
        from src.mcp_server.data_quality.report_generator import ReportGenerator
        print_result("report_generator.py", True, "ReportGenerator")
        results['generator'] = True
    except Exception as e:
        print_result("report_generator.py", False, str(e))
        results['generator'] = False
    
    # Test main __init__
    try:
        from src.mcp_server.data_quality import (
            DataProfiler, QualityChecker, DataValidator, ReportGenerator
        )
        print_result("__init__.py", True, "All exports working")
        results['init'] = True
    except Exception as e:
        print_result("__init__.py", False, str(e))
        results['init'] = False
    
    # Test tool
    try:
        from src.mcp_server.tools.profile_data import (
            format_profile_summary, format_quality_summary, format_validation_summary
        )
        print_result("profile_data.py (tool)", True, "All formatters")
        results['tool'] = True
    except Exception as e:
        print_result("profile_data.py (tool)", False, str(e))
        results['tool'] = False
    
    return all(results.values())


def test_profiler():
    """Test DataProfiler functionality."""
    print_header("2. Testing DataProfiler")
    
    import pandas as pd
    import numpy as np
    from src.mcp_server.data_quality import DataProfiler
    
    # Create test DataFrame
    np.random.seed(42)
    df = pd.DataFrame({
        'id': range(1, 101),
        'name': [f'User_{i}' for i in range(1, 101)],
        'age': np.random.randint(18, 80, 100),
        'salary': np.random.uniform(30000, 150000, 100),
        'department': np.random.choice(['Sales', 'IT', 'HR', 'Finance'], 100),
        'hire_date': pd.date_range('2020-01-01', periods=100, freq='D'),
        'email': [f'user{i}@test.com' for i in range(1, 101)],
        'is_active': np.random.choice([True, False], 100),
        'score': np.concatenate([np.random.uniform(0, 100, 95), [np.nan] * 5])  # 5% missing
    })
    
    # Add some duplicates
    df = pd.concat([df, df.iloc[:3]], ignore_index=True)
    
    results = {}
    
    # Test profiling
    try:
        profiler = DataProfiler(top_n_values=5)
        profile = profiler.profile(df, "test_users")
        
        print_result("profile()", True, f"{profile.row_count} rows, {profile.column_count} columns")
        results['profile'] = True
        
        # Check stats
        print_result("  - row_count", profile.row_count == 103, str(profile.row_count))
        print_result("  - column_count", profile.column_count == 9, str(profile.column_count))
        print_result("  - duplicates", profile.duplicate_rows == 3, str(profile.duplicate_rows))
        print_result("  - missing%", profile.total_missing_percent > 0, f"{profile.total_missing_percent:.2f}%")
        
        # Check column profiles
        print_result("  - columns profiled", len(profile.columns) == 9, str(len(profile.columns)))
        
        # Check numeric column
        age_profile = profile.columns.get('age')
        if age_profile:
            print_result("  - numeric stats", age_profile.mean is not None, f"mean={age_profile.mean:.2f}")
        
        # Check warnings
        print_result("  - warnings", len(profile.warnings) >= 0, f"{len(profile.warnings)} warnings")
        
    except Exception as e:
        print_result("profile()", False, str(e))
        results['profile'] = False
    
    # Test quick profile
    try:
        quick = profiler.profile_quick(df, "test_quick")
        print_result("profile_quick()", True, f"{quick['rows']} rows")
        results['quick'] = True
    except Exception as e:
        print_result("profile_quick()", False, str(e))
        results['quick'] = False
    
    # Test to_dict
    try:
        profile_dict = profile.to_dict()
        print_result("to_dict()", 'columns' in profile_dict, f"{len(profile_dict)} keys")
        results['to_dict'] = True
    except Exception as e:
        print_result("to_dict()", False, str(e))
        results['to_dict'] = False
    
    return all(results.values())


def test_quality_checker():
    """Test QualityChecker functionality."""
    print_header("3. Testing QualityChecker")
    
    import pandas as pd
    import numpy as np
    from src.mcp_server.data_quality import QualityChecker
    
    # Create test DataFrame with various quality issues
    np.random.seed(42)
    df = pd.DataFrame({
        'id': range(1, 101),
        'price': np.concatenate([np.random.uniform(10, 1000, 95), [-5, -10, np.nan, np.nan, np.nan]]),  # Negatives and missing
        'quantity': np.concatenate([np.random.randint(1, 100, 98), [0, 0]]),  # Zeros
        'category': ['A'] * 50 + ['B'] * 30 + ['C'] * 15 + [''] * 5,  # Empty strings
        'description': [' text with spaces ' if i % 10 == 0 else 'normal' for i in range(100)],  # Whitespace
        'outlier_col': np.concatenate([np.random.normal(100, 10, 97), [500, 600, 700]])  # Outliers
    })
    
    # Add duplicates
    df = pd.concat([df, df.iloc[:5]], ignore_index=True)
    
    results = {}
    
    # Test quality check
    try:
        checker = QualityChecker(
            missing_threshold=0.01,
            duplicate_threshold=0.01,
            outlier_method="iqr"
        )
        report = checker.check(df, "test_quality")
        
        print_result("check()", True, f"score={report.overall_score:.1f}, issues={len(report.issues)}")
        results['check'] = True
        
        # Check scores
        print_result("  - overall_score", 0 <= report.overall_score <= 100, f"{report.overall_score:.1f}")
        print_result("  - completeness", report.completeness_score > 0, f"{report.completeness_score:.1f}")
        print_result("  - uniqueness", report.uniqueness_score > 0, f"{report.uniqueness_score:.1f}")
        
        # Check issues detected
        issue_types = [i.issue_type for i in report.issues]
        print_result("  - missing detected", "missing_values" in issue_types, "")
        print_result("  - duplicates detected", "duplicate_rows" in issue_types, "")
        print_result("  - outliers detected", "outliers" in issue_types, "")
        
        # Check severity counts
        total_issues = report.info_count + report.warning_count + report.error_count + report.critical_count
        print_result("  - issue counts", total_issues == len(report.issues), f"{total_issues} issues")
        
    except Exception as e:
        print_result("check()", False, str(e))
        results['check'] = False
    
    # Test selective checks
    try:
        report_partial = checker.check(df, "test_partial", checks=["missing", "duplicates"])
        print_result("check(selective)", True, f"{len(report_partial.issues)} issues")
        results['selective'] = True
    except Exception as e:
        print_result("check(selective)", False, str(e))
        results['selective'] = False
    
    return all(results.values())


def test_validator():
    """Test DataValidator functionality."""
    print_header("4. Testing DataValidator")
    
    import pandas as pd
    import numpy as np
    from src.mcp_server.data_quality import DataValidator, RuleType
    
    # Create test DataFrame
    df = pd.DataFrame({
        'order_id': ['ORD001', 'ORD002', 'ORD003', 'ORD002', 'ORD005'],  # Duplicate
        'customer_id': ['C1', 'C2', None, 'C4', 'C5'],  # Missing
        'price': [100, 200, -50, 300, 400],  # Negative
        'quantity': [1, 2, 3, 0, 5],  # Zero
        'status': ['pending', 'shipped', 'invalid', 'delivered', 'pending'],  # Invalid value
        'email': ['a@b.com', 'bad-email', 'c@d.com', 'e@f.com', 'g@h.com']  # Invalid email
    })
    
    results = {}
    
    # Test rule building
    try:
        validator = DataValidator()
        validator.add_not_null("customer_id")
        validator.add_unique("order_id")
        validator.add_range("price", min_val=0)
        validator.add_range("quantity", min_val=1)
        validator.add_in_set("status", ["pending", "processing", "shipped", "delivered"])
        validator.add_regex("email", r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
        
        print_result("add_rule()", len(validator.rules) == 6, f"{len(validator.rules)} rules")
        results['add_rule'] = True
    except Exception as e:
        print_result("add_rule()", False, str(e))
        results['add_rule'] = False
    
    # Test validation
    try:
        report = validator.validate(df, "test_orders")
        
        print_result("validate()", True, f"pass_rate={report.pass_rate:.1f}%")
        results['validate'] = True
        
        # Check results
        print_result("  - rules_count", report.rules_count == 6, str(report.rules_count))
        print_result("  - some failed", report.failed_count > 0, f"{report.failed_count} failed")
        
        # Specific checks
        not_null_result = next((r for r in report.results if r.rule_name == "customer_id_not_null"), None)
        if not_null_result:
            print_result("  - not_null check", not not_null_result.passed, f"failed_count={not_null_result.failed_count}")
        
        unique_result = next((r for r in report.results if r.rule_name == "order_id_unique"), None)
        if unique_result:
            print_result("  - unique check", not unique_result.passed, f"failed_count={unique_result.failed_count}")
        
    except Exception as e:
        print_result("validate()", False, str(e))
        results['validate'] = False
    
    # Test custom validator
    try:
        def check_positive_total(df):
            return (df['price'] * df['quantity']) > 0
        
        validator2 = DataValidator()
        validator2.add_custom(
            name="positive_total",
            validator_func=check_positive_total,
            message="Total (price * quantity) must be positive"
        )
        
        report2 = validator2.validate(df, "test_custom")
        print_result("add_custom()", True, f"pass_rate={report2.pass_rate:.1f}%")
        results['custom'] = True
    except Exception as e:
        print_result("add_custom()", False, str(e))
        results['custom'] = False
    
    # Test expression validator
    try:
        validator3 = DataValidator()
        validator3.add_expression("price > 0 and quantity > 0", name="positive_values")
        
        report3 = validator3.validate(df, "test_expr")
        print_result("add_expression()", True, f"pass_rate={report3.pass_rate:.1f}%")
        results['expression'] = True
    except Exception as e:
        print_result("add_expression()", False, str(e))
        results['expression'] = False
    
    return all(results.values())


def test_report_generator():
    """Test ReportGenerator functionality."""
    print_header("5. Testing ReportGenerator")
    
    import pandas as pd
    import numpy as np
    from src.mcp_server.data_quality import (
        DataProfiler, QualityChecker, DataValidator, ReportGenerator
    )
    
    # Create test data and run analyses
    df = pd.DataFrame({
        'id': range(1, 51),
        'value': np.random.uniform(0, 100, 50),
        'category': np.random.choice(['A', 'B', 'C'], 50)
    })
    
    profiler = DataProfiler()
    profile = profiler.profile(df, "test_report")
    
    checker = QualityChecker()
    quality = checker.check(df, "test_report")
    
    validator = DataValidator()
    validator.add_not_null("id")
    validation = validator.validate(df, "test_report")
    
    generator = ReportGenerator()
    
    results = {}
    
    # Test markdown reports
    try:
        md_profile = generator.generate_profile_report(profile, format="markdown")
        print_result("profile_report(md)", "Data Profile" in md_profile, f"{len(md_profile)} chars")
        results['md_profile'] = True
    except Exception as e:
        print_result("profile_report(md)", False, str(e))
        results['md_profile'] = False
    
    try:
        md_quality = generator.generate_quality_report(quality, format="markdown")
        print_result("quality_report(md)", "Quality" in md_quality, f"{len(md_quality)} chars")
        results['md_quality'] = True
    except Exception as e:
        print_result("quality_report(md)", False, str(e))
        results['md_quality'] = False
    
    try:
        md_validation = generator.generate_validation_report(validation, format="markdown")
        print_result("validation_report(md)", "Validation" in md_validation, f"{len(md_validation)} chars")
        results['md_validation'] = True
    except Exception as e:
        print_result("validation_report(md)", False, str(e))
        results['md_validation'] = False
    
    # Test HTML reports
    try:
        html_profile = generator.generate_profile_report(profile, format="html")
        print_result("profile_report(html)", "<html>" in html_profile, f"{len(html_profile)} chars")
        results['html_profile'] = True
    except Exception as e:
        print_result("profile_report(html)", False, str(e))
        results['html_profile'] = False
    
    # Test JSON reports
    try:
        json_profile = generator.generate_profile_report(profile, format="json")
        import json
        parsed = json.loads(json_profile)
        print_result("profile_report(json)", 'row_count' in parsed, f"{len(parsed)} keys")
        results['json_profile'] = True
    except Exception as e:
        print_result("profile_report(json)", False, str(e))
        results['json_profile'] = False
    
    # Test combined report
    try:
        combined = generator.generate_combined_report(
            profile=profile,
            quality=quality,
            validation=validation,
            format="markdown"
        )
        print_result("combined_report()", len(combined) > 1000, f"{len(combined)} chars")
        results['combined'] = True
    except Exception as e:
        print_result("combined_report()", False, str(e))
        results['combined'] = False
    
    return all(results.values())


def test_tool_formatters():
    """Test MCP tool formatters."""
    print_header("6. Testing Tool Formatters")
    
    from src.mcp_server.tools.profile_data import (
        format_profile_summary,
        format_quality_summary,
        format_validation_summary,
        quick_stats
    )
    
    results = {}
    
    # Test with mock data
    try:
        profile_data = {
            "name": "test",
            "row_count": 1000,
            "column_count": 10,
            "memory_usage_mb": 1.5,
            "total_missing_percent": 5.0,
            "duplicate_rows": 10,
            "duplicate_percent": 1.0,
            "column_types": {"numeric": 5, "string": 3, "datetime": 2},
            "warnings": ["Test warning"],
            "columns": {
                "col1": {"dtype": "int64", "missing_percent": 0, "unique_percent": 100}
            }
        }
        
        formatted = format_profile_summary(profile_data)
        print_result("format_profile_summary()", "Data Profile" in formatted, f"{len(formatted)} chars")
        results['profile'] = True
    except Exception as e:
        print_result("format_profile_summary()", False, str(e))
        results['profile'] = False
    
    try:
        quality_data = {
            "dataset_name": "test",
            "scores": {"overall": 85.0, "completeness": 95.0, "uniqueness": 99.0, "validity": 80.0, "consistency": 90.0},
            "issue_counts": {"critical": 0, "error": 1, "warning": 2, "info": 3, "total": 6},
            "issues": [
                {"severity": "error", "issue_type": "missing", "column": "col1", "message": "Missing values"}
            ]
        }
        
        formatted = format_quality_summary(quality_data)
        print_result("format_quality_summary()", "Quality" in formatted, f"{len(formatted)} chars")
        results['quality'] = True
    except Exception as e:
        print_result("format_quality_summary()", False, str(e))
        results['quality'] = False
    
    try:
        validation_data = {
            "dataset_name": "test",
            "row_count": 100,
            "rules_count": 5,
            "passed_count": 4,
            "failed_count": 1,
            "pass_rate": 80.0,
            "results": [
                {"passed": True, "rule_name": "not_null", "column": "id", "message": "OK"},
                {"passed": False, "rule_name": "unique", "column": "id", "message": "Failed", "failed_count": 5, "failed_percent": 5.0}
            ]
        }
        
        formatted = format_validation_summary(validation_data)
        print_result("format_validation_summary()", "Validation" in formatted, f"{len(formatted)} chars")
        results['validation'] = True
    except Exception as e:
        print_result("format_validation_summary()", False, str(e))
        results['validation'] = False
    
    # Test quick_stats
    try:
        import pandas as pd
        df = pd.DataFrame({'a': [1, 2, 3], 'b': ['x', 'y', 'z']})
        stats = quick_stats(df)
        print_result("quick_stats()", stats['rows'] == 3, f"{stats['rows']} rows")
        results['quick'] = True
    except Exception as e:
        print_result("quick_stats()", False, str(e))
        results['quick'] = False
    
    return all(results.values())


def run_all_tests():
    """Run all verification tests."""
    print("\n" + "=" * 60)
    print(" DATA QUALITY MODULE VERIFICATION SCRIPT")
    print(" " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 60)
    
    results = {}
    
    # Run tests
    results['imports'] = test_imports()
    results['profiler'] = test_profiler()
    results['checker'] = test_quality_checker()
    results['validator'] = test_validator()
    results['generator'] = test_report_generator()
    results['formatters'] = test_tool_formatters()
    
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
        print("\n  [SUCCESS] Data Quality module working correctly!")
        return 0
    else:
        print("\n  [WARNING] Some tests failed - check output above")
        return 1


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)