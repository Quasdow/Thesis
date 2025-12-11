"""
Quality Checker
===============
Data quality checks for DataFrames.

Detects missing values, duplicates, outliers, and other issues.
"""

import logging
from typing import Dict, Any, Optional, List, Tuple, Set
from dataclasses import dataclass, field, asdict
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)

try:
    import pandas as pd
    import numpy as np
    HAS_PANDAS = True
except ImportError:
    HAS_PANDAS = False


class IssueSeverity(Enum):
    """Severity levels for data quality issues."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class IssueType(Enum):
    """Types of data quality issues."""
    MISSING_VALUES = "missing_values"
    DUPLICATE_ROWS = "duplicate_rows"
    DUPLICATE_COLUMNS = "duplicate_columns"
    OUTLIERS = "outliers"
    INCONSISTENT_TYPES = "inconsistent_types"
    INVALID_VALUES = "invalid_values"
    CONSTANT_COLUMN = "constant_column"
    HIGH_CARDINALITY = "high_cardinality"
    EMPTY_STRINGS = "empty_strings"
    WHITESPACE = "whitespace"
    NEGATIVE_VALUES = "negative_values"
    FUTURE_DATES = "future_dates"
    SUSPICIOUS_PATTERNS = "suspicious_patterns"


@dataclass
class QualityIssue:
    """Represents a single data quality issue."""
    issue_type: str
    severity: str
    column: Optional[str]
    message: str
    details: Dict[str, Any] = field(default_factory=dict)
    affected_rows: int = 0
    affected_percent: float = 0.0
    suggestion: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class QualityReport:
    """Complete quality report for a dataset."""
    dataset_name: str
    checked_at: str = field(default_factory=lambda: datetime.now().isoformat())
    row_count: int = 0
    column_count: int = 0
    
    # Overall scores (0-100)
    overall_score: float = 100.0
    completeness_score: float = 100.0
    uniqueness_score: float = 100.0
    validity_score: float = 100.0
    consistency_score: float = 100.0
    
    # Issues
    issues: List[QualityIssue] = field(default_factory=list)
    
    # Counts by severity
    info_count: int = 0
    warning_count: int = 0
    error_count: int = 0
    critical_count: int = 0
    
    # Summary
    passed_checks: int = 0
    failed_checks: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "checked_at": self.checked_at,
            "row_count": self.row_count,
            "column_count": self.column_count,
            "scores": {
                "overall": self.overall_score,
                "completeness": self.completeness_score,
                "uniqueness": self.uniqueness_score,
                "validity": self.validity_score,
                "consistency": self.consistency_score
            },
            "issue_counts": {
                "info": self.info_count,
                "warning": self.warning_count,
                "error": self.error_count,
                "critical": self.critical_count,
                "total": len(self.issues)
            },
            "checks": {
                "passed": self.passed_checks,
                "failed": self.failed_checks
            },
            "issues": [issue.to_dict() for issue in self.issues]
        }


class QualityChecker:
    """
    Data quality checker.
    
    Performs comprehensive quality checks on DataFrames
    and generates detailed reports with issues and suggestions.
    """
    
    def __init__(
        self,
        missing_threshold: float = 0.05,
        duplicate_threshold: float = 0.01,
        outlier_method: str = "iqr",
        outlier_threshold: float = 1.5,
        cardinality_threshold: float = 0.95
    ):
        """
        Initialize quality checker.
        
        Args:
            missing_threshold: Threshold for missing value warnings (0-1)
            duplicate_threshold: Threshold for duplicate warnings (0-1)
            outlier_method: Method for outlier detection ('iqr', 'zscore')
            outlier_threshold: Threshold for outlier detection
            cardinality_threshold: Threshold for high cardinality warnings (0-1)
        """
        self.missing_threshold = missing_threshold
        self.duplicate_threshold = duplicate_threshold
        self.outlier_method = outlier_method
        self.outlier_threshold = outlier_threshold
        self.cardinality_threshold = cardinality_threshold
    
    def check(
        self,
        df: "pd.DataFrame",
        name: str = "dataset",
        checks: Optional[List[str]] = None
    ) -> QualityReport:
        """
        Run quality checks on DataFrame.
        
        Args:
            df: DataFrame to check
            name: Dataset name
            checks: Specific checks to run (None = all)
            
        Returns:
            QualityReport with all issues found
        """
        if not HAS_PANDAS:
            raise ImportError("pandas is required for quality checking")
        
        logger.info(f"Running quality checks on '{name}' ({len(df)} rows)")
        
        report = QualityReport(
            dataset_name=name,
            row_count=len(df),
            column_count=len(df.columns)
        )
        
        # Define all checks
        all_checks = {
            "missing": self._check_missing_values,
            "duplicates": self._check_duplicates,
            "outliers": self._check_outliers,
            "types": self._check_types,
            "constants": self._check_constant_columns,
            "cardinality": self._check_cardinality,
            "strings": self._check_string_issues,
            "dates": self._check_date_issues,
            "negatives": self._check_negative_values,
            "patterns": self._check_suspicious_patterns
        }
        
        # Run selected checks
        checks_to_run = checks if checks else list(all_checks.keys())
        
        for check_name in checks_to_run:
            if check_name in all_checks:
                try:
                    issues = all_checks[check_name](df)
                    report.issues.extend(issues)
                    
                    if issues:
                        report.failed_checks += 1
                    else:
                        report.passed_checks += 1
                        
                except Exception as e:
                    logger.warning(f"Check '{check_name}' failed: {e}")
        
        # Count by severity
        for issue in report.issues:
            if issue.severity == IssueSeverity.INFO.value:
                report.info_count += 1
            elif issue.severity == IssueSeverity.WARNING.value:
                report.warning_count += 1
            elif issue.severity == IssueSeverity.ERROR.value:
                report.error_count += 1
            elif issue.severity == IssueSeverity.CRITICAL.value:
                report.critical_count += 1
        
        # Calculate scores
        self._calculate_scores(report, df)
        
        logger.info(f"  Quality check complete: score={report.overall_score:.1f}, issues={len(report.issues)}")
        
        return report
    
    def _check_missing_values(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for missing values."""
        issues = []
        
        missing_counts = df.isna().sum()
        total_rows = len(df)
        
        for col, missing in missing_counts.items():
            if missing > 0:
                missing_pct = missing / total_rows
                
                # Determine severity
                if missing_pct > 0.5:
                    severity = IssueSeverity.CRITICAL
                elif missing_pct > 0.2:
                    severity = IssueSeverity.ERROR
                elif missing_pct > self.missing_threshold:
                    severity = IssueSeverity.WARNING
                else:
                    severity = IssueSeverity.INFO
                
                issues.append(QualityIssue(
                    issue_type=IssueType.MISSING_VALUES.value,
                    severity=severity.value,
                    column=col,
                    message=f"Column '{col}' has {missing} missing values ({missing_pct*100:.1f}%)",
                    details={"missing_count": int(missing), "missing_percent": round(missing_pct * 100, 2)},
                    affected_rows=int(missing),
                    affected_percent=round(missing_pct * 100, 2),
                    suggestion=self._get_missing_suggestion(col, df[col], missing_pct)
                ))
        
        return issues
    
    def _check_duplicates(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for duplicate rows."""
        issues = []
        
        # Full row duplicates
        dup_count = df.duplicated().sum()
        if dup_count > 0:
            dup_pct = dup_count / len(df)
            severity = IssueSeverity.ERROR if dup_pct > self.duplicate_threshold else IssueSeverity.WARNING
            
            issues.append(QualityIssue(
                issue_type=IssueType.DUPLICATE_ROWS.value,
                severity=severity.value,
                column=None,
                message=f"Found {dup_count} duplicate rows ({dup_pct*100:.1f}%)",
                details={"duplicate_count": int(dup_count), "duplicate_percent": round(dup_pct * 100, 2)},
                affected_rows=int(dup_count),
                affected_percent=round(dup_pct * 100, 2),
                suggestion="Consider using df.drop_duplicates() to remove duplicate rows"
            ))
        
        # Check for duplicate column names
        dup_cols = df.columns[df.columns.duplicated()].tolist()
        if dup_cols:
            issues.append(QualityIssue(
                issue_type=IssueType.DUPLICATE_COLUMNS.value,
                severity=IssueSeverity.ERROR.value,
                column=None,
                message=f"Found duplicate column names: {dup_cols}",
                details={"duplicate_columns": dup_cols},
                suggestion="Rename duplicate columns to ensure unique names"
            ))
        
        return issues
    
    def _check_outliers(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for outliers in numeric columns."""
        issues = []
        
        numeric_cols = df.select_dtypes(include=[np.number]).columns
        
        for col in numeric_cols:
            series = df[col].dropna()
            if len(series) < 10:
                continue
            
            if self.outlier_method == "iqr":
                outliers = self._detect_outliers_iqr(series)
            else:
                outliers = self._detect_outliers_zscore(series)
            
            if len(outliers) > 0:
                outlier_pct = len(outliers) / len(series)
                severity = IssueSeverity.WARNING if outlier_pct > 0.05 else IssueSeverity.INFO
                
                issues.append(QualityIssue(
                    issue_type=IssueType.OUTLIERS.value,
                    severity=severity.value,
                    column=col,
                    message=f"Column '{col}' has {len(outliers)} potential outliers ({outlier_pct*100:.1f}%)",
                    details={
                        "outlier_count": len(outliers),
                        "outlier_percent": round(outlier_pct * 100, 2),
                        "method": self.outlier_method,
                        "min_outlier": float(outliers.min()),
                        "max_outlier": float(outliers.max())
                    },
                    affected_rows=len(outliers),
                    affected_percent=round(outlier_pct * 100, 2),
                    suggestion="Review outliers - they may be valid extreme values or data errors"
                ))
        
        return issues
    
    def _detect_outliers_iqr(self, series: "pd.Series") -> "pd.Series":
        """Detect outliers using IQR method."""
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        lower = q1 - self.outlier_threshold * iqr
        upper = q3 + self.outlier_threshold * iqr
        return series[(series < lower) | (series > upper)]
    
    def _detect_outliers_zscore(self, series: "pd.Series") -> "pd.Series":
        """Detect outliers using Z-score method."""
        z_scores = np.abs((series - series.mean()) / series.std())
        return series[z_scores > self.outlier_threshold]
    
    def _check_types(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for type inconsistencies."""
        issues = []
        
        for col in df.columns:
            if df[col].dtype == object:
                # Check if column could be numeric
                non_null = df[col].dropna()
                if len(non_null) > 0:
                    numeric_count = pd.to_numeric(non_null, errors='coerce').notna().sum()
                    numeric_pct = numeric_count / len(non_null)
                    
                    if numeric_pct > 0.9 and numeric_pct < 1.0:
                        issues.append(QualityIssue(
                            issue_type=IssueType.INCONSISTENT_TYPES.value,
                            severity=IssueSeverity.WARNING.value,
                            column=col,
                            message=f"Column '{col}' appears mostly numeric ({numeric_pct*100:.0f}%) but has non-numeric values",
                            details={"numeric_percent": round(numeric_pct * 100, 2)},
                            suggestion=f"Consider converting to numeric: pd.to_numeric(df['{col}'], errors='coerce')"
                        ))
        
        return issues
    
    def _check_constant_columns(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for constant (single-value) columns."""
        issues = []
        
        for col in df.columns:
            unique_count = df[col].nunique(dropna=True)
            if unique_count <= 1:
                issues.append(QualityIssue(
                    issue_type=IssueType.CONSTANT_COLUMN.value,
                    severity=IssueSeverity.WARNING.value,
                    column=col,
                    message=f"Column '{col}' has only {unique_count} unique value(s)",
                    details={"unique_count": unique_count},
                    suggestion="Consider dropping this column as it provides no information"
                ))
        
        return issues
    
    def _check_cardinality(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for high cardinality columns."""
        issues = []
        
        for col in df.columns:
            if df[col].dtype == object:
                unique_count = df[col].nunique()
                unique_pct = unique_count / len(df)
                
                if unique_pct > self.cardinality_threshold and unique_count > 100:
                    issues.append(QualityIssue(
                        issue_type=IssueType.HIGH_CARDINALITY.value,
                        severity=IssueSeverity.INFO.value,
                        column=col,
                        message=f"Column '{col}' has very high cardinality ({unique_count} unique values, {unique_pct*100:.1f}%)",
                        details={"unique_count": unique_count, "unique_percent": round(unique_pct * 100, 2)},
                        suggestion="High cardinality may indicate this is an ID column or needs encoding for ML"
                    ))
        
        return issues
    
    def _check_string_issues(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for string-related issues."""
        issues = []
        
        string_cols = df.select_dtypes(include=[object]).columns
        
        for col in string_cols:
            series = df[col].dropna()
            if len(series) == 0:
                continue
            
            str_series = series.astype(str)
            
            # Empty strings
            empty_count = (str_series == '').sum()
            if empty_count > 0:
                issues.append(QualityIssue(
                    issue_type=IssueType.EMPTY_STRINGS.value,
                    severity=IssueSeverity.INFO.value,
                    column=col,
                    message=f"Column '{col}' has {empty_count} empty strings",
                    details={"empty_count": int(empty_count)},
                    affected_rows=int(empty_count),
                    suggestion="Consider replacing empty strings with NaN or a meaningful default"
                ))
            
            # Leading/trailing whitespace
            whitespace_count = (str_series != str_series.str.strip()).sum()
            if whitespace_count > 0:
                issues.append(QualityIssue(
                    issue_type=IssueType.WHITESPACE.value,
                    severity=IssueSeverity.INFO.value,
                    column=col,
                    message=f"Column '{col}' has {whitespace_count} values with leading/trailing whitespace",
                    details={"whitespace_count": int(whitespace_count)},
                    affected_rows=int(whitespace_count),
                    suggestion=f"Clean with: df['{col}'] = df['{col}'].str.strip()"
                ))
        
        return issues
    
    def _check_date_issues(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for date-related issues."""
        issues = []
        
        datetime_cols = df.select_dtypes(include=['datetime64']).columns
        
        for col in datetime_cols:
            series = df[col].dropna()
            if len(series) == 0:
                continue
            
            # Future dates
            now = pd.Timestamp.now()
            future_count = (series > now).sum()
            if future_count > 0:
                issues.append(QualityIssue(
                    issue_type=IssueType.FUTURE_DATES.value,
                    severity=IssueSeverity.WARNING.value,
                    column=col,
                    message=f"Column '{col}' has {future_count} dates in the future",
                    details={"future_count": int(future_count)},
                    affected_rows=int(future_count),
                    suggestion="Review future dates - they may be invalid or intentional (e.g., scheduled events)"
                ))
        
        return issues
    
    def _check_negative_values(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for unexpected negative values."""
        issues = []
        
        # Common columns that shouldn't be negative
        non_negative_patterns = ['price', 'cost', 'amount', 'quantity', 'qty', 'count', 'age', 'weight', 'height']
        
        for col in df.columns:
            col_lower = col.lower()
            if any(pattern in col_lower for pattern in non_negative_patterns):
                if pd.api.types.is_numeric_dtype(df[col]):
                    negative_count = (df[col] < 0).sum()
                    if negative_count > 0:
                        issues.append(QualityIssue(
                            issue_type=IssueType.NEGATIVE_VALUES.value,
                            severity=IssueSeverity.WARNING.value,
                            column=col,
                            message=f"Column '{col}' has {negative_count} negative values (unexpected for this field type)",
                            details={"negative_count": int(negative_count)},
                            affected_rows=int(negative_count),
                            suggestion="Review negative values - they may indicate refunds, corrections, or data errors"
                        ))
        
        return issues
    
    def _check_suspicious_patterns(self, df: "pd.DataFrame") -> List[QualityIssue]:
        """Check for suspicious data patterns."""
        issues = []
        
        for col in df.columns:
            if pd.api.types.is_numeric_dtype(df[col]):
                series = df[col].dropna()
                if len(series) < 10:
                    continue
                
                # Check for suspicious round numbers
                if series.dtype in ['int64', 'int32']:
                    round_tens = (series % 10 == 0).mean()
                    round_hundreds = (series % 100 == 0).mean()
                    
                    if round_hundreds > 0.5 and len(series) > 100:
                        issues.append(QualityIssue(
                            issue_type=IssueType.SUSPICIOUS_PATTERNS.value,
                            severity=IssueSeverity.INFO.value,
                            column=col,
                            message=f"Column '{col}' has unusually high proportion of round numbers ({round_hundreds*100:.0f}% divisible by 100)",
                            details={"round_hundred_percent": round(round_hundreds * 100, 2)},
                            suggestion="This might indicate estimated or binned values"
                        ))
        
        return issues
    
    def _get_missing_suggestion(self, col: str, series: "pd.Series", missing_pct: float) -> str:
        """Generate suggestion for handling missing values."""
        col_lower = col.lower()
        
        if missing_pct > 0.5:
            return f"Consider dropping column '{col}' due to high missing rate, or investigate data collection issues"
        
        if pd.api.types.is_numeric_dtype(series):
            return f"Consider imputing with mean/median: df['{col}'].fillna(df['{col}'].median())"
        elif 'category' in col_lower or 'type' in col_lower or 'status' in col_lower:
            return f"Consider imputing with mode: df['{col}'].fillna(df['{col}'].mode()[0])"
        else:
            return f"Consider imputing with a default value or using df['{col}'].fillna('Unknown')"
    
    def _calculate_scores(self, report: QualityReport, df: "pd.DataFrame") -> None:
        """Calculate quality scores."""
        total_cells = report.row_count * report.column_count
        
        # Completeness score (100 - missing%)
        missing_cells = df.isna().sum().sum()
        report.completeness_score = round(100 - (missing_cells / total_cells * 100), 1) if total_cells > 0 else 100
        
        # Uniqueness score (100 - duplicate%)
        dup_rows = df.duplicated().sum()
        report.uniqueness_score = round(100 - (dup_rows / report.row_count * 100), 1) if report.row_count > 0 else 100
        
        # Validity and consistency based on issues
        error_penalty = report.error_count * 5 + report.critical_count * 10
        warning_penalty = report.warning_count * 2
        
        report.validity_score = max(0, round(100 - error_penalty, 1))
        report.consistency_score = max(0, round(100 - warning_penalty, 1))
        
        # Overall score (weighted average)
        report.overall_score = round(
            report.completeness_score * 0.3 +
            report.uniqueness_score * 0.2 +
            report.validity_score * 0.3 +
            report.consistency_score * 0.2,
            1
        )