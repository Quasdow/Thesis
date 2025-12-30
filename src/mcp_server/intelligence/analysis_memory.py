"""
Analysis Memory - IMMUTABLE SCORES GUARANTEE

Critical change from previous versions:
- Scores are calculated ONCE in recall() 
- Stored in RecallResult
- NEVER recalculated
- Tool returns these stored scores
- Intelligence layer reads them but NEVER modifies

This prevents the dual-calculation bug where activation scores were
computed differently in different places.
"""

import numpy as np
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
from datetime import datetime
import json
import hashlib
import logging
import math
from pathlib import Path

from .embeddings import EmbeddingEncoder, create_encoder

logger = logging.getLogger(__name__)


@dataclass
class AnalysisRecord:
    """Immutable analytical record"""
    id: str
    query: str
    code: str
    result: Optional[Dict[str, Any]] = None
    
    sources: List[str] = field(default_factory=list)
    tools_used: List[str] = field(default_factory=list)
    columns_accessed: List[str] = field(default_factory=list)
    analysis_type: str = "general"
    
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    last_accessed: str = field(default_factory=lambda: datetime.now().isoformat())
    
    access_count: int = 0
    success: bool = True
    reused_count: int = 0
    
    tags: List[str] = field(default_factory=list)
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "AnalysisRecord":
        return cls(**data)
    
    def update_access(self):
        """Update only access timestamp and count"""
        self.access_count += 1
        self.last_accessed = datetime.now().isoformat()


