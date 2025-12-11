"""
Tool 2: query_multi_source
==========================
Purpose: Solve Limitation #2 - Multi-Source Orchestration

Provides formatting and validation utilities for multi-source queries.
"""

from typing import Dict, List, Tuple
import json


def validate_query_parameters(
    query_description: str,
    sources: List[str],
    output_format: str
) -> Tuple[bool, str]:
    """
    Validate query parameters.
    
    Args:
        query_description: Query description
        sources: List of sources
        output_format: Output format
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    valid_sources = ['olist', 'retail']
    valid_formats = ['markdown', 'json', 'text']
    
    if not query_description or not query_description.strip():
        return False, "Query description is required"
    
    for source in sources:
        if source not in valid_sources:
            return False, f"Invalid source: {source}. Valid sources: {valid_sources}"
    
    if output_format not in valid_formats:
        return False, f"Invalid output format: {output_format}. Valid formats: {valid_formats}"
    
    return True, ""


def format_comparison_result(result: Dict, format_type: str = "markdown") -> str:
    """
    Format multi-source comparison result.
    
    Args:
        result: Comparison result dictionary
        format_type: Output format ('markdown', 'json', 'text')
    
    Returns:
        Formatted string
    """
    if format_type == "json":
        return json.dumps(result, indent=2, ensure_ascii=False)
    
    if format_type == "text":
        return _format_as_text(result)
    
    # Default: markdown
    return _format_as_markdown(result)


def _format_as_markdown(result: Dict) -> str:
    """Format as markdown."""
    output = "# Multi-Source Query Results\n\n"
    
    # Olist Results
    if 'olist' in result:
        output += "## 🇧🇷 Olist (Brazilian E-Commerce)\n\n"
        
        if isinstance(result['olist'], dict) and 'error' in result['olist']:
            output += f"⚠️ **Error:** {result['olist']['error']}\n\n"
        else:
            output += "| Rank | Category | Revenue (USD) | Orders | Items |\n"
            output += "|------|----------|--------------|--------|-------|\n"
            
            for i, row in enumerate(result['olist'], 1):
                output += f"| {i} | {row['category']} | ${row['revenue_usd']:,.2f} | {row['order_count']:,} | {row['item_count']:,} |\n"
            
            # Total
            total_revenue = sum(r['revenue_usd'] for r in result['olist'])
            total_orders = sum(r['order_count'] for r in result['olist'])
            output += f"\n**Total:** ${total_revenue:,.2f} from {total_orders:,} orders\n\n"
    
    # Retail Results
    if 'retail' in result:
        output += "## 🇺🇸 Retail (US E-Commerce)\n\n"
        
        if isinstance(result['retail'], dict) and 'error' in result['retail']:
            output += f"⚠️ **Error:** {result['retail']['error']}\n\n"
        else:
            output += "| Rank | Category | Revenue (USD) | Orders | Items |\n"
            output += "|------|----------|--------------|--------|-------|\n"
            
            for i, row in enumerate(result['retail'], 1):
                output += f"| {i} | {row['category']} | ${row['revenue_usd']:,.2f} | {row['order_count']:,} | {row['item_count']:,} |\n"
            
            # Total
            total_revenue = sum(r['revenue_usd'] for r in result['retail'])
            total_orders = sum(r['order_count'] for r in result['retail'])
            output += f"\n**Total:** ${total_revenue:,.2f} from {total_orders:,} orders\n\n"
    
    # Comparison
    if 'comparison' in result:
        output += "## 📊 Comparison Summary\n\n"
        comp = result['comparison']
        
        output += f"- **Olist Categories:** {comp.get('olist_categories', 0)}\n"
        output += f"- **Retail Categories:** {comp.get('retail_categories', 0)}\n"
        output += f"- **Common Categories:** {comp.get('common_categories', 0)}\n"
        output += f"- **Category Overlap:** {comp.get('overlap_percentage', 0):.1f}%\n"
        output += f"- **Olist Total Revenue:** ${comp.get('olist_total_revenue', 0):,.2f}\n"
        output += f"- **Retail Total Revenue:** ${comp.get('retail_total_revenue', 0):,.2f}\n"
        output += f"- **Revenue Ratio (Olist/Retail):** {comp.get('revenue_ratio', 0):.2f}x\n"
    
    return output


def _format_as_text(result: Dict) -> str:
    """Format as plain text."""
    lines = ["Multi-Source Query Results", "=" * 40]
    
    if 'olist' in result and not isinstance(result['olist'], dict):
        lines.append("\nOlist (Brazilian E-Commerce):")
        lines.append("-" * 30)
        for i, row in enumerate(result['olist'], 1):
            lines.append(f"{i}. {row['category']}: ${row['revenue_usd']:,.2f}")
    
    if 'retail' in result and not isinstance(result['retail'], dict):
        lines.append("\nRetail (US E-Commerce):")
        lines.append("-" * 30)
        for i, row in enumerate(result['retail'], 1):
            lines.append(f"{i}. {row['category']}: ${row['revenue_usd']:,.2f}")
    
    if 'comparison' in result:
        lines.append("\nComparison:")
        lines.append("-" * 30)
        comp = result['comparison']
        lines.append(f"Common categories: {comp.get('common_categories', 0)}")
        lines.append(f"Overlap: {comp.get('overlap_percentage', 0):.1f}%")
    
    return "\n".join(lines)
