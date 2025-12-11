"""
Data Quality Module
===================
Comprehensive data quality analysis for DataFrames.

Components:
- Profiler: Automatic data profiling and statistics
- QualityChecker: Detect missing values, duplicates, outliers
- Validator: Rule-based data validation
- ReportGenerator: Generate formatted quality reports

Usage:
    from src.mcp_server.data_quality import (
        DataProfiler,
        QualityChecker,
        DataValidator,
        ReportGenerator
    )
    
    # Profile data
    profiler = DataProfiler()
    profile = profiler.profile(df, "my_dataset")
    
    # Check quality
    checker = QualityChecker()
    quality_report = checker.check(df, "my_dataset")
    
    # Validate rules
    validator = DataValidator()
    validator.add_not_null("customer_id")
    validator.add_range("price", min_val=0)
    validation_report = validator.validate(df)
    
    # Generate reports
    generator = ReportGenerator()
    markdown_report = generator.generate_profile_report(profile)
"""

from .profiler import (
    DataProfiler,
    DatasetProfile,
    ColumnProfile
)

from .quality_checker import (
    QualityChecker,
    QualityReport,
    QualityIssue,
    IssueSeverity,
    IssueType
)

from .validators import (
    DataValidator,
    ValidationRule,
    ValidationResult,
    ValidationReport,
    RuleType,
    create_ecommerce_validator,
    create_financial_validator
)

from .report_generator import ReportGenerator

__all__ = [
    # Profiler
    "DataProfiler",
    "DatasetProfile",
    "ColumnProfile",
    
    # Quality Checker
    "QualityChecker",
    "QualityReport",
    "QualityIssue",
    "IssueSeverity",
    "IssueType",
    
    # Validators
    "DataValidator",
    "ValidationRule",
    "ValidationResult",
    "ValidationReport",
    "RuleType",
    "create_ecommerce_validator",
    "create_financial_validator",
    
    # Report Generator
    "ReportGenerator"
]

__version__ = "1.0.0"