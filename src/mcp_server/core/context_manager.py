"""
Context Manager
===============
Purpose: Solve Limitation #1 - Persistent Context

Features:
- Load schemas from manual/LLM workflow artifacts
- Store in persistent JSON
- Provide fast access to context (no API calls)
- Track data relationships and provenance
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Optional, List, Any
import logging

logger = logging.getLogger(__name__)


class ContextManager:
    """
    Manages persistent context storage for analytics MCP server.
    
    Context includes:
    - Schema snapshots (Olist, Retail, Behavior)
    - Provenance checksums (for drift detection)
    - Data relationships (join keys)
    - Query history (for optimization)
    """
    
    def __init__(
        self,
        storage_path: Optional[str] = None,
        project_root: Optional[str] = None
    ):
        """
        Initialize context manager.
        
        Args:
            storage_path: Path to context storage file
            project_root: Project root directory (auto-detected if None)
        """
        # Detect project root
        if project_root is None:
            current = Path(__file__).resolve()
            # Go up from src/mcp_server/core/context_manager.py to project root
            project_root = current.parent.parent.parent.parent
        
        self.project_root = Path(project_root)
        
        # Set storage path
        if storage_path is None:
            storage_path = self.project_root / "data" / "artifacts" / "mcp" / "context_store.json"
        
        self.storage_path = Path(storage_path)
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Artifact paths
        self.manual_artifacts_path = self.project_root / "data" / "artifacts" / "manual"
        self.llm_artifacts_path = self.project_root / "data" / "artifacts" / "llm"
        
        # Load context
        self.context = self._load_context()
        
        logger.info(f"ContextManager initialized")
        logger.info(f"  Project root: {self.project_root}")
        logger.info(f"  Storage path: {self.storage_path}")
        logger.info(f"  Context loaded: {len(self.context['sources'])} sources")
    
    def _load_context(self) -> Dict:
        """Load context from disk or create new."""
        if self.storage_path.exists():
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    context = json.load(f)
                logger.info(f"Context loaded from {self.storage_path}")
                return context
            except Exception as e:
                logger.error(f"Failed to load context: {e}")
                logger.info("Creating new context")
                return self._create_empty_context()
        else:
            logger.info("No existing context found, creating new")
            return self._create_empty_context()
    
    def _create_empty_context(self) -> Dict:
        """Create empty context structure."""
        return {
            "version": "2.0",
            "created_at": datetime.now().isoformat(),
            "last_updated": datetime.now().isoformat(),
            "sources": {},
            "relationships": {},
            "query_cache": [],
            "schema_checksums": {},
            "metadata": {
                "total_datasets": 0,
                "total_rows": 0,
                "last_drift_check": None
            }
        }
    
    def save_context(self):
        """Persist context to disk."""
        try:
            self.context["last_updated"] = datetime.now().isoformat()
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(self.context, f, indent=2, ensure_ascii=False)
            logger.info(f"Context saved to {self.storage_path}")
        except Exception as e:
            logger.error(f"Failed to save context: {e}")
            raise
    
    def load_from_artifacts(self, force_reload: bool = False):
        """
        Load schemas from manual/LLM workflow artifacts.
        
        Args:
            force_reload: Force reload even if context exists
        """
        if not force_reload and len(self.context['sources']) > 0:
            logger.info("Context already loaded, use force_reload=True to refresh")
            return
        
        logger.info("Loading schemas from workflow artifacts...")
        
        # Load Olist schemas (from manual workflow)
        olist_schema_path = self.manual_artifacts_path / "schema_snapshots_olist.json"
        if olist_schema_path.exists():
            try:
                with open(olist_schema_path, 'r', encoding='utf-8') as f:
                    olist_schemas = json.load(f)
                
                self.context['sources']['olist'] = {
                    "type": "csv",
                    "location": str(self.project_root / "data" / "Brazilian_E-Commerce_Public_Dataset"),
                    "datasets": olist_schemas,
                    "loaded_at": datetime.now().isoformat()
                }
                
                logger.info(f"  ✓ Loaded Olist: {len(olist_schemas)} datasets")
            except Exception as e:
                logger.error(f"  ✗ Failed to load Olist schemas: {e}")
        else:
            logger.warning(f"  ✗ Olist schema not found: {olist_schema_path}")
        
        # Load Retail schema (from manual workflow)
        retail_schema_path = self.manual_artifacts_path / "schema_snapshot_retail.json"
        if retail_schema_path.exists():
            try:
                with open(retail_schema_path, 'r', encoding='utf-8') as f:
                    retail_schema = json.load(f)
                
                self.context['sources']['retail'] = {
                    "type": "postgresql",
                    "database": "retail_analytics",
                    "schema": retail_schema,
                    "loaded_at": datetime.now().isoformat()
                }
                
                logger.info(f"  ✓ Loaded Retail: {retail_schema.get('row_count', 0)} rows")
            except Exception as e:
                logger.error(f"  ✗ Failed to load Retail schema: {e}")
        else:
            logger.warning(f"  ✗ Retail schema not found: {retail_schema_path}")
        
        # Load provenance (for checksums)
        provenance_path = self.manual_artifacts_path / "data_provenance.json"
        if provenance_path.exists():
            try:
                with open(provenance_path, 'r', encoding='utf-8') as f:
                    provenance = json.load(f)
                
                # Extract checksums
                for source_name, source_data in provenance.get('sources', {}).items():
                    if 'checksum_sha256' in source_data:
                        self.context['schema_checksums'][source_name] = {
                            "checksum": source_data['checksum_sha256'],
                            "method": source_data.get('checksum_method', 'unknown'),
                            "recorded_at": provenance.get('timestamp')
                        }
                
                logger.info(f"  ✓ Loaded provenance: {len(self.context['schema_checksums'])} checksums")
            except Exception as e:
                logger.error(f"  ✗ Failed to load provenance: {e}")
        
        # Load relationships (known join keys)
        self.context['relationships'] = {
            "olist.orders -> olist.order_items": {
                "key": "order_id",
                "type": "one_to_many"
            },
            "olist.order_items -> olist.products": {
                "key": "product_id",
                "type": "many_to_one"
            },
            "olist.products -> olist.category_translation": {
                "key": "product_category_name",
                "type": "many_to_one"
            }
        }
        
        # Update metadata
        total_datasets = sum(
            len(source.get('datasets', [])) if isinstance(source.get('datasets'), dict) else 1
            for source in self.context['sources'].values()
        )
        
        self.context['metadata'].update({
            "total_datasets": total_datasets,
            "total_rows": self._calculate_total_rows(),
            "last_drift_check": None
        })
        
        # Save context
        self.save_context()
        
        logger.info("✓ Context loaded from artifacts")
    
    def _calculate_total_rows(self) -> int:
        """Calculate total rows across all datasets."""
        total = 0
        
        # Olist datasets
        if 'olist' in self.context['sources']:
            for dataset in self.context['sources']['olist'].get('datasets', {}).values():
                total += dataset.get('row_count', 0)
        
        # Retail
        if 'retail' in self.context['sources']:
            total += self.context['sources']['retail'].get('schema', {}).get('row_count', 0)
        
        return total
    
    def get_summary(self, include_samples: bool = False) -> Dict:
        """
        Get comprehensive context summary.
        
        Args:
            include_samples: Include sample data values
        
        Returns:
            Context summary with schemas, relationships, and metadata
        """
        summary = {
            "timestamp": datetime.now().isoformat(),
            "version": self.context.get("version", "2.0"),
            "last_updated": self.context.get("last_updated"),
            "metadata": self.context.get("metadata", {}),
            "sources": {},
            "relationships": self.context.get("relationships", {}),
            "cached_queries": len(self.context.get("query_cache", []))
        }
        
        # Summarize each source
        for source_name, source_data in self.context['sources'].items():
            source_summary = {
                "type": source_data.get("type"),
                "loaded_at": source_data.get("loaded_at")
            }
            
            if source_data.get("type") == "csv":
                # Olist
                datasets = source_data.get("datasets", {})
                source_summary["datasets"] = {}
                
                for dataset_name, dataset in datasets.items():
                    dataset_summary = {
                        "row_count": dataset.get("row_count", 0),
                        "column_count": dataset.get("column_count", 0),
                        "schema_fingerprint": dataset.get("schema_fingerprint", "")[:16] + "..."
                    }
                    
                    if include_samples:
                        # Include column details with samples
                        dataset_summary["columns"] = dataset.get("columns", [])[:5]  # First 5 cols
                    else:
                        # Just column names
                        dataset_summary["columns"] = [
                            col.get("name") for col in dataset.get("columns", [])[:5]
                        ]
                    
                    source_summary["datasets"][dataset_name] = dataset_summary
            
            elif source_data.get("type") == "postgresql":
                # Retail
                schema = source_data.get("schema", {})
                source_summary["database"] = source_data.get("database")
                source_summary["row_count"] = schema.get("row_count", 0)
                source_summary["column_count"] = schema.get("column_count", 0)
                source_summary["schema_fingerprint"] = schema.get("schema_fingerprint", "")[:16] + "..."
                
                if include_samples:
                    source_summary["columns"] = schema.get("columns", [])[:5]
                else:
                    source_summary["columns"] = [
                        col.get("name") for col in schema.get("columns", [])[:5]
                    ]
            
            summary["sources"][source_name] = source_summary
        
        return summary
    
    def get_dataset_schema(self, source: str, dataset: str) -> Optional[Dict]:
        """
        Get detailed schema for a specific dataset.
        
        Args:
            source: Source name (e.g., 'olist', 'retail')
            dataset: Dataset name (e.g., 'orders', 'products')
        
        Returns:
            Schema details or None if not found
        """
        if source not in self.context['sources']:
            return None
        
        source_data = self.context['sources'][source]
        
        if source_data.get("type") == "csv":
            datasets = source_data.get("datasets", {})
            return datasets.get(dataset)
        elif source_data.get("type") == "postgresql":
            if dataset == source:  # Retail has single schema
                return source_data.get("schema")
        
        return None
    
    def add_query_to_cache(self, query: Dict):
        """Add query to cache for optimization."""
        self.context['query_cache'].append({
            **query,
            "cached_at": datetime.now().isoformat()
        })
        
        # Keep only last 100 queries
        if len(self.context['query_cache']) > 100:
            self.context['query_cache'] = self.context['query_cache'][-100:]
        
        self.save_context()
    
    def get_schema_checksum(self, source: str) -> Optional[str]:
        """Get stored checksum for schema drift detection."""
        return self.context['schema_checksums'].get(source, {}).get("checksum")
    
    def update_schema_checksum(self, source: str, checksum: str, method: str = "sha256"):
        """Update stored checksum for a source."""
        self.context['schema_checksums'][source] = {
            "checksum": checksum,
            "method": method,
            "recorded_at": datetime.now().isoformat()
        }
        self.save_context()
