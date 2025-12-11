"""
Schema Monitor
==============
Purpose: Solve Limitation #3 - Schema Evolution Detection

Features:
- Monitor schema changes via checksums
- Detect drift automatically
- Provide update recommendations
"""

import os
import hashlib
from pathlib import Path
from typing import Dict, List, Optional
from datetime import datetime
import logging

import pandas as pd
from sqlalchemy import create_engine, text
from dotenv import dotenv_values

try:
    from ..core.context_manager import ContextManager
except ImportError:
    from core.context_manager import ContextManager

logger = logging.getLogger(__name__)


class SchemaMonitor:
    """
    Monitors schema drift across data sources.
    
    Uses checksums and fingerprints to detect:
    - File content changes
    - Schema structure changes (columns added/removed)
    - Data type changes
    """
    
    def __init__(
        self,
        context_manager: ContextManager,
        project_root: Optional[str] = None
    ):
        """
        Initialize schema monitor.
        
        Args:
            context_manager: ContextManager instance for accessing stored checksums
            project_root: Project root directory (auto-detected if None)
        """
        # Detect project root
        if project_root is None:
            current = Path(__file__).resolve()
            project_root = current.parent.parent.parent.parent
        
        self.project_root = Path(project_root)
        self.context_manager = context_manager
        
        # Data paths
        self.olist_path = self.project_root / "data" / "Brazilian_E-Commerce_Public_Dataset"
        
        # Load environment variables
        env_path = self.project_root / '.env'
        if env_path.exists():
            env_dict = dotenv_values(env_path)
            for key, value in env_dict.items():
                if value:
                    os.environ[key] = value
        
        # PostgreSQL config
        self.pg_config = {
            'host': os.getenv('POSTGRES_HOST', 'localhost'),
            'port': int(os.getenv('POSTGRES_PORT', 5432)),
            'database': os.getenv('POSTGRES_DATABASE', 'retail_analytics'),
            'user': os.getenv('POSTGRES_USER', 'postgres'),
            'password': os.getenv('POSTGRES_PASSWORD')
        }
        
        logger.info("SchemaMonitor initialized")
    
    def compute_file_checksum(self, filepath: Path, sample_size_mb: int = 1) -> str:
        """
        Compute SHA256 checksum for file (using sample for large files).
        
        Args:
            filepath: Path to file
            sample_size_mb: Sample size in MB for large files
        
        Returns:
            Hex digest of checksum
        """
        sha256 = hashlib.sha256()
        
        try:
            file_size = filepath.stat().st_size
            sample_size = sample_size_mb * 1024 * 1024
            
            with open(filepath, 'rb') as f:
                if file_size <= sample_size:
                    # Small file - hash entire content
                    sha256.update(f.read())
                else:
                    # Large file - hash first N MB
                    sha256.update(f.read(sample_size))
            
            return sha256.hexdigest()
        
        except Exception as e:
            logger.error(f"Failed to compute checksum for {filepath}: {e}")
            return ""
    
    def compute_schema_fingerprint(self, df: pd.DataFrame) -> str:
        """
        Compute fingerprint for DataFrame schema.
        
        Fingerprint includes: column names + data types
        
        Args:
            df: DataFrame
        
        Returns:
            Hex digest of schema fingerprint
        """
        schema_string = ""
        for col in df.columns:
            schema_string += f"{col}:{df[col].dtype}|"
        
        return hashlib.sha256(schema_string.encode()).hexdigest()
    
    def get_current_olist_checksums(self) -> Dict:
        """
        Compute current checksums for all Olist datasets.
        
        Returns:
            Dict with checksums and metadata
        """
        logger.info("Computing current Olist checksums...")
        
        datasets = {
            'orders': 'olist_orders_dataset.csv',
            'order_items': 'olist_order_items_dataset.csv',
            'products': 'olist_products_dataset.csv',
            'category_translation': 'product_category_name_translation.csv'
        }
        
        checksums = {}
        
        for dataset_name, filename in datasets.items():
            filepath = self.olist_path / filename
            
            if not filepath.exists():
                logger.warning(f"File not found: {filepath}")
                continue
            
            try:
                # File checksum
                file_checksum = self.compute_file_checksum(filepath, sample_size_mb=1)
                
                # Load data for schema fingerprint
                df = pd.read_csv(filepath)
                schema_fingerprint = self.compute_schema_fingerprint(df)
                
                checksums[dataset_name] = {
                    'file_checksum': file_checksum,
                    'schema_fingerprint': schema_fingerprint,
                    'row_count': len(df),
                    'column_count': len(df.columns),
                    'columns': list(df.columns),
                    'dtypes': {col: str(dtype) for col, dtype in df.dtypes.items()},
                    'checked_at': datetime.now().isoformat()
                }
                
                logger.info(f"  ✓ {dataset_name}: {file_checksum[:16]}... / {schema_fingerprint[:16]}...")
            
            except Exception as e:
                logger.error(f"  ✗ {dataset_name}: {e}")
                checksums[dataset_name] = {'error': str(e)}
        
        return checksums
    
    def get_current_retail_checksum(self) -> Dict:
        """
        Compute current schema checksum for Retail PostgreSQL.
        
        Returns:
            Dict with checksum and metadata
        """
        logger.info("Computing current Retail checksum...")
        
        try:
            conn_string = (
                f"postgresql+psycopg2://{self.pg_config['user']}:{self.pg_config['password']}"
                f"@{self.pg_config['host']}:{self.pg_config['port']}/{self.pg_config['database']}"
            )
            
            engine = create_engine(conn_string)
            
            with engine.connect() as conn:
                # Get schema metadata
                schema_query = text("""
                    SELECT table_name, column_name, data_type, ordinal_position
                    FROM information_schema.columns
                    WHERE table_schema = 'public'
                    ORDER BY table_name, ordinal_position
                """)
                
                schema_df = pd.read_sql(schema_query, conn)
                
                # Compute checksum
                schema_string = schema_df.to_csv(index=False)
                schema_checksum = hashlib.sha256(schema_string.encode()).hexdigest()
                
                result = {
                    'schema_checksum': schema_checksum,
                    'tables': schema_df['table_name'].unique().tolist(),
                    'total_columns': len(schema_df),
                    'checked_at': datetime.now().isoformat()
                }
                
                logger.info(f"  ✓ Retail: {schema_checksum[:16]}...")
                
                return result
        
        except Exception as e:
            logger.error(f"  ✗ Retail: {e}")
            return {'error': str(e)}
    
    def detect_drift(
        self,
        sources: List[str] = None,
        auto_update: bool = False
    ) -> Dict:
        """
        Detect schema drift by comparing current vs stored checksums.
        
        Args:
            sources: Sources to check ('olist', 'retail')
            auto_update: Automatically update context if drift detected
        
        Returns:
            Drift detection report
        """
        if sources is None:
            sources = ['olist', 'retail']
        
        logger.info(f"Detecting schema drift for: {sources}")
        
        report = {
            'check_timestamp': datetime.now().isoformat(),
            'sources_checked': sources,
            'drift_detected': False,
            'changes': [],
            'recommendations': [],
            'auto_updated': False
        }
        
        # Check Olist
        if 'olist' in sources:
            current = self.get_current_olist_checksums()
            stored = self.context_manager.context.get('schema_checksums', {})
            
            for dataset_name, current_data in current.items():
                if 'error' in current_data:
                    continue
                
                # Check if we have stored checksum
                stored_key = dataset_name
                if stored_key in stored:
                    stored_checksum = stored[stored_key].get('checksum', '')
                    current_checksum = current_data['file_checksum']
                    
                    if stored_checksum != current_checksum:
                        # Drift detected!
                        report['drift_detected'] = True
                        
                        change = {
                            'source': 'olist',
                            'dataset': dataset_name,
                            'type': 'file_content_changed',
                            'checksum_before': stored_checksum[:16] + "...",
                            'checksum_after': current_checksum[:16] + "...",
                            'details': {
                                'row_count': current_data['row_count'],
                                'column_count': current_data['column_count']
                            }
                        }
                        
                        # Check if schema structure changed
                        stored_source = self.context_manager.context['sources'].get('olist', {})
                        stored_dataset = stored_source.get('datasets', {}).get(dataset_name, {})
                        stored_columns = [col['name'] for col in stored_dataset.get('columns', [])]
                        current_columns = current_data['columns']
                        
                        if set(stored_columns) != set(current_columns):
                            added = set(current_columns) - set(stored_columns)
                            removed = set(stored_columns) - set(current_columns)
                            
                            change['type'] = 'schema_structure_changed'
                            change['details']['columns_added'] = list(added)
                            change['details']['columns_removed'] = list(removed)
                            
                            if added:
                                change['impact'] = 'MEDIUM' if len(added) <= 2 else 'HIGH'
                            elif removed:
                                change['impact'] = 'HIGH'  # Removed columns always high impact
                            else:
                                change['impact'] = 'LOW'
                        else:
                            change['impact'] = 'LOW'
                        
                        report['changes'].append(change)
                        
                        # Recommendation
                        if change['type'] == 'schema_structure_changed':
                            report['recommendations'].append(
                                f"Update schema snapshot for olist.{dataset_name}"
                            )
                            report['recommendations'].append(
                                f"Review queries using {dataset_name} for compatibility"
                            )
                        else:
                            report['recommendations'].append(
                                f"Verify data quality for olist.{dataset_name}"
                            )
        
        # Check Retail
        if 'retail' in sources:
            current = self.get_current_retail_checksum()
            
            if 'error' not in current:
                stored = self.context_manager.context.get('schema_checksums', {}).get('retail_database', {})
                stored_checksum = stored.get('checksum', '')
                current_checksum = current['schema_checksum']
                
                if stored_checksum and stored_checksum != current_checksum:
                    report['drift_detected'] = True
                    
                    change = {
                        'source': 'retail',
                        'dataset': 'retail_analytics',
                        'type': 'schema_changed',
                        'checksum_before': stored_checksum[:16] + "...",
                        'checksum_after': current_checksum[:16] + "...",
                        'details': {
                            'tables': current['tables'],
                            'total_columns': current['total_columns']
                        },
                        'impact': 'MEDIUM'
                    }
                    
                    report['changes'].append(change)
                    report['recommendations'].append(
                        "Update Retail schema snapshot"
                    )
                    report['recommendations'].append(
                        "Re-run manual workflow to refresh provenance"
                    )
        
        # Auto-update if requested
        if auto_update and report['drift_detected']:
            logger.info("Auto-updating context with new schemas...")
            
            # Update Olist schemas
            if 'olist' in sources:
                current = self.get_current_olist_checksums()
                for dataset_name, current_data in current.items():
                    if 'error' not in current_data:
                        # Update checksum
                        self.context_manager.context['schema_checksums'][dataset_name] = {
                            'checksum': current_data['file_checksum'],
                            'method': 'partial_1mb',
                            'recorded_at': current_data['checked_at']
                        }
                        
                        # Update schema in sources
                        if 'olist' in self.context_manager.context['sources']:
                            if dataset_name in self.context_manager.context['sources']['olist'].get('datasets', {}):
                                dataset = self.context_manager.context['sources']['olist']['datasets'][dataset_name]
                                dataset['row_count'] = current_data['row_count']
                                dataset['column_count'] = current_data['column_count']
                                dataset['schema_fingerprint'] = current_data['schema_fingerprint']
                                dataset['columns'] = [
                                    {'name': col, 'dtype': str(current_data['dtypes'][col])}
                                    for col in current_data['columns']
                                ]
            
            # Save updated context
            self.context_manager.save_context()
            report['auto_updated'] = True
            logger.info("✓ Context updated with new schemas")
        
        # Update last drift check time
        self.context_manager.context['metadata']['last_drift_check'] = datetime.now().isoformat()
        self.context_manager.save_context()
        
        # Summary logging
        if report['drift_detected']:
            logger.warning(f"Schema drift detected: {len(report['changes'])} change(s)")
        else:
            logger.info("No schema drift detected - all schemas current")
        
        return report
