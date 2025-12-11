"""
Multi-Source Coordinator
========================
Purpose: Solve Limitation #2 - Multi-Source Orchestration

Features:
- Coordinate queries across CSV (Olist) + PostgreSQL (Retail)
- Handle different data formats transparently
- Optimize query execution with caching
"""

import os
from pathlib import Path
from typing import Dict, List, Optional
import logging

import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import dotenv_values

logger = logging.getLogger(__name__)


class MultiSourceCoordinator:
    """
    Coordinates data access across multiple sources.
    
    Supports:
    - CSV files (Olist Brazilian e-commerce)
    - PostgreSQL (Retail analytics)
    - Future: Parquet, DuckDB, etc.
    """
    
    def __init__(self, project_root: Optional[str] = None):
        """
        Initialize coordinator.
        
        Args:
            project_root: Project root directory (auto-detected if None)
        """
        # Detect project root
        if project_root is None:
            current = Path(__file__).resolve()
            project_root = current.parent.parent.parent.parent
        
        self.project_root = Path(project_root)
        
        # Data paths
        self.olist_path = self.project_root / "data" / "Brazilian_E-Commerce_Public_Dataset"
        
        # Load environment variables
        env_path = self.project_root / '.env'
        if env_path.exists():
            env_dict = dotenv_values(env_path)
            for key, value in env_dict.items():
                if value:
                    os.environ[key] = value
        
        # PostgreSQL connection
        self.pg_config = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT', 5432)),
            'database': os.getenv('POSTGRES_DATABASE', 'retail_analytics'),
            'user': os.getenv('POSTGRES_USER', 'postgres'),
            'password': os.getenv('POSTGRES_PASSWORD')
        }
        
        # Cache for loaded datasets
        self._cache: Dict[str, pd.DataFrame] = {}
        
        logger.info("MultiSourceCoordinator initialized")
        logger.info(f"  Project root: {self.project_root}")
        logger.info(f"  Olist path: {self.olist_path}")
        logger.info(f"  PostgreSQL: {self.pg_config['database']}@{self.pg_config['host']}")
    
    def load_olist_dataset(self, dataset_name: str, use_cache: bool = True) -> pd.DataFrame:
        """
        Load Olist CSV dataset.
        
        Args:
            dataset_name: Dataset name (e.g., 'orders', 'order_items')
            use_cache: Use cached data if available
        
        Returns:
            DataFrame
        """
        cache_key = f"olist_{dataset_name}"
        
        if use_cache and cache_key in self._cache:
            logger.debug(f"Using cached dataset: {dataset_name}")
            return self._cache[cache_key]
        
        # Map dataset name to file
        file_map = {
            'orders': 'olist_orders_dataset.csv',
            'order_items': 'olist_order_items_dataset.csv',
            'products': 'olist_products_dataset.csv',
            'category_translation': 'product_category_name_translation.csv'
        }
        
        if dataset_name not in file_map:
            raise ValueError(f"Unknown Olist dataset: {dataset_name}. Available: {list(file_map.keys())}")
        
        filepath = self.olist_path / file_map[dataset_name]
        
        if not filepath.exists():
            raise FileNotFoundError(f"Dataset file not found: {filepath}")
        
        logger.info(f"Loading Olist dataset: {dataset_name} from {filepath}")
        
        df = pd.read_csv(filepath)
        
        # Cache it
        self._cache[cache_key] = df
        
        logger.info(f"  Loaded {len(df):,} rows, {len(df.columns)} columns")
        
        return df
    
    def query_olist_revenue_by_category(
        self,
        top_n: Optional[int] = None,
        exchange_rate: float = 5.0
    ) -> pd.DataFrame:
        """
        Execute revenue by category query on Olist data.
        
        This is a common query pattern that joins multiple Olist datasets.
        
        Args:
            top_n: Return top N categories (None = all)
            exchange_rate: BRL to USD conversion rate
        
        Returns:
            DataFrame with columns: category, revenue_usd, order_count, item_count, avg_price_usd
        """
        logger.info("Executing Olist revenue by category query...")
        
        # Load datasets
        orders = self.load_olist_dataset('orders')
        order_items = self.load_olist_dataset('order_items')
        products = self.load_olist_dataset('products')
        translation = self.load_olist_dataset('category_translation')
        
        # Filter delivered orders
        orders_delivered = orders[orders['order_status'] == 'delivered'].copy()
        logger.info(f"  Filtered to {len(orders_delivered):,} delivered orders")
        
        # Join datasets
        merged = orders_delivered.merge(order_items, on='order_id', how='inner')
        logger.info(f"  After joining order_items: {len(merged):,} rows")
        
        merged = merged.merge(products, on='product_id', how='inner')
        logger.info(f"  After joining products: {len(merged):,} rows")
        
        merged = merged.merge(translation, on='product_category_name', how='inner')
        logger.info(f"  After joining translation: {len(merged):,} rows")
        
        # Aggregate by category
        result = merged.groupby('product_category_name_english').agg(
            revenue_brl=('price', 'sum'),
            order_count=('order_id', 'nunique'),
            item_count=('order_item_id', 'count'),
            avg_price_brl=('price', 'mean')
        ).reset_index()
        
        # Rename column
        result = result.rename(columns={'product_category_name_english': 'category'})
        
        # Convert to USD
        result['revenue_usd'] = result['revenue_brl'] / exchange_rate
        result['avg_price_usd'] = result['avg_price_brl'] / exchange_rate
        
        # Sort by revenue
        result = result.sort_values('revenue_usd', ascending=False)
        
        # Select columns
        result = result[['category', 'revenue_usd', 'order_count', 'item_count', 'avg_price_usd']]
        
        # Top N
        if top_n is not None:
            result = result.head(top_n)
        
        logger.info(f"  Query complete: {len(result)} categories")
        
        return result
    
    def query_retail_revenue_by_category(
        self,
        top_n: Optional[int] = None
    ) -> pd.DataFrame:
        """
        Execute revenue by category query on Retail PostgreSQL data.
        
        Args:
            top_n: Return top N categories (None = all)
        
        Returns:
            DataFrame with columns: category, revenue_usd, order_count, item_count, avg_order_value
        """
        logger.info("Executing Retail revenue by category query...")
        
        # Create connection string
        conn_string = (
            f"postgresql+psycopg2://{self.pg_config['user']}:{self.pg_config['password']}"
            f"@{self.pg_config['host']}:{self.pg_config['port']}/{self.pg_config['database']}"
        )
        
        # SQL query
        sql = """
            SELECT 
                p.category,
                SUM(o.total) AS revenue_usd,
                COUNT(DISTINCT o.id) AS order_count,
                COUNT(*) AS item_count,
                AVG(o.total) AS avg_order_value
            FROM orders o
            INNER JOIN products p ON o.product_id = p.id
            WHERE o.created_at IS NOT NULL
              AND p.category IS NOT NULL
              AND o.total > 0
            GROUP BY p.category
            ORDER BY revenue_usd DESC
        """
        
        if top_n is not None:
            sql += f" LIMIT {top_n}"
        
        try:
            engine = create_engine(conn_string)
            
            with engine.connect() as conn:
                result = pd.read_sql(sql, conn)
            
            logger.info(f"  Query complete: {len(result)} categories")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to query Retail database: {e}")
            raise
    
    def compare_sources(
        self,
        query_type: str = "revenue_by_category",
        top_n: int = 10,
        **kwargs
    ) -> Dict:
        """
        Compare results across multiple sources.
        
        Args:
            query_type: Type of query to execute
            top_n: Top N results per source
            **kwargs: Additional query parameters
        
        Returns:
            Comparison results with metrics
        """
        logger.info(f"Comparing sources for query: {query_type}")
        
        results = {}
        
        if query_type == "revenue_by_category":
            # Query Olist
            try:
                olist_result = self.query_olist_revenue_by_category(
                    top_n=top_n,
                    exchange_rate=kwargs.get('exchange_rate', 5.0)
                )
                results['olist'] = olist_result.to_dict('records')
                logger.info(f"  [OK] Olist: {len(olist_result)} categories")
            except Exception as e:
                logger.error(f"  [X] Olist query failed: {e}")
                results['olist'] = {'error': str(e)}
            
            # Query Retail
            try:
                retail_result = self.query_retail_revenue_by_category(top_n=top_n)
                results['retail'] = retail_result.to_dict('records')
                logger.info(f"  [OK] Retail: {len(retail_result)} categories")
            except Exception as e:
                logger.error(f"  [X] Retail query failed: {e}")
                results['retail'] = {'error': str(e)}
            
            # Calculate comparison metrics
            if 'error' not in results.get('olist', {}) and 'error' not in results.get('retail', {}):
                olist_categories = set(r['category'] for r in results['olist'])
                retail_categories = set(r['category'] for r in results['retail'])
                
                results['comparison'] = {
                    'olist_categories': len(olist_categories),
                    'retail_categories': len(retail_categories),
                    'common_categories': len(olist_categories & retail_categories),
                    'olist_exclusive': len(olist_categories - retail_categories),
                    'retail_exclusive': len(retail_categories - olist_categories),
                    'overlap_percentage': (
                        len(olist_categories & retail_categories) / 
                        len(olist_categories | retail_categories) * 100
                        if len(olist_categories | retail_categories) > 0 else 0
                    )
                }
                
                # Total revenue comparison
                olist_total = sum(r['revenue_usd'] for r in results['olist'])
                retail_total = sum(r['revenue_usd'] for r in results['retail'])
                
                results['comparison']['olist_total_revenue'] = olist_total
                results['comparison']['retail_total_revenue'] = retail_total
                results['comparison']['revenue_ratio'] = (
                    olist_total / retail_total if retail_total > 0 else 0
                )
                
                logger.info(f"  Comparison: {results['comparison']['common_categories']} common categories")
        
        elif query_type == "custom":
            # Custom query - return raw data summaries
            try:
                olist_result = self.query_olist_revenue_by_category(
                    top_n=top_n,
                    exchange_rate=kwargs.get('exchange_rate', 5.0)
                )
                results['olist'] = olist_result.to_dict('records')
                logger.info(f"  [OK] Olist custom query: {len(olist_result)} records")
            except Exception as e:
                logger.error(f"  [X] Olist custom query failed: {e}")
                results['olist'] = {'error': str(e)}
            
            try:
                retail_result = self.query_retail_revenue_by_category(top_n=top_n)
                results['retail'] = retail_result.to_dict('records')
                logger.info(f"  [OK] Retail custom query: {len(retail_result)} records")
            except Exception as e:
                logger.error(f"  [X] Retail custom query failed: {e}")
                results['retail'] = {'error': str(e)}
            
            results['query_type'] = 'custom'
            results['note'] = 'Custom query executed with default revenue_by_category data'
        
        else:
            raise ValueError(f"Unknown query type: {query_type}. Supported: revenue_by_category, custom")
        
        return results
    
    def clear_cache(self):
        """Clear cached datasets."""
        self._cache.clear()
        logger.info("Cache cleared")