"""
Data Validators
===============
Rule-based validation engine for DataFrames.

Define custom validation rules and check data against them.
"""

import logging
import re
from typing import Dict, Any, Optional, List, Callable, Union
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


class RuleType(Enum):
    """Types of validation rules."""
    NOT_NULL = "not_null"
    UNIQUE = "unique"
    IN_RANGE = "in_range"
    IN_SET = "in_set"
    REGEX = "regex"
    CUSTOM = "custom"
    DATA_TYPE = "data_type"
    LENGTH = "length"
    FOREIGN_KEY = "foreign_key"
    EXPRESSION = "expression"


@dataclass
class ValidationRule:
    """A single validation rule."""
    name: str
    rule_type: str
    column: Optional[str] = None
    params: Dict[str, Any] = field(default_factory=dict)
    severity: str = "error"
    message: Optional[str] = None
    enabled: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ValidationResult:
    """Result of a single validation rule."""
    rule_name: str
    passed: bool
    column: Optional[str]
    message: str
    failed_count: int = 0
    failed_percent: float = 0.0
    failed_values: Optional[List[Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_name": self.rule_name,
            "passed": self.passed,
            "column": self.column,
            "message": self.message,
            "failed_count": self.failed_count,
            "failed_percent": self.failed_percent,
            "failed_values": self.failed_values[:10] if self.failed_values else None
        }


@dataclass
class ValidationReport:
    """Complete validation report."""
    dataset_name: str
    validated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    row_count: int = 0
    rules_count: int = 0
    passed_count: int = 0
    failed_count: int = 0
    pass_rate: float = 100.0
    results: List[ValidationResult] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "dataset_name": self.dataset_name,
            "validated_at": self.validated_at,
            "row_count": self.row_count,
            "rules_count": self.rules_count,
            "passed_count": self.passed_count,
            "failed_count": self.failed_count,
            "pass_rate": self.pass_rate,
            "results": [r.to_dict() for r in self.results]
        }


