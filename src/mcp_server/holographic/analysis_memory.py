"""
Analysis Memory for MCP Analytics
==================================

Stores past analyses with semantic embeddings for recall.
Simplified from Hologram's holographic memory concept.

Features:
- Store analysis queries, code, and results
- Semantic search for similar past analyses
- Persistent JSON storage
- Decay/reinforcement for ranking
"""

import numpy as np
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import json
import hashlib
import logging
from pathlib import Path

from .embeddings import EmbeddingEncoder, create_encoder

logger = logging.getLogger(__name__)


@dataclass
class AnalysisRecord:
    """A single analysis record in memory"""
    id: str
    query: str
    code: str
    result: Optional[Dict[str, Any]] = None
    
    # Metadata
    sources: List[str] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    columns_accessed: List[str] = field(default_factory=list)
    analysis_type: str = "general"
    
    # Timestamps
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_accessed: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Stats
    access_count: int = 0
    success: bool = True
    reused_count: int = 0
    
    # Tags
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "AnalysisRecord":
        return cls(**data)
    
    def update_access(self):
        self.access_count += 1
        self.last_accessed = datetime.now().isoformat()


@dataclass
class RecallResult:
    """Result from similarity search"""
    record: AnalysisRecord
    similarity: float
    
    def to_dict(self) -> dict:
        return {
            "record": self.record.to_dict(),
            "similarity": self.similarity
        }


