"""
Enhanced Multi-Source Coordinator with Dynamic Source Registration

Purpose: Coordinate queries across dynamically registered data sources
- Support for dynamically registered sources
- Unified query interface across all source types
- Cross-source joins and comparisons
- Currency and unit normalization
- Query optimization

Author: MCP Analytics Server
Version: 2.4.1 (Fixed single-file CSV handling)
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Union, Tuple
from dataclasses import dataclass
from datetime import datetime
import logging
import asyncio
from concurrent.futures import ThreadPoolExecutor

# Try relative import first, then absolute import for flexibility
try:
    from .source_registry import (
        SourceRegistry, 
        SourceType, 
        SourceStatus,
        get_registry
    )
    from .source_connectors import (
        ConnectorFactory,
        DataConnector,
        get_factory
    )
except ImportError:
    from source_registry import (
        SourceRegistry, 
        SourceType, 
        SourceStatus,
        get_registry
    )
    from source_connectors import (
        ConnectorFactory,
        DataConnector,
        get_factory
    )

logger = logging.getLogger(__name__)


@dataclass
class QueryResult:
    """Result from a single source query"""
    source_name: str
    data: pd.DataFrame
    execution_time: float
    row_count: int
    columns: List[str]
    success: bool
    error: Optional[str] = None
    metadata: Dict[str, Any] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source_name,
            "success": self.success,
            "row_count": self.row_count,
            "columns": self.columns,
            "execution_time": f"{self.execution_time:.3f}s",
            "error": self.error,
            "metadata": self.metadata or {}
        }


@dataclass
class MultiSourceResult:
    """Combined result from multiple source queries"""
    results: Dict[str, QueryResult]
    combined_data: Optional[pd.DataFrame]
    total_execution_time: float
    sources_queried: List[str]
    successful_sources: List[str]
    failed_sources: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "sources_queried": self.sources_queried,
            "successful_sources": self.successful_sources,
            "failed_sources": self.failed_sources,
            "total_execution_time": f"{self.total_execution_time:.3f}s",
            "results": {name: r.to_dict() for name, r in self.results.items()},
            "combined_row_count": len(self.combined_data) if self.combined_data is not None else 0
        }


class EnhancedMultiSourceCoordinator:
    """
    Enhanced Multi-Source Coordinator with dynamic source support.
    
    Features:
    - Dynamic source registration via SourceRegistry
    - Parallel query execution
    - Cross-source comparisons
    - Data normalization (currency, units)
    - Query optimization
    """
    
    def __init__(
        self, 
        registry: Optional[SourceRegistry] = None,
        factory: Optional[ConnectorFactory] = None
    ):
        self.registry = registry or get_registry()
        self.factory = factory or get_factory()
        self._executor = ThreadPoolExecutor(max_workers=4)
        
        # Currency conversion rates (example)
        self.currency_rates = {
            'BRL': 0.20,   # BRL to USD
            'EUR': 1.10,   # EUR to USD
            'GBP': 1.27,   # GBP to USD
            'USD': 1.00
        }
        
        logger.info("EnhancedMultiSourceCoordinator initialized")
    
    # =========================================================================
    # Source Management
    # =========================================================================
    
    def list_available_sources(
        self, 
        source_type: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """List all available sources with optional type filter"""
        return self.registry.list_sources(source_type=source_type)
    
    def get_source_schema(self, source_name: str) -> Dict[str, Any]:
        """Get schema for a specific source"""
        return self.factory.get_schema(source_name)
    
    def register_source(
        self,
        name: str,
        source_type: str,
        connection_params: Dict[str, Any],
        description: str = "",
        tags: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Register a new source dynamically"""
        return self.registry.register(
            name=name,
            source_type=source_type,
            connection_params=connection_params,
            description=description,
            tags=tags
        )
    
    def unregister_source(self, name: str) -> Dict[str, Any]:
        """Unregister a source"""
        return self.registry.unregister(name)
    
    # =========================================================================
    # Query Execution
    # =========================================================================
    
    def query_source(
        self,
        source_name: str,
        query_params: Dict[str, Any]
    ) -> QueryResult:
        """Execute a query on a single source"""
        start_time = datetime.now()
        
        try:
            connector = self.factory.create(source_name)
            if not connector:
                return QueryResult(
                    source_name=source_name,
                    data=pd.DataFrame(),
                    execution_time=0,
                    row_count=0,
                    columns=[],
                    success=False,
                    error=f"Source '{source_name}' not found or could not connect"
                )
            
            # Execute query
            df = connector.query(query_params)
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return QueryResult(
                source_name=source_name,
                data=df,
                execution_time=execution_time,
                row_count=len(df),
                columns=list(df.columns),
                success=True,
                metadata=query_params
            )
            
        except Exception as e:
            logger.error(f"Query error on {source_name}: {e}")
            return QueryResult(
                source_name=source_name,
                data=pd.DataFrame(),
                execution_time=(datetime.now() - start_time).total_seconds(),
                row_count=0,
                columns=[],
                success=False,
                error=str(e)
            )
    
    async def query_sources_async(
        self,
        sources: List[str],
        query_params: Dict[str, Any],
        parallel: bool = True
    ) -> MultiSourceResult:
        """
        Execute queries on multiple sources.
        
        Args:
            sources: List of source names to query
            query_params: Query parameters (applied to all sources)
            parallel: Whether to execute in parallel
            
        Returns:
            MultiSourceResult with combined results
        """
        start_time = datetime.now()
        results: Dict[str, QueryResult] = {}
        
        if parallel:
            # Execute in parallel
            loop = asyncio.get_event_loop()
            tasks = []
            for source in sources:
                task = loop.run_in_executor(
                    self._executor,
                    self.query_source,
                    source,
                    query_params.copy()
                )
                tasks.append((source, task))
            
            for source, task in tasks:
                results[source] = await task
        else:
            # Execute sequentially
            for source in sources:
                results[source] = self.query_source(source, query_params)
        
        # Combine results
        successful = [name for name, r in results.items() if r.success]
        failed = [name for name, r in results.items() if not r.success]
        
        combined_data = None
        if successful:
            dfs = []
            for name in successful:
                df = results[name].data.copy()
                df['_source'] = name
                dfs.append(df)
            
            if dfs:
                # Try to concatenate if schemas are compatible
                try:
                    combined_data = pd.concat(dfs, ignore_index=True)
                except Exception as e:
                    logger.warning(f"Could not combine results: {e}")
                    # Return first successful result as combined
                    combined_data = dfs[0] if dfs else None
        
        total_time = (datetime.now() - start_time).total_seconds()
        
        return MultiSourceResult(
            results=results,
            combined_data=combined_data,
            total_execution_time=total_time,
            sources_queried=sources,
            successful_sources=successful,
            failed_sources=failed
        )
    
    def query_sources(
        self,
        sources: List[str],
        query_params: Dict[str, Any]
    ) -> MultiSourceResult:
        """Synchronous wrapper for query_sources_async"""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        
        return loop.run_until_complete(
            self.query_sources_async(sources, query_params)
        )
    
    # =========================================================================
    # Specialized Queries
    # =========================================================================
    
    def query_revenue_by_category(
        self,
        sources: Optional[List[str]] = None,
        top_n: int = 10,
        normalize_currency: bool = True,
        target_currency: str = 'USD'
    ) -> Dict[str, Any]:
        """
        Execute revenue by category analysis across multiple sources.
        
        This is a common analytical query that demonstrates multi-source
        coordination capabilities.
        """
        if sources is None:
            # Default to all registered sources
            sources = [s['name'] for s in self.registry.list_sources()]
        
        results = {}
        
        for source_name in sources:
            try:
                result = self._query_revenue_for_source(
                    source_name, 
                    top_n,
                    normalize_currency,
                    target_currency
                )
                results[source_name] = result
            except Exception as e:
                logger.error(f"Revenue query failed for {source_name}: {e}")
                results[source_name] = {"error": str(e)}
        
        # Combine results
        combined = self._combine_revenue_results(results, top_n)
        
        return {
            "sources": list(results.keys()),
            "by_source": results,
            "combined": combined,
            "currency": target_currency if normalize_currency else "mixed"
        }
    
    def _query_revenue_for_source(
        self,
        source_name: str,
        top_n: int,
        normalize_currency: bool,
        target_currency: str
    ) -> Dict[str, Any]:
        """Query revenue for a specific source"""
        source_info = self.registry.get(source_name)
        if not source_info:
            raise ValueError(f"Source '{source_name}' not found")
        
        source_type = source_info.config.source_type
        
        # Check if this is the full Olist dataset (has multiple tables)
        connector = self.factory.create(source_name)
        if not connector:
            raise ValueError(f"Cannot connect to {source_name}")
        
        tables = connector.get_tables()
        
        # Determine query strategy based on available tables
        if source_name == 'olist' and len(tables) > 1:
            # Full Olist dataset with multiple CSV files
            return self._query_olist_full_revenue(
                connector, source_name, top_n, normalize_currency, target_currency
            )
        elif source_type == SourceType.CSV:
            # Single CSV file or unknown CSV structure
            return self._query_csv_revenue(
                connector, source_name, top_n, normalize_currency, target_currency
            )
        elif source_type == SourceType.POSTGRESQL:
            return self._query_sql_revenue(source_name, top_n)
        elif source_type == SourceType.PARQUET:
            return self._query_parquet_revenue(
                connector, source_name, top_n, normalize_currency, target_currency
            )
        else:
            # Generic query
            return self._query_generic_revenue(connector, source_name, top_n)
    
    def _query_olist_full_revenue(
        self,
        connector: DataConnector,
        source_name: str,
        top_n: int,
        normalize_currency: bool,
        target_currency: str
    ) -> Dict[str, Any]:
        """Query revenue from full Olist dataset (multiple CSV files)"""
        try:
            # Load required tables
            order_items = connector.query({"table": "order_items"})
            products = connector.query({"table": "products"})
            translation = connector.query({"table": "category_translation"})
        except Exception as e:
            logger.warning(f"Full Olist query failed, trying single table: {e}")
            return self._query_csv_revenue(
                connector, source_name, top_n, normalize_currency, target_currency
            )
        
        # Merge datasets
        df = order_items.merge(products, on='product_id', how='left')
        
        # Translate categories if available
        if 'product_category_name' in df.columns and not translation.empty:
            df = df.merge(
                translation,
                on='product_category_name',
                how='left'
            )
            df['category'] = df['product_category_name_english'].fillna(
                df['product_category_name']
            )
        else:
            df['category'] = df.get('product_category_name', 'Unknown')
        
        # Calculate revenue
        df['revenue'] = df['price'] + df.get('freight_value', 0)
        
        # Normalize currency
        if normalize_currency:
            rate = self.currency_rates.get('BRL', 0.20)
            df['revenue'] = df['revenue'] * rate
        
        # Aggregate
        result = df.groupby('category').agg({
            'revenue': 'sum',
            'order_id': 'count'
        }).rename(columns={'order_id': 'order_count'})
        
        result = result.nlargest(top_n, 'revenue')
        
        return {
            "data": result.to_dict('index'),
            "total": result['revenue'].sum(),
            "currency": target_currency if normalize_currency else "BRL"
        }
    
    def _query_csv_revenue(
        self,
        connector: DataConnector,
        source_name: str,
        top_n: int,
        normalize_currency: bool,
        target_currency: str
    ) -> Dict[str, Any]:
        """Query revenue from a single CSV file with automatic column detection"""
        tables = connector.get_tables()
        if not tables:
            raise ValueError(f"No tables found in {source_name}")
        
        # Load the first (or only) table
        df = connector.query({"table": tables[0]})
        
        if df.empty:
            return {
                "data": {},
                "total": 0,
                "currency": target_currency,
                "note": "Empty dataset"
            }
        
        # Auto-detect columns
        columns_lower = {col.lower(): col for col in df.columns}
        
        # Find category column
        category_candidates = ['category', 'product_category', 'product_category_name', 
                               'category_name', 'type', 'product_type']
        category_col = None
        for candidate in category_candidates:
            if candidate in columns_lower:
                category_col = columns_lower[candidate]
                break
        
        # Find revenue/amount column
        revenue_candidates = ['revenue', 'total', 'amount', 'price', 'sale_amount',
                              'payment_value', 'order_total', 'sales']
        revenue_col = None
        for candidate in revenue_candidates:
            if candidate in columns_lower:
                revenue_col = columns_lower[candidate]
                break
        
        # If no category column, try to find any categorical column
        if not category_col:
            for col in df.columns:
                if df[col].dtype == 'object' and df[col].nunique() < 100:
                    category_col = col
                    break
        
        # If no revenue column, try to find any numeric column
        if not revenue_col:
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) > 0:
                revenue_col = numeric_cols[0]
        
        if not category_col or not revenue_col:
            # Return basic stats if we can't find proper columns
            return {
                "data": {"total_rows": len(df)},
                "total": 0,
                "currency": target_currency,
                "note": f"Could not identify category/revenue columns. Available: {list(df.columns)[:10]}"
            }
        
        # Ensure revenue column is numeric
        df[revenue_col] = pd.to_numeric(df[revenue_col], errors='coerce').fillna(0)
        
        # Aggregate by category
        result = df.groupby(category_col)[revenue_col].agg(['sum', 'count'])
        result.columns = ['revenue', 'order_count']
        result = result.nlargest(top_n, 'revenue')
        
        # Normalize currency if needed
        if normalize_currency and source_name in ['olist', 'olist_orders', 'olist_order_items']:
            rate = self.currency_rates.get('BRL', 0.20)
            result['revenue'] = result['revenue'] * rate
        
        return {
            "data": result.to_dict('index'),
            "total": result['revenue'].sum(),
            "currency": target_currency,
            "detected_columns": {
                "category": category_col,
                "revenue": revenue_col
            }
        }
    
    def _query_parquet_revenue(
        self,
        connector: DataConnector,
        source_name: str,
        top_n: int,
        normalize_currency: bool,
        target_currency: str
    ) -> Dict[str, Any]:
        """Query revenue from Parquet dataset"""
        tables = connector.get_tables()
        if not tables:
            raise ValueError(f"No tables found in {source_name}")
        
        # Load data (limit rows for large datasets)
        df = connector.query({"table": tables[0], "limit": 100000})
        
        if df.empty:
            return {
                "data": {},
                "total": 0,
                "currency": target_currency,
                "note": "Empty dataset"
            }
        
        # For flights data, aggregate by different metrics
        columns_lower = {col.lower(): col for col in df.columns}
        
        # Check if this is flight data
        if 'origin' in columns_lower or 'dest' in columns_lower:
            # Aggregate flights by route or carrier
            if 'op_unique_carrier' in columns_lower:
                group_col = columns_lower['op_unique_carrier']
            elif 'origin' in columns_lower:
                group_col = columns_lower['origin']
            else:
                group_col = df.columns[0]
            
            result = df.groupby(group_col).size().nlargest(top_n)
            return {
                "data": result.to_dict(),
                "total": len(df),
                "currency": "count",
                "note": "Flight data aggregated by " + group_col
            }
        
        # Otherwise use generic CSV approach
        return self._query_csv_revenue(
            connector, source_name, top_n, normalize_currency, target_currency
        )
    
    def _query_sql_revenue(
        self,
        source_name: str,
        top_n: int
    ) -> Dict[str, Any]:
        """Query revenue from SQL database"""
        connector = self.factory.create(source_name)
        if not connector:
            raise ValueError(f"Cannot connect to {source_name}")
        
        # SQL query for revenue by category
        sql = f"""
        SELECT 
            p.category,
            SUM(o.total) as revenue,
            COUNT(o.id) as order_count
        FROM orders o
        JOIN products p ON o.product_id = p.id
        GROUP BY p.category
        ORDER BY revenue DESC
        LIMIT {top_n}
        """
        
        try:
            df = connector.query({"sql": sql})
            return {
                "data": df.set_index('category').to_dict('index'),
                "total": df['revenue'].sum(),
                "currency": "USD"
            }
        except Exception as e:
            logger.error(f"SQL revenue query failed: {e}")
            raise
    
    def _query_generic_revenue(
        self,
        connector: DataConnector,
        source_name: str,
        top_n: int
    ) -> Dict[str, Any]:
        """Generic revenue query for unknown source types"""
        # Try to find revenue-like columns
        schema = connector.get_schema()
        
        # Look for common revenue column names
        revenue_cols = ['revenue', 'total', 'amount', 'sales', 'price']
        category_cols = ['category', 'product_category', 'category_name', 'type']
        
        tables = connector.get_tables()
        for table in tables:
            table_schema = schema.get(table, {})
            columns = table_schema.get('columns', [])
            
            # Find matching columns
            rev_col = next((c for c in columns if any(r in c.lower() for r in revenue_cols)), None)
            cat_col = next((c for c in columns if any(r in c.lower() for r in category_cols)), None)
            
            if rev_col and cat_col:
                df = connector.query({"table": table})
                result = df.groupby(cat_col)[rev_col].sum().nlargest(top_n)
                return {
                    "data": result.to_dict(),
                    "total": result.sum(),
                    "currency": "unknown"
                }
        
        raise ValueError(f"Cannot find revenue columns in {source_name}")
    
    def _combine_revenue_results(
        self,
        results: Dict[str, Any],
        top_n: int
    ) -> Dict[str, Any]:
        """Combine revenue results from multiple sources"""
        combined = {}
        
        for source, result in results.items():
            if 'error' in result:
                continue
            
            data = result.get('data', {})
            for category, metrics in data.items():
                if category not in combined:
                    combined[category] = {
                        'total_revenue': 0,
                        'total_orders': 0,
                        'sources': []
                    }
                
                if isinstance(metrics, dict):
                    combined[category]['total_revenue'] += metrics.get('revenue', 0)
                    combined[category]['total_orders'] += metrics.get('order_count', 0)
                else:
                    combined[category]['total_revenue'] += metrics
                
                combined[category]['sources'].append(source)
        
        # Sort by revenue and limit
        sorted_combined = dict(
            sorted(
                combined.items(),
                key=lambda x: x[1]['total_revenue'],
                reverse=True
            )[:top_n]
        )
        
        return sorted_combined
    
    # =========================================================================
    # Cross-Source Operations
    # =========================================================================
    
    def compare_sources(
        self,
        source_a: str,
        source_b: str,
        comparison_type: str = 'revenue_by_category',
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Compare data between two sources.
        
        Args:
            source_a: First source name
            source_b: Second source name
            comparison_type: Type of comparison
            params: Additional parameters
            
        Returns:
            Comparison results
        """
        params = params or {}
        
        if comparison_type == 'revenue_by_category':
            # Get revenue from both sources
            result_a = self._query_revenue_for_source(
                source_a, 
                params.get('top_n', 10),
                True, 'USD'
            )
            result_b = self._query_revenue_for_source(
                source_b,
                params.get('top_n', 10),
                True, 'USD'
            )
            
            return self._compare_revenue_results(source_a, result_a, source_b, result_b)
        
        elif comparison_type == 'schema':
            schema_a = self.get_source_schema(source_a)
            schema_b = self.get_source_schema(source_b)
            return self._compare_schemas(source_a, schema_a, source_b, schema_b)
        
        else:
            raise ValueError(f"Unknown comparison type: {comparison_type}")
    
    def _compare_revenue_results(
        self,
        name_a: str,
        result_a: Dict,
        name_b: str,
        result_b: Dict
    ) -> Dict[str, Any]:
        """Compare revenue results between two sources"""
        data_a = result_a.get('data', {})
        data_b = result_b.get('data', {})
        
        # Get all categories
        all_categories = set(data_a.keys()) | set(data_b.keys())
        
        comparison = []
        for cat in all_categories:
            rev_a = data_a.get(cat, {})
            rev_b = data_b.get(cat, {})
            
            val_a = rev_a.get('revenue', rev_a) if isinstance(rev_a, dict) else rev_a
            val_b = rev_b.get('revenue', rev_b) if isinstance(rev_b, dict) else rev_b
            
            if not isinstance(val_a, (int, float)):
                val_a = 0
            if not isinstance(val_b, (int, float)):
                val_b = 0
            
            comparison.append({
                'category': cat,
                f'{name_a}_revenue': val_a,
                f'{name_b}_revenue': val_b,
                'difference': val_a - val_b,
                'ratio': val_a / val_b if val_b > 0 else float('inf')
            })
        
        # Sort by total revenue
        comparison.sort(
            key=lambda x: x[f'{name_a}_revenue'] + x[f'{name_b}_revenue'],
            reverse=True
        )
        
        return {
            'comparison': comparison,
            'summary': {
                f'{name_a}_total': result_a.get('total', 0),
                f'{name_b}_total': result_b.get('total', 0),
                'categories_only_in_a': len(set(data_a.keys()) - set(data_b.keys())),
                'categories_only_in_b': len(set(data_b.keys()) - set(data_a.keys())),
                'categories_in_both': len(set(data_a.keys()) & set(data_b.keys()))
            }
        }
    
    def _compare_schemas(
        self,
        name_a: str,
        schema_a: Dict,
        name_b: str,
        schema_b: Dict
    ) -> Dict[str, Any]:
        """Compare schemas between two sources"""
        tables_a = set(schema_a.keys())
        tables_b = set(schema_b.keys())
        
        common_tables = tables_a & tables_b
        
        comparison = {
            'tables_only_in_a': list(tables_a - tables_b),
            'tables_only_in_b': list(tables_b - tables_a),
            'common_tables': list(common_tables),
            'table_comparisons': {}
        }
        
        for table in common_tables:
            cols_a = set(schema_a[table].get('columns', []))
            cols_b = set(schema_b[table].get('columns', []))
            
            comparison['table_comparisons'][table] = {
                'columns_only_in_a': list(cols_a - cols_b),
                'columns_only_in_b': list(cols_b - cols_a),
                'common_columns': list(cols_a & cols_b)
            }
        
        return comparison
    
    # =========================================================================
    # Utility Methods
    # =========================================================================
    
    def get_summary(self) -> Dict[str, Any]:
        """Get summary of coordinator state"""
        registry_summary = self.registry.get_summary()
        
        return {
            "registry": registry_summary,
            "active_connectors": list(self.factory._active_connectors.keys()),
            "currency_rates": self.currency_rates
        }
    
    def shutdown(self):
        """Clean shutdown of coordinator"""
        self.factory.disconnect_all()
        self._executor.shutdown(wait=True)
        logger.info("MultiSourceCoordinator shut down")


# Singleton instance
_coordinator_instance: Optional[EnhancedMultiSourceCoordinator] = None


def get_coordinator() -> EnhancedMultiSourceCoordinator:
    """Get or create the singleton coordinator instance"""
    global _coordinator_instance
    if _coordinator_instance is None:
        _coordinator_instance = EnhancedMultiSourceCoordinator()
    return _coordinator_instance


def reset_coordinator():
    """Reset the singleton coordinator instance"""
    global _coordinator_instance
    if _coordinator_instance:
        _coordinator_instance.shutdown()
    _coordinator_instance = None