@dataclass
class RecallResult:
    """
    Immutable recall result with FIXED scores.
    
    Once created, all scores are immutable.
    The tool and intelligence layer read these values,
    but NEVER recalculate them.
    """
    record: AnalysisRecord
    similarity: float
    activation_score: float = 0.0
    final_score: float = 0.0
    
    # Debug components (immutable once set)
    recency_component: float = 0.0
    frequency_component: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert to immutable dict - these are the stored scores"""
        return {
            "record": self.record.to_dict(),
            "similarity": round(self.similarity, 4),
            "activation_score": round(self.activation_score, 4),
            "final_score": round(self.final_score, 4),
            "recency_component": round(self.recency_component, 4),
            "frequency_component": round(self.frequency_component, 4),
        }


class AnalysisMemory:
    """
    Activation-Weighted Analytical Memory (AWAM)
    
    Implementation of Section 4.5 with STRICT immutability guarantee:
    - Scores calculated ONCE in recall()
    - Stored in RecallResult
    - Never modified afterward
    - Tool returns stored scores directly
    - Intelligence layer reads but doesn't recalculate
    """
    
    # Thesis parameters (Section 4.5)
    ALPHA = 0.6  # Recency weight
    BETA = 0.4   # Semantic relevance threshold
    
    def __init__(
        self,
        encoder: Optional[EmbeddingEncoder] = None,
        storage_path: Optional[str] = None,
        min_similarity: float = 0.3,
        max_results: int = 10,
    ):
        self.encoder = encoder or create_encoder("auto")
        self.storage_path = Path(storage_path) if storage_path else Path("./analysis_memory")
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.records_file = self.storage_path / "records.json"
        self.min_similarity = min_similarity
        self.max_results = max_results
        
        self._records: Dict[str, AnalysisRecord] = {}
        self._embeddings: Dict[str, np.ndarray] = {}
        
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
                    for record_id, record in self._records.items():
                        self._embeddings[record_id] = self.encoder.encode(record.query)
                
                logger.info(f"[AWAM] Loaded {len(self._records)} records")
            except Exception as e:
                logger.error(f"[AWAM] Load failed: {e}")
    
    def _save(self):
        """Persist records to disk"""
        try:
            with open(self.records_file, "w") as f:
                json.dump({
                    "records": {k: v.to_dict() for k, v in self._records.items()},
                    "saved_at": datetime.now().isoformat()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"[AWAM] Save failed: {e}")
    
    def _generate_id(self, query: str, code: str) -> str:
        """Generate unique ID"""
        content = f"{query}:{code}:{datetime.now().isoformat()}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    # ========================================================================
    # SCORE COMPUTATION (All happen ONLY in recall())
    # ========================================================================
    
    def _compute_recency(self, record: AnalysisRecord) -> float:
        """R(r) = exp(-d·Δt) - days since access"""
        try:
            last_access_dt = datetime.fromisoformat(record.last_accessed)
            days_since = (datetime.now() - last_access_dt).total_seconds() / 86400
            recency = math.exp(-1.0 * days_since)
            return max(0.0, min(1.0, recency))
        except Exception as e:
            logger.warning(f"[AWAM] Recency calc failed: {e}")
            return 0.5
    
    def _compute_frequency(self, record: AnalysisRecord) -> float:
        """F(r) = log(1+f_r) / log(1+f_max)"""
        if not self._records:
            return 0.0
        
        max_access = max(
            (r.access_count for r in self._records.values()),
            default=1
        )
        if max_access == 0:
            max_access = 1
        
        numerator = math.log(1 + record.access_count)
        denominator = math.log(1 + max_access)
        
        frequency = numerator / denominator if denominator > 0 else 0.0
        return max(0.0, min(1.0, frequency))
    
    def _compute_activation(self, record: AnalysisRecord) -> tuple:
        """
        A(r) = α·R(r) + (1-α)·F(r) with α=0.6
        
        Returns: (activation, recency, frequency)
        """
        recency = self._compute_recency(record)
        frequency = self._compute_frequency(record)
        
        activation = self.ALPHA * recency + (1 - self.ALPHA) * frequency
        activation = max(0.0, min(1.0, activation))
        
        logger.debug(
            f"[AWAM] Activation: {record.query[:40]}... "
            f"| R={recency:.4f}, F={frequency:.4f} → A={activation:.4f}"
        )
        
        return activation, recency, frequency
    
    def _compute_final_score(self, similarity: float, activation: float) -> float:
        """
        score(q,r) = sim(q,r) × (β + (1-β)·A(r))
        with β=0.4
        
        MULTIPLICATIVE formula per thesis Section 4.5.6
        """
        score = similarity * (self.BETA + (1 - self.BETA) * activation)
        score = max(0.0, min(1.0, score))
        
        logger.debug(
            f"[AWAM] Final Score: {similarity:.4f} × "
            f"(0.4 + 0.6×{activation:.4f}) = {score:.4f}"
        )
        
        return score
    
    # ========================================================================
    # STORAGE & RETRIEVAL
    # ========================================================================
    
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
        """Add analysis to memory"""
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
        
        self._records[record_id] = record
        self._embeddings[record_id] = self.encoder.encode(query)
        self._save()
        
        logger.info(f"[AWAM] Stored: {record_id}")
        return record_id
    
    def recall(
        self,
        query: str,
        top_k: int = 5,
        min_similarity: Optional[float] = None,
        source_filter: Optional[List[str]] = None,
        type_filter: Optional[str] = None,
        use_activation: bool = True
    ) -> List[RecallResult]:
        """
        Recall similar analyses.
        
        CRITICAL: All scores are computed ONCE here.
        Returned RecallResult objects have immutable scores.
        """
        
        if not self._embeddings:
            logger.debug("[AWAM] Memory empty")
            return []
        
        if not query or not query.strip():
            logger.warning("[AWAM] Empty query")
            return []
        
        min_sim = min_similarity if min_similarity is not None else self.min_similarity
        query_vec = self.encoder.encode(query)
        
        logger.info(
            f"[AWAM] Recall: '{query[:50]}...' | "
            f"activation={use_activation} | candidates={len(self._records)}"
        )
        
        candidates = []
        
        # ====== SINGLE PASS: Calculate all scores once ======
        for record_id, record in self._records.items():
            # Apply filters
            if source_filter:
                if not any(s in record.sources for s in source_filter):
                    continue
            if type_filter and record.analysis_type != type_filter:
                continue
            
            # Similarity
            record_vec = self._embeddings.get(record_id)
            if record_vec is None:
                continue
            
            similarity = self.encoder.similarity(query_vec, record_vec)
            
            if similarity < min_sim:
                continue
            
            # Activation and score (computed ONCE)
            if use_activation:
                activation, recency, frequency = self._compute_activation(record)
                final_score = self._compute_final_score(similarity, activation)
            else:
                activation = 0.0
                recency = 0.0
                frequency = 0.0
                final_score = similarity
            
            # Store in candidate tuple (immutable)
            candidates.append((
                record, similarity, activation, final_score, recency, frequency
            ))
        
        # Sort by final score
        candidates.sort(key=lambda x: x[3], reverse=True)
        
        # ====== Build immutable RecallResult objects ======
        results = []
        for record, similarity, activation, final_score, recency, frequency in candidates[:top_k]:
            # Update access (only this)
            record.update_access()
            
            # Create immutable result with STORED scores
            result = RecallResult(
                record=record,
                similarity=similarity,
                activation_score=activation,
                final_score=final_score,
                recency_component=recency,
                frequency_component=frequency
            )
            results.append(result)
        
        # Save updated access counts
        if results:
            self._save()
            logger.info(
                f"[AWAM] Recall found {len(results)} | "
                f"Top: '{results[0].record.query[:40]}...' "
                f"(sim={results[0].similarity:.4f}, "
                f"act={results[0].activation_score:.4f}, "
                f"score={results[0].final_score:.4f})"
            )
        
        return results
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get memory stats"""
        if not self._records:
            return {"total": 0}
        
        records = list(self._records.values())
        return {
            "total": len(records),
            "by_type": {
                t: sum(1 for r in records if r.analysis_type == t)
                for t in set(r.analysis_type for r in records)
            },
            "avg_access": sum(r.access_count for r in records) / len(records),
            "success_rate": sum(1 for r in records if r.success) / len(records)
        }
    
    def get(self, record_id: str) -> Optional[AnalysisRecord]:
        """Get record by ID"""
        return self._records.get(record_id)
    
    def clear(self):
        """Clear all records"""
        self._records.clear()
        self._embeddings.clear()
        self._save()
        logger.info("[AWAM] Cleared")


# ============================================================================
# CRITICAL: Tool must return these stored scores WITHOUT modification
# ============================================================================

def recall_results_to_dict(results: List[RecallResult]) -> List[Dict]:
    """
    Convert RecallResult objects to dicts for tool output.
    
    CRITICAL: Use the STORED scores directly.
    DO NOT recalculate or modify any scores.
    """
    return [r.to_dict() for r in results]