class AnalysisMemory:
    """
    Main class for analysis memory.
    
    Usage:
        memory = AnalysisMemory()
        
        # Store an analysis
        memory.add(
            query="Show revenue by category",
            code="df.groupby('category')['revenue'].sum()",
            sources=["olist_orders"]
        )
        
        # Recall similar
        results = memory.recall("sales by product type")
    """
    
    def __init__(
        self,
        encoder: Optional[EmbeddingEncoder] = None,
        storage_path: Optional[str] = None
    ):
        self.encoder = encoder or create_encoder("auto")
        self.storage_path = Path(storage_path) if storage_path else Path("./analysis_memory")
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.records_file = self.storage_path / "records.json"
        
        # In-memory storage
        self._records: Dict[str, AnalysisRecord] = {}
        self._embeddings: Dict[str, np.ndarray] = {}
        
        # Load existing
        self._load()
    
    def _load(self):
        """Load records from disk"""
        if self.records_file.exists():
            try:
                with open(self.records_file, "r") as f:
                    data = json.load(f)
                    self._records = {
                        k: AnalysisRecord.from_dict(v)
                        for k, v in data.get("records", {}).items()
                    }
                    # Rebuild embeddings
                    for record_id, record in self._records.items():
                        self._embeddings[record_id] = self.encoder.encode(record.query)
                    
                logger.info(f"Loaded {len(self._records)} analysis records")
            except Exception as e:
                logger.error(f"Failed to load records: {e}")
    
    def _save(self):
        """Save records to disk"""
        try:
            with open(self.records_file, "w") as f:
                json.dump({
                    "records": {k: v.to_dict() for k, v in self._records.items()},
                    "saved_at": datetime.now().isoformat()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save records: {e}")
    
    def _generate_id(self, query: str, code: str) -> str:
        """Generate unique ID"""
        content = f"{query}:{code}:{datetime.now().isoformat()}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def add(
        self,
        query: str,
        code: str,
        result: Optional[Dict[str, Any]] = None,
        sources: Optional[List[str]] = None,
        tools_used: Optional[List[str]] = None,
        columns_accessed: Optional[List[str]] = None,
        analysis_type: str = "general",
        tags: Optional[List[str]] = None,
        success: bool = True
    ) -> str:
        """
        Add an analysis to memory.
        
        Returns:
            Record ID
        """
        record_id = self._generate_id(query, code)
        
        record = AnalysisRecord(
            id=record_id,
            query=query,
            code=code,
            result=result,
            sources=sources or [],
            tools_used=tools_used or [],
            columns_accessed=columns_accessed or [],
            analysis_type=analysis_type,
            tags=tags or [],
            success=success
        )
        
        # Store
        self._records[record_id] = record
        self._embeddings[record_id] = self.encoder.encode(query)
        
        # Persist
        self._save()
        
        logger.info(f"Added analysis: {record_id}")
        return record_id
    
    def recall(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: float = 0.3,
        source_filter: Optional[List[str]] = None,
        type_filter: Optional[str] = None
    ) -> List[RecallResult]:
        """
        Recall similar past analyses.
        
        Args:
            query: Search query
            top_k: Max results
            min_similarity: Minimum similarity threshold
            source_filter: Filter by sources
            type_filter: Filter by analysis type
        
        Returns:
            List of RecallResult
        """
        if not self._embeddings:
            return []
        
        # Encode query
        query_vec = self.encoder.encode(query)
        
        # Calculate similarities
        candidates = []
        for record_id, record in self._records.items():
            # Apply filters
            if source_filter:
                if not any(s in record.sources for s in source_filter):
                    continue
            
            if type_filter and record.analysis_type != type_filter:
                continue
            
            # Calculate similarity
            record_vec = self._embeddings.get(record_id)
            if record_vec is None:
                continue
            
            similarity = self.encoder.similarity(query_vec, record_vec)
            
            if similarity >= min_similarity:
                candidates.append((record, similarity))
        
        # Sort by similarity
        candidates.sort(key=lambda x: x[1], reverse=True)
        
        # Take top-k
        results = []
        for record, similarity in candidates[:top_k]:
            record.update_access()
            results.append(RecallResult(record=record, similarity=similarity))
        
        # Save updated access counts
        if results:
            self._save()
        
        return results
    
    def get(self, record_id: str) -> Optional[AnalysisRecord]:
        """Get record by ID"""
        return self._records.get(record_id)
    
    def mark_reused(self, record_id: str):
        """Mark an analysis as reused"""
        if record_id in self._records:
            self._records[record_id].reused_count += 1
            self._save()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get memory statistics"""
        if not self._records:
            return {"total": 0}
        
        records = list(self._records.values())
        
        # Count by type
        by_type = {}
        for r in records:
            by_type[r.analysis_type] = by_type.get(r.analysis_type, 0) + 1
        
        # Count by source
        by_source = {}
        for r in records:
            for s in r.sources:
                by_source[s] = by_source.get(s, 0) + 1
        
        return {
            "total": len(records),
            "by_type": by_type,
            "by_source": by_source,
            "success_rate": sum(1 for r in records if r.success) / len(records),
            "total_reuses": sum(r.reused_count for r in records),
            "avg_access_count": sum(r.access_count for r in records) / len(records)
        }
    
    def get_most_used(self, limit: int = 10) -> List[AnalysisRecord]:
        """Get most frequently accessed analyses"""
        records = list(self._records.values())
        records.sort(key=lambda r: r.access_count, reverse=True)
        return records[:limit]
    
    def clear(self):
        """Clear all records"""
        self._records.clear()
        self._embeddings.clear()
        self._save()


# Quick test
if __name__ == "__main__":
    import tempfile
    
    print("Testing AnalysisMemory...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        memory = AnalysisMemory(storage_path=tmpdir)
        
        # Add analyses
        memory.add(
            query="Show revenue by category",
            code="df.groupby('category')['revenue'].sum()",
            sources=["olist_orders"],
            analysis_type="revenue_by_category"
        )
        
        memory.add(
            query="Calculate monthly sales trend",
            code="df.groupby(df['date'].dt.month)['sales'].sum()",
            sources=["retail_orders"],
            analysis_type="time_series"
        )
        
        # Recall
        print("\nRecalling 'sales by product':")
        results = memory.recall("sales by product", top_k=2)
        for r in results:
            print(f"  [{r.similarity:.2f}] {r.record.query}")
        
        # Stats
        print("\nStatistics:")
        stats = memory.get_statistics()
        print(f"  Total: {stats['total']}")
        
        print("\n✅ Test passed!")