class DataValidator:
    """
    Rule-based data validator.
    
    Define validation rules and check DataFrames against them.
    Supports built-in rules and custom validation functions.
    """
    
    def __init__(self):
        """Initialize validator with empty ruleset."""
        self.rules: List[ValidationRule] = []
        self._custom_validators: Dict[str, Callable] = {}
    
    def add_rule(
        self,
        name: str,
        rule_type: Union[str, RuleType],
        column: Optional[str] = None,
        params: Optional[Dict[str, Any]] = None,
        severity: str = "error",
        message: Optional[str] = None
    ) -> "DataValidator":
        """
        Add a validation rule.
        
        Args:
            name: Rule name
            rule_type: Type of rule (RuleType enum or string)
            column: Column to validate (None for row-level rules)
            params: Rule parameters
            severity: 'error', 'warning', or 'info'
            message: Custom error message
            
        Returns:
            Self for chaining
        """
        if isinstance(rule_type, RuleType):
            rule_type = rule_type.value
        
        rule = ValidationRule(
            name=name,
            rule_type=rule_type,
            column=column,
            params=params or {},
            severity=severity,
            message=message
        )
        self.rules.append(rule)
        return self
    
    def add_not_null(self, column: str, name: Optional[str] = None) -> "DataValidator":
        """Add not-null rule for a column."""
        return self.add_rule(
            name=name or f"{column}_not_null",
            rule_type=RuleType.NOT_NULL,
            column=column,
            message=f"Column '{column}' must not contain null values"
        )
    
    def add_unique(self, column: str, name: Optional[str] = None) -> "DataValidator":
        """Add uniqueness rule for a column."""
        return self.add_rule(
            name=name or f"{column}_unique",
            rule_type=RuleType.UNIQUE,
            column=column,
            message=f"Column '{column}' must contain unique values"
        )
    
    def add_range(
        self,
        column: str,
        min_val: Optional[float] = None,
        max_val: Optional[float] = None,
        name: Optional[str] = None
    ) -> "DataValidator":
        """Add range check for numeric column."""
        params = {}
        if min_val is not None:
            params["min"] = min_val
        if max_val is not None:
            params["max"] = max_val
        
        return self.add_rule(
            name=name or f"{column}_range",
            rule_type=RuleType.IN_RANGE,
            column=column,
            params=params,
            message=f"Column '{column}' values must be in range [{min_val}, {max_val}]"
        )
    
    def add_in_set(
        self,
        column: str,
        valid_values: List[Any],
        name: Optional[str] = None
    ) -> "DataValidator":
        """Add set membership check."""
        return self.add_rule(
            name=name or f"{column}_in_set",
            rule_type=RuleType.IN_SET,
            column=column,
            params={"values": valid_values},
            message=f"Column '{column}' must contain values from: {valid_values[:5]}..."
        )
    
    def add_regex(
        self,
        column: str,
        pattern: str,
        name: Optional[str] = None
    ) -> "DataValidator":
        """Add regex pattern check."""
        return self.add_rule(
            name=name or f"{column}_regex",
            rule_type=RuleType.REGEX,
            column=column,
            params={"pattern": pattern},
            message=f"Column '{column}' must match pattern: {pattern}"
        )
    
    def add_length(
        self,
        column: str,
        min_len: Optional[int] = None,
        max_len: Optional[int] = None,
        name: Optional[str] = None
    ) -> "DataValidator":
        """Add string length check."""
        params = {}
        if min_len is not None:
            params["min"] = min_len
        if max_len is not None:
            params["max"] = max_len
        
        return self.add_rule(
            name=name or f"{column}_length",
            rule_type=RuleType.LENGTH,
            column=column,
            params=params,
            message=f"Column '{column}' string length must be in range [{min_len}, {max_len}]"
        )
    
    def add_data_type(
        self,
        column: str,
        expected_type: str,
        name: Optional[str] = None
    ) -> "DataValidator":
        """Add data type check."""
        return self.add_rule(
            name=name or f"{column}_type",
            rule_type=RuleType.DATA_TYPE,
            column=column,
            params={"type": expected_type},
            message=f"Column '{column}' must be of type {expected_type}"
        )
    
    def add_expression(
        self,
        expression: str,
        name: str,
        message: Optional[str] = None
    ) -> "DataValidator":
        """
        Add expression-based validation.
        
        Expression should be a valid pandas query string.
        Example: "price > 0 and quantity >= 1"
        """
        return self.add_rule(
            name=name,
            rule_type=RuleType.EXPRESSION,
            params={"expression": expression},
            message=message or f"Expression failed: {expression}"
        )
    
    def add_custom(
        self,
        name: str,
        validator_func: Callable[["pd.DataFrame"], "pd.Series"],
        column: Optional[str] = None,
        message: Optional[str] = None
    ) -> "DataValidator":
        """
        Add custom validation function.
        
        Args:
            name: Rule name
            validator_func: Function that takes DataFrame and returns boolean Series
                           True = valid, False = invalid
            column: Column being validated (for reporting)
            message: Custom error message
        """
        self._custom_validators[name] = validator_func
        return self.add_rule(
            name=name,
            rule_type=RuleType.CUSTOM,
            column=column,
            message=message or f"Custom validation '{name}' failed"
        )
    
    def validate(
        self,
        df: "pd.DataFrame",
        name: str = "dataset",
        fail_fast: bool = False
    ) -> ValidationReport:
        """
        Validate DataFrame against all rules.
        
        Args:
            df: DataFrame to validate
            name: Dataset name
            fail_fast: Stop on first failure
            
        Returns:
            ValidationReport with all results
        """
        if not HAS_PANDAS:
            raise ImportError("pandas is required for validation")
        
        logger.info(f"Validating '{name}' with {len(self.rules)} rules")
        
        report = ValidationReport(
            dataset_name=name,
            row_count=len(df),
            rules_count=len(self.rules)
        )
        
        for rule in self.rules:
            if not rule.enabled:
                continue
            
            try:
                result = self._validate_rule(df, rule)
                report.results.append(result)
                
                if result.passed:
                    report.passed_count += 1
                else:
                    report.failed_count += 1
                    if fail_fast:
                        break
                        
            except Exception as e:
                logger.error(f"Rule '{rule.name}' failed: {e}")
                report.results.append(ValidationResult(
                    rule_name=rule.name,
                    passed=False,
                    column=rule.column,
                    message=f"Rule execution error: {str(e)}"
                ))
                report.failed_count += 1
        
        # Calculate pass rate
        total = report.passed_count + report.failed_count
        report.pass_rate = round(report.passed_count / total * 100, 1) if total > 0 else 100.0
        
        logger.info(f"  Validation complete: {report.passed_count}/{total} rules passed ({report.pass_rate}%)")
        
        return report
    
    def _validate_rule(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate a single rule."""
        
        validators = {
            RuleType.NOT_NULL.value: self._validate_not_null,
            RuleType.UNIQUE.value: self._validate_unique,
            RuleType.IN_RANGE.value: self._validate_range,
            RuleType.IN_SET.value: self._validate_in_set,
            RuleType.REGEX.value: self._validate_regex,
            RuleType.LENGTH.value: self._validate_length,
            RuleType.DATA_TYPE.value: self._validate_data_type,
            RuleType.EXPRESSION.value: self._validate_expression,
            RuleType.CUSTOM.value: self._validate_custom,
        }
        
        validator = validators.get(rule.rule_type)
        if validator:
            return validator(df, rule)
        else:
            return ValidationResult(
                rule_name=rule.name,
                passed=False,
                column=rule.column,
                message=f"Unknown rule type: {rule.rule_type}"
            )
    
    def _validate_not_null(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate not-null rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        null_mask = df[col].isna()
        failed_count = null_mask.sum()
        
        return ValidationResult(
            rule_name=rule.name,
            passed=failed_count == 0,
            column=col,
            message=rule.message or f"Found {failed_count} null values in '{col}'",
            failed_count=int(failed_count),
            failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0
        )
    
    def _validate_unique(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate uniqueness rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        dup_mask = df[col].duplicated(keep=False)
        failed_count = dup_mask.sum()
        
        # Get sample of duplicate values
        failed_values = None
        if failed_count > 0:
            failed_values = df.loc[dup_mask, col].head(10).tolist()
        
        return ValidationResult(
            rule_name=rule.name,
            passed=failed_count == 0,
            column=col,
            message=rule.message or f"Found {failed_count} duplicate values in '{col}'",
            failed_count=int(failed_count),
            failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0,
            failed_values=failed_values
        )
    
    def _validate_range(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate range rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        min_val = rule.params.get("min")
        max_val = rule.params.get("max")
        
        series = df[col].dropna()
        
        out_of_range = pd.Series([False] * len(series), index=series.index)
        if min_val is not None:
            out_of_range |= (series < min_val)
        if max_val is not None:
            out_of_range |= (series > max_val)
        
        failed_count = out_of_range.sum()
        failed_values = series[out_of_range].head(10).tolist() if failed_count > 0 else None
        
        return ValidationResult(
            rule_name=rule.name,
            passed=failed_count == 0,
            column=col,
            message=rule.message or f"Found {failed_count} values outside range [{min_val}, {max_val}]",
            failed_count=int(failed_count),
            failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0,
            failed_values=failed_values
        )
    
    def _validate_in_set(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate set membership rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        valid_values = set(rule.params.get("values", []))
        series = df[col].dropna()
        
        invalid_mask = ~series.isin(valid_values)
        failed_count = invalid_mask.sum()
        failed_values = series[invalid_mask].unique()[:10].tolist() if failed_count > 0 else None
        
        return ValidationResult(
            rule_name=rule.name,
            passed=failed_count == 0,
            column=col,
            message=rule.message or f"Found {failed_count} values not in allowed set",
            failed_count=int(failed_count),
            failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0,
            failed_values=failed_values
        )
    
    def _validate_regex(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate regex pattern rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        pattern = rule.params.get("pattern", "")
        series = df[col].dropna().astype(str)
        
        matches = series.str.match(pattern)
        failed_count = (~matches).sum()
        failed_values = series[~matches].head(10).tolist() if failed_count > 0 else None
        
        return ValidationResult(
            rule_name=rule.name,
            passed=failed_count == 0,
            column=col,
            message=rule.message or f"Found {failed_count} values not matching pattern",
            failed_count=int(failed_count),
            failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0,
            failed_values=failed_values
        )
    
    def _validate_length(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate string length rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        min_len = rule.params.get("min")
        max_len = rule.params.get("max")
        
        series = df[col].dropna().astype(str)
        lengths = series.str.len()
        
        invalid_mask = pd.Series([False] * len(lengths), index=lengths.index)
        if min_len is not None:
            invalid_mask |= (lengths < min_len)
        if max_len is not None:
            invalid_mask |= (lengths > max_len)
        
        failed_count = invalid_mask.sum()
        
        return ValidationResult(
            rule_name=rule.name,
            passed=failed_count == 0,
            column=col,
            message=rule.message or f"Found {failed_count} strings with invalid length",
            failed_count=int(failed_count),
            failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0
        )
    
    def _validate_data_type(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate data type rule."""
        col = rule.column
        if col not in df.columns:
            return ValidationResult(
                rule_name=rule.name, passed=False, column=col,
                message=f"Column '{col}' not found"
            )
        
        expected_type = rule.params.get("type", "").lower()
        actual_type = str(df[col].dtype).lower()
        
        type_matches = {
            "numeric": "int" in actual_type or "float" in actual_type,
            "integer": "int" in actual_type,
            "float": "float" in actual_type,
            "string": "object" in actual_type or "string" in actual_type,
            "datetime": "datetime" in actual_type,
            "boolean": "bool" in actual_type,
            "category": "category" in actual_type
        }
        
        passed = type_matches.get(expected_type, expected_type in actual_type)
        
        return ValidationResult(
            rule_name=rule.name,
            passed=passed,
            column=col,
            message=rule.message or f"Column '{col}' type is {actual_type}, expected {expected_type}"
        )
    
    def _validate_expression(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate expression rule."""
        expression = rule.params.get("expression", "")
        
        try:
            valid_mask = df.eval(expression)
            failed_count = (~valid_mask).sum()
            
            return ValidationResult(
                rule_name=rule.name,
                passed=failed_count == 0,
                column=None,
                message=rule.message or f"Expression validation failed for {failed_count} rows",
                failed_count=int(failed_count),
                failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0
            )
        except Exception as e:
            return ValidationResult(
                rule_name=rule.name,
                passed=False,
                column=None,
                message=f"Expression error: {str(e)}"
            )
    
    def _validate_custom(self, df: "pd.DataFrame", rule: ValidationRule) -> ValidationResult:
        """Validate custom rule."""
        validator_func = self._custom_validators.get(rule.name)
        
        if not validator_func:
            return ValidationResult(
                rule_name=rule.name,
                passed=False,
                column=rule.column,
                message=f"Custom validator '{rule.name}' not found"
            )
        
        try:
            valid_mask = validator_func(df)
            failed_count = (~valid_mask).sum()
            
            return ValidationResult(
                rule_name=rule.name,
                passed=failed_count == 0,
                column=rule.column,
                message=rule.message or f"Custom validation failed for {failed_count} rows",
                failed_count=int(failed_count),
                failed_percent=round(failed_count / len(df) * 100, 2) if len(df) > 0 else 0
            )
        except Exception as e:
            return ValidationResult(
                rule_name=rule.name,
                passed=False,
                column=rule.column,
                message=f"Custom validator error: {str(e)}"
            )
    
    def to_dict(self) -> Dict[str, Any]:
        """Export rules as dictionary."""
        return {
            "rules": [rule.to_dict() for rule in self.rules]
        }
    
    def from_dict(self, rules_dict: Dict[str, Any]) -> "DataValidator":
        """Load rules from dictionary."""
        self.rules = []
        for rule_data in rules_dict.get("rules", []):
            self.rules.append(ValidationRule(**rule_data))
        return self
    
    def clear_rules(self) -> "DataValidator":
        """Clear all rules."""
        self.rules = []
        self._custom_validators = {}
        return self


# Pre-built validators for common scenarios
def create_ecommerce_validator() -> DataValidator:
    """Create validator for e-commerce data."""
    validator = DataValidator()
    
    # Common e-commerce rules
    validator.add_not_null("order_id")
    validator.add_unique("order_id")
    validator.add_range("price", min_val=0)
    validator.add_range("quantity", min_val=1)
    validator.add_in_set("order_status", ["pending", "processing", "shipped", "delivered", "cancelled"])
    validator.add_regex("email", r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$')
    
    return validator


def create_financial_validator() -> DataValidator:
    """Create validator for financial data."""
    validator = DataValidator()
    
    # Common financial rules
    validator.add_not_null("transaction_id")
    validator.add_unique("transaction_id")
    validator.add_range("amount", min_val=0)
    validator.add_in_set("currency", ["USD", "EUR", "GBP", "JPY", "CNY"])
    validator.add_data_type("transaction_date", "datetime")
    
    return validator