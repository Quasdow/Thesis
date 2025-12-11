"""
Report Generator
================
Generate formatted data quality reports.

Outputs in multiple formats: Markdown, HTML, JSON.
"""

import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path

from .profiler import DatasetProfile
from .quality_checker import QualityReport
from .validators import ValidationReport

logger = logging.getLogger(__name__)


class ReportGenerator:
    """
    Generate formatted data quality reports.
    
    Supports multiple output formats and customizable templates.
    """
    
    def __init__(self, output_dir: Optional[str] = None):
        """
        Initialize report generator.
        
        Args:
            output_dir: Default output directory for reports
        """
        self.output_dir = Path(output_dir) if output_dir else None
    
    def generate_profile_report(
        self,
        profile: DatasetProfile,
        format: str = "markdown",
        include_samples: bool = True
    ) -> str:
        """
        Generate profile report.
        
        Args:
            profile: DatasetProfile object
            format: Output format ('markdown', 'html', 'json')
            include_samples: Include sample values in report
            
        Returns:
            Formatted report string
        """
        if format == "json":
            return json.dumps(profile.to_dict(), indent=2, default=str)
        elif format == "html":
            return self._profile_to_html(profile, include_samples)
        else:
            return self._profile_to_markdown(profile, include_samples)
    
    def generate_quality_report(
        self,
        report: QualityReport,
        format: str = "markdown"
    ) -> str:
        """
        Generate quality check report.
        
        Args:
            report: QualityReport object
            format: Output format ('markdown', 'html', 'json')
            
        Returns:
            Formatted report string
        """
        if format == "json":
            return json.dumps(report.to_dict(), indent=2, default=str)
        elif format == "html":
            return self._quality_to_html(report)
        else:
            return self._quality_to_markdown(report)
    
    def generate_validation_report(
        self,
        report: ValidationReport,
        format: str = "markdown"
    ) -> str:
        """
        Generate validation report.
        
        Args:
            report: ValidationReport object
            format: Output format ('markdown', 'html', 'json')
            
        Returns:
            Formatted report string
        """
        if format == "json":
            return json.dumps(report.to_dict(), indent=2, default=str)
        elif format == "html":
            return self._validation_to_html(report)
        else:
            return self._validation_to_markdown(report)
    
    def generate_combined_report(
        self,
        profile: Optional[DatasetProfile] = None,
        quality: Optional[QualityReport] = None,
        validation: Optional[ValidationReport] = None,
        format: str = "markdown"
    ) -> str:
        """
        Generate combined report with all analyses.
        
        Args:
            profile: DatasetProfile object (optional)
            quality: QualityReport object (optional)
            validation: ValidationReport object (optional)
            format: Output format
            
        Returns:
            Combined formatted report
        """
        if format == "json":
            combined = {
                "generated_at": datetime.now().isoformat(),
                "profile": profile.to_dict() if profile else None,
                "quality": quality.to_dict() if quality else None,
                "validation": validation.to_dict() if validation else None
            }
            return json.dumps(combined, indent=2, default=str)
        
        sections = []
        
        if profile:
            sections.append(self._profile_to_markdown(profile, include_samples=False))
        
        if quality:
            sections.append(self._quality_to_markdown(quality))
        
        if validation:
            sections.append(self._validation_to_markdown(validation))
        
        return "\n\n---\n\n".join(sections)
    
    def _profile_to_markdown(self, profile: DatasetProfile, include_samples: bool = True) -> str:
        """Convert profile to markdown."""
        lines = [
            f"# Data Profile: {profile.name}",
            "",
            f"**Profiled at:** {profile.profiled_at}",
            "",
            "## Overview",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Rows | {profile.row_count:,} |",
            f"| Columns | {profile.column_count} |",
            f"| Memory | {profile.memory_usage_mb:.2f} MB |",
            f"| Missing Values | {profile.total_missing_percent:.1f}% |",
            f"| Duplicate Rows | {profile.duplicate_rows:,} ({profile.duplicate_percent:.1f}%) |",
            "",
            "### Column Types",
            "",
            f"| Type | Count |",
            f"|------|-------|",
            f"| Numeric | {profile.numeric_columns} |",
            f"| String | {profile.string_columns} |",
            f"| Datetime | {profile.datetime_columns} |",
            f"| Boolean | {profile.boolean_columns} |",
            f"| Other | {profile.other_columns} |",
        ]
        
        # Warnings
        if profile.warnings:
            lines.extend([
                "",
                "## Warnings",
                ""
            ])
            for warning in profile.warnings:
                lines.append(f"- {warning}")
        
        # Column details
        lines.extend([
            "",
            "## Column Details",
            ""
        ])
        
        for col_name, col in profile.columns.items():
            lines.extend([
                f"### {col_name}",
                "",
                f"- **Type:** {col.dtype}",
                f"- **Semantic Type:** {col.semantic_type or 'unknown'}",
                f"- **Missing:** {col.missing_count:,} ({col.missing_percent:.1f}%)",
                f"- **Unique:** {col.unique_count:,} ({col.unique_percent:.1f}%)"
            ])
            
            # Numeric stats
            if col.mean is not None:
                lines.extend([
                    f"- **Mean:** {col.mean:.4f}",
                    f"- **Std:** {col.std:.4f}",
                    f"- **Min:** {col.min}",
                    f"- **Max:** {col.max}",
                    f"- **Median:** {col.median}"
                ])
            
            # String stats
            if col.avg_length is not None:
                lines.extend([
                    f"- **Avg Length:** {col.avg_length:.1f}",
                    f"- **Min Length:** {col.min_length}",
                    f"- **Max Length:** {col.max_length}"
                ])
            
            # Date stats
            if col.min_date is not None:
                lines.extend([
                    f"- **Min Date:** {col.min_date}",
                    f"- **Max Date:** {col.max_date}",
                    f"- **Date Range:** {col.date_range_days} days"
                ])
            
            # Top values
            if include_samples and col.top_values:
                lines.extend([
                    "",
                    "**Top Values:**",
                    ""
                ])
                for tv in col.top_values[:5]:
                    lines.append(f"- `{tv['value']}`: {tv['count']:,} ({tv['percent']:.1f}%)")
            
            lines.append("")
        
        return "\n".join(lines)
    
    def _quality_to_markdown(self, report: QualityReport) -> str:
        """Convert quality report to markdown."""
        # Score emoji
        def score_emoji(score):
            if score >= 90: return "[OK]"
            elif score >= 70: return "[!]"
            else: return "[X]"
        
        lines = [
            f"# Data Quality Report: {report.dataset_name}",
            "",
            f"**Checked at:** {report.checked_at}",
            "",
            "## Quality Scores",
            "",
            f"| Dimension | Score | Status |",
            f"|-----------|-------|--------|",
            f"| Overall | {report.overall_score:.1f} | {score_emoji(report.overall_score)} |",
            f"| Completeness | {report.completeness_score:.1f} | {score_emoji(report.completeness_score)} |",
            f"| Uniqueness | {report.uniqueness_score:.1f} | {score_emoji(report.uniqueness_score)} |",
            f"| Validity | {report.validity_score:.1f} | {score_emoji(report.validity_score)} |",
            f"| Consistency | {report.consistency_score:.1f} | {score_emoji(report.consistency_score)} |",
            "",
            "## Summary",
            "",
            f"- **Rows:** {report.row_count:,}",
            f"- **Columns:** {report.column_count}",
            f"- **Issues Found:** {len(report.issues)}",
            f"  - Critical: {report.critical_count}",
            f"  - Errors: {report.error_count}",
            f"  - Warnings: {report.warning_count}",
            f"  - Info: {report.info_count}",
        ]
        
        # Issues by severity
        if report.issues:
            lines.extend([
                "",
                "## Issues",
                ""
            ])
            
            # Group by severity
            for severity in ["critical", "error", "warning", "info"]:
                severity_issues = [i for i in report.issues if i.severity == severity]
                if severity_issues:
                    lines.extend([
                        f"### {severity.title()} ({len(severity_issues)})",
                        ""
                    ])
                    for issue in severity_issues:
                        col_info = f" - Column: `{issue.column}`" if issue.column else ""
                        lines.append(f"- **{issue.issue_type}**{col_info}")
                        lines.append(f"  - {issue.message}")
                        if issue.suggestion:
                            lines.append(f"  - *Suggestion:* {issue.suggestion}")
                    lines.append("")
        
        return "\n".join(lines)
    
    def _validation_to_markdown(self, report: ValidationReport) -> str:
        """Convert validation report to markdown."""
        lines = [
            f"# Validation Report: {report.dataset_name}",
            "",
            f"**Validated at:** {report.validated_at}",
            "",
            "## Summary",
            "",
            f"| Metric | Value |",
            f"|--------|-------|",
            f"| Rows Checked | {report.row_count:,} |",
            f"| Rules Applied | {report.rules_count} |",
            f"| Passed | {report.passed_count} |",
            f"| Failed | {report.failed_count} |",
            f"| Pass Rate | {report.pass_rate:.1f}% |",
            "",
            "## Results",
            ""
        ]
        
        # Passed rules
        passed = [r for r in report.results if r.passed]
        if passed:
            lines.extend([
                "### Passed Rules",
                ""
            ])
            for result in passed:
                col_info = f" (`{result.column}`)" if result.column else ""
                lines.append(f"- [OK] {result.rule_name}{col_info}")
            lines.append("")
        
        # Failed rules
        failed = [r for r in report.results if not r.passed]
        if failed:
            lines.extend([
                "### Failed Rules",
                ""
            ])
            for result in failed:
                col_info = f" (`{result.column}`)" if result.column else ""
                lines.append(f"- [X] **{result.rule_name}**{col_info}")
                lines.append(f"  - {result.message}")
                if result.failed_count > 0:
                    lines.append(f"  - Failed rows: {result.failed_count:,} ({result.failed_percent:.1f}%)")
                if result.failed_values:
                    values_str = ", ".join(str(v) for v in result.failed_values[:5])
                    lines.append(f"  - Sample values: {values_str}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _profile_to_html(self, profile: DatasetProfile, include_samples: bool = True) -> str:
        """Convert profile to HTML."""
        # Simple HTML template
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Data Profile: {profile.name}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #4CAF50; color: white; }}
        tr:nth-child(even) {{ background-color: #f2f2f2; }}
        .warning {{ color: #ff9800; }}
        .error {{ color: #f44336; }}
        .success {{ color: #4CAF50; }}
        h1 {{ color: #333; }}
        h2 {{ color: #666; border-bottom: 2px solid #4CAF50; padding-bottom: 5px; }}
    </style>
</head>
<body>
    <h1>Data Profile: {profile.name}</h1>
    <p><strong>Profiled at:</strong> {profile.profiled_at}</p>
    
    <h2>Overview</h2>
    <table>
        <tr><th>Metric</th><th>Value</th></tr>
        <tr><td>Rows</td><td>{profile.row_count:,}</td></tr>
        <tr><td>Columns</td><td>{profile.column_count}</td></tr>
        <tr><td>Memory</td><td>{profile.memory_usage_mb:.2f} MB</td></tr>
        <tr><td>Missing Values</td><td>{profile.total_missing_percent:.1f}%</td></tr>
        <tr><td>Duplicate Rows</td><td>{profile.duplicate_rows:,} ({profile.duplicate_percent:.1f}%)</td></tr>
    </table>
    
    <h2>Column Types</h2>
    <table>
        <tr><th>Type</th><th>Count</th></tr>
        <tr><td>Numeric</td><td>{profile.numeric_columns}</td></tr>
        <tr><td>String</td><td>{profile.string_columns}</td></tr>
        <tr><td>Datetime</td><td>{profile.datetime_columns}</td></tr>
        <tr><td>Boolean</td><td>{profile.boolean_columns}</td></tr>
        <tr><td>Other</td><td>{profile.other_columns}</td></tr>
    </table>
"""
        
        if profile.warnings:
            html += """
    <h2>Warnings</h2>
    <ul class="warning">
"""
            for warning in profile.warnings:
                html += f"        <li>{warning}</li>\n"
            html += "    </ul>\n"
        
        html += """
</body>
</html>
"""
        return html
    
    def _quality_to_html(self, report: QualityReport) -> str:
        """Convert quality report to HTML."""
        def score_class(score):
            if score >= 90: return "success"
            elif score >= 70: return "warning"
            else: return "error"
        
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Quality Report: {report.dataset_name}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #2196F3; color: white; }}
        .success {{ color: #4CAF50; }}
        .warning {{ color: #ff9800; }}
        .error {{ color: #f44336; }}
        .score {{ font-size: 24px; font-weight: bold; }}
    </style>
</head>
<body>
    <h1>Data Quality Report: {report.dataset_name}</h1>
    <p><strong>Checked at:</strong> {report.checked_at}</p>
    
    <h2>Quality Scores</h2>
    <table>
        <tr><th>Dimension</th><th>Score</th></tr>
        <tr><td>Overall</td><td class="{score_class(report.overall_score)} score">{report.overall_score:.1f}</td></tr>
        <tr><td>Completeness</td><td class="{score_class(report.completeness_score)}">{report.completeness_score:.1f}</td></tr>
        <tr><td>Uniqueness</td><td class="{score_class(report.uniqueness_score)}">{report.uniqueness_score:.1f}</td></tr>
        <tr><td>Validity</td><td class="{score_class(report.validity_score)}">{report.validity_score:.1f}</td></tr>
        <tr><td>Consistency</td><td class="{score_class(report.consistency_score)}">{report.consistency_score:.1f}</td></tr>
    </table>
    
    <h2>Issues ({len(report.issues)})</h2>
    <table>
        <tr><th>Severity</th><th>Type</th><th>Column</th><th>Message</th></tr>
"""
        for issue in report.issues:
            severity_class = issue.severity if issue.severity in ['warning', 'error'] else ''
            html += f"""        <tr class="{severity_class}">
            <td>{issue.severity}</td>
            <td>{issue.issue_type}</td>
            <td>{issue.column or '-'}</td>
            <td>{issue.message}</td>
        </tr>
"""
        
        html += """    </table>
</body>
</html>
"""
        return html
    
    def _validation_to_html(self, report: ValidationReport) -> str:
        """Convert validation report to HTML."""
        html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Validation Report: {report.dataset_name}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
        th {{ background-color: #9C27B0; color: white; }}
        .passed {{ background-color: #E8F5E9; }}
        .failed {{ background-color: #FFEBEE; }}
    </style>
</head>
<body>
    <h1>Validation Report: {report.dataset_name}</h1>
    <p><strong>Validated at:</strong> {report.validated_at}</p>
    <p><strong>Pass Rate:</strong> {report.pass_rate:.1f}% ({report.passed_count}/{report.rules_count})</p>
    
    <h2>Results</h2>
    <table>
        <tr><th>Status</th><th>Rule</th><th>Column</th><th>Message</th></tr>
"""
        for result in report.results:
            status = "[OK]" if result.passed else "[X]"
            row_class = "passed" if result.passed else "failed"
            html += f"""        <tr class="{row_class}">
            <td>{status}</td>
            <td>{result.rule_name}</td>
            <td>{result.column or '-'}</td>
            <td>{result.message}</td>
        </tr>
"""
        
        html += """    </table>
</body>
</html>
"""
        return html
    
    def save_report(
        self,
        content: str,
        filename: str,
        output_dir: Optional[str] = None
    ) -> str:
        """
        Save report to file.
        
        Args:
            content: Report content
            filename: Output filename
            output_dir: Output directory (overrides default)
            
        Returns:
            Full path to saved file
        """
        dir_path = Path(output_dir) if output_dir else self.output_dir
        if not dir_path:
            dir_path = Path(".")
        
        dir_path.mkdir(parents=True, exist_ok=True)
        
        file_path = dir_path / filename
        file_path.write_text(content, encoding='utf-8')
        
        logger.info(f"Report saved to: {file_path}")
        return str(file_path)