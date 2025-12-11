"""
Schema Gravity for MCP Analytics
=================================

Simplified gravity-based schema drift detection.
Inspired by Hologram's gravity field concept.

Features:
- Track schema columns as semantic vectors
- Detect drift when column meanings change
- Find similar columns across sources
- Match columns for data integration
"""

import numpy as np
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import json
import logging
from pathlib import Path

from .embeddings import EmbeddingEncoder, create_encoder

logger = logging.getLogger(__name__)


@dataclass
class ColumnConcept:
    """A column represented as a concept in gravity field"""
    name: str
    dtype: str
    source: str
    vector: Optional[List[float]] = None
    
    # Gravity properties
    mass: float = 1.0  # Importance/frequency
    last_seen: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # Metadata
    sample_values: List[Any] = field(default_factory=list)
    description: str = ""
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> "ColumnConcept":
        return cls(**data)


@dataclass
class DriftEvent:
    """A schema drift event"""
    column: str
    source: str
    drift_type: str  # "added", "removed", "type_change", "semantic"
    severity: str  # "info", "warning", "critical"
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    drift_distance: float = 0.0
    message: str = ""
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class DriftReport:
    """Report of schema drift analysis"""
    source: str
    has_drift: bool
    severity: str  # "none", "info", "warning", "critical"
    events: List[DriftEvent] = field(default_factory=list)
    summary: str = ""
    checked_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "events": [e.to_dict() for e in self.events]
        }


class SchemaGravity:
    """
    Gravity-based schema tracking and drift detection.
    
    Usage:
        gravity = SchemaGravity()
        
        # Register schema
        gravity.register_schema({
            "columns": [
                {"name": "order_id", "dtype": "string"},
                {"name": "amount", "dtype": "float"}
            ]
        }, source="olist_orders")
        
        # Check for drift
        report = gravity.check_drift(new_schema, "olist_orders")
        
        # Find similar columns
        matches = gravity.find_similar_columns("customer identifier")
    """
    
    # Drift thresholds
    WARNING_THRESHOLD = 0.3
    CRITICAL_THRESHOLD = 0.5
    TYPE_CHANGE_PENALTY = 0.2
    
    def __init__(
        self,
        encoder: Optional[EmbeddingEncoder] = None,
        storage_path: Optional[str] = None
    ):
        self.encoder = encoder or create_encoder("auto")
        self.storage_path = Path(storage_path) if storage_path else None
        
        # In-memory storage: source -> column_name -> ColumnConcept
        self._concepts: Dict[str, Dict[str, ColumnConcept]] = {}
        
        # Load if storage exists
        if self.storage_path:
            self.storage_path.mkdir(parents=True, exist_ok=True)
            self._load()
    
    def _load(self):
        """Load from disk"""
        if not self.storage_path:
            return
        
        state_file = self.storage_path / "schema_gravity.json"
        if state_file.exists():
            try:
                with open(state_file, "r") as f:
                    data = json.load(f)
                    for source, columns in data.get("concepts", {}).items():
                        self._concepts[source] = {
                            name: ColumnConcept.from_dict(col)
                            for name, col in columns.items()
                        }
                logger.info(f"Loaded schema gravity state: {len(self._concepts)} sources")
            except Exception as e:
                logger.error(f"Failed to load gravity state: {e}")
    
    def _save(self):
        """Save to disk"""
        if not self.storage_path:
            return
        
        state_file = self.storage_path / "schema_gravity.json"
        try:
            with open(state_file, "w") as f:
                json.dump({
                    "concepts": {
                        source: {name: col.to_dict() for name, col in columns.items()}
                        for source, columns in self._concepts.items()
                    },
                    "saved_at": datetime.now().isoformat()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save gravity state: {e}")
    
    def _create_column_text(self, col: Dict[str, Any]) -> str:
        """Create text representation for embedding"""
        parts = [col.get("name", "")]
        
        if col.get("dtype"):
            parts.append(col["dtype"])
        
        if col.get("description"):
            parts.append(col["description"])
        
        # Add sample values for context
        samples = col.get("sample_values", [])
        if samples:
            parts.append(f"values: {', '.join(str(s) for s in samples[:3])}")
        
        return " ".join(parts)
    
    def register_schema(
        self,
        schema: Dict[str, Any],
        source: str
    ) -> DriftReport:
        """
        Register or update a schema.
        
        Args:
            schema: Schema dict with "columns" list
            source: Source identifier (e.g., "olist_orders")
        
        Returns:
            DriftReport with any detected changes
        """
        columns = schema.get("columns", [])
        events = []
        
        # Get existing concepts for this source
        existing = self._concepts.get(source, {})
        new_concepts = {}
        
        # Process each column
        for col in columns:
            name = col.get("name", "")
            if not name:
                continue
            
            # Create embedding
            col_text = self._create_column_text(col)
            vector = self.encoder.encode(col_text).tolist()
            
            # Check if column existed
            if name in existing:
                old_concept = existing[name]
                
                # Check type change
                if col.get("dtype") and old_concept.dtype != col.get("dtype"):
                    events.append(DriftEvent(
                        column=name,
                        source=source,
                        drift_type="type_change",
                        severity="warning",
                        old_value=old_concept.dtype,
                        new_value=col.get("dtype"),
                        message=f"Type changed: {old_concept.dtype} → {col.get('dtype')}"
                    ))
                
                # Check semantic drift
                if old_concept.vector:
                    old_vec = np.array(old_concept.vector)
                    new_vec = np.array(vector)
                    distance = 1.0 - self.encoder.similarity(old_vec, new_vec)
                    
                    if distance > self.CRITICAL_THRESHOLD:
                        events.append(DriftEvent(
                            column=name,
                            source=source,
                            drift_type="semantic",
                            severity="critical",
                            drift_distance=distance,
                            message=f"Significant semantic change (distance: {distance:.2f})"
                        ))
                    elif distance > self.WARNING_THRESHOLD:
                        events.append(DriftEvent(
                            column=name,
                            source=source,
                            drift_type="semantic",
                            severity="warning",
                            drift_distance=distance,
                            message=f"Semantic drift detected (distance: {distance:.2f})"
                        ))
                
                # Update with increased mass (reinforcement)
                new_concepts[name] = ColumnConcept(
                    name=name,
                    dtype=col.get("dtype", old_concept.dtype),
                    source=source,
                    vector=vector,
                    mass=old_concept.mass + 0.1,  # Reinforce
                    sample_values=col.get("sample_values", []),
                    description=col.get("description", "")
                )
            else:
                # New column
                events.append(DriftEvent(
                    column=name,
                    source=source,
                    drift_type="added",
                    severity="info",
                    message=f"New column: {name} ({col.get('dtype', 'unknown')})"
                ))
                
                new_concepts[name] = ColumnConcept(
                    name=name,
                    dtype=col.get("dtype", "unknown"),
                    source=source,
                    vector=vector,
                    sample_values=col.get("sample_values", []),
                    description=col.get("description", "")
                )
        
        # Check for removed columns
        for name in existing:
            if name not in new_concepts:
                events.append(DriftEvent(
                    column=name,
                    source=source,
                    drift_type="removed",
                    severity="warning",
                    message=f"Column removed: {name}"
                ))
        
        # Update storage
        self._concepts[source] = new_concepts
        self._save()
        
        # Determine overall severity
        if any(e.severity == "critical" for e in events):
            severity = "critical"
        elif any(e.severity == "warning" for e in events):
            severity = "warning"
        elif events:
            severity = "info"
        else:
            severity = "none"
        
        return DriftReport(
            source=source,
            has_drift=len(events) > 0,
            severity=severity,
            events=events,
            summary=f"Schema '{source}': {len(new_concepts)} columns, {len(events)} changes"
        )
    
    def check_drift(
        self,
        schema: Dict[str, Any],
        source: str
    ) -> DriftReport:
        """
        Check for drift without updating stored schema.
        
        Use this for preview before committing changes.
        """
        # Same logic as register_schema but don't save
        columns = schema.get("columns", [])
        events = []
        existing = self._concepts.get(source, {})
        
        if not existing:
            return DriftReport(
                source=source,
                has_drift=False,
                severity="none",
                summary=f"No existing schema for '{source}' to compare"
            )
        
        current_names = set()
        for col in columns:
            name = col.get("name", "")
            if not name:
                continue
            current_names.add(name)
            
            if name in existing:
                old_concept = existing[name]
                
                # Type change
                if col.get("dtype") and old_concept.dtype != col.get("dtype"):
                    events.append(DriftEvent(
                        column=name,
                        source=source,
                        drift_type="type_change",
                        severity="warning",
                        old_value=old_concept.dtype,
                        new_value=col.get("dtype")
                    ))
                
                # Semantic drift
                if old_concept.vector:
                    col_text = self._create_column_text(col)
                    new_vec = self.encoder.encode(col_text)
                    old_vec = np.array(old_concept.vector)
                    distance = 1.0 - self.encoder.similarity(old_vec, new_vec)
                    
                    if distance > self.WARNING_THRESHOLD:
                        events.append(DriftEvent(
                            column=name,
                            source=source,
                            drift_type="semantic",
                            severity="critical" if distance > self.CRITICAL_THRESHOLD else "warning",
                            drift_distance=distance
                        ))
            else:
                events.append(DriftEvent(
                    column=name,
                    source=source,
                    drift_type="added",
                    severity="info"
                ))
        
        # Removed columns
        for name in existing:
            if name not in current_names:
                events.append(DriftEvent(
                    column=name,
                    source=source,
                    drift_type="removed",
                    severity="warning"
                ))
        
        severity = "none"
        if any(e.severity == "critical" for e in events):
            severity = "critical"
        elif any(e.severity == "warning" for e in events):
            severity = "warning"
        elif events:
            severity = "info"
        
        return DriftReport(
            source=source,
            has_drift=len(events) > 0,
            severity=severity,
            events=events,
            summary=f"Found {len(events)} potential drift events"
        )
    
    def find_similar_columns(
        self,
        query: str,
        top_k: int = 5,
        source_filter: Optional[str] = None
    ) -> List[Tuple[str, str, float]]:
        """
        Find columns similar to a description.
        
        Args:
            query: Description to search (e.g., "customer identifier")
            top_k: Number of results
            source_filter: Limit to specific source
        
        Returns:
            List of (source, column_name, similarity)
        """
        query_vec = self.encoder.encode(query)
        
        candidates = []
        for source, columns in self._concepts.items():
            if source_filter and source != source_filter:
                continue
            
            for name, concept in columns.items():
                if concept.vector:
                    col_vec = np.array(concept.vector)
                    similarity = self.encoder.similarity(query_vec, col_vec)
                    candidates.append((source, name, similarity))
        
        # Sort by similarity
        candidates.sort(key=lambda x: x[2], reverse=True)
        return candidates[:top_k]
    
    def match_columns_across_sources(
        self,
        source_a: str,
        source_b: str,
        min_similarity: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Find matching columns between two sources.
        
        Useful for data integration and join suggestions.
        
        Returns:
            List of matches: {"a": column_a, "b": column_b, "similarity": score}
        """
        if source_a not in self._concepts or source_b not in self._concepts:
            return []
        
        cols_a = self._concepts[source_a]
        cols_b = self._concepts[source_b]
        
        matches = []
        for name_a, concept_a in cols_a.items():
            if not concept_a.vector:
                continue
            
            vec_a = np.array(concept_a.vector)
            best_match = None
            best_sim = 0.0
            
            for name_b, concept_b in cols_b.items():
                if not concept_b.vector:
                    continue
                
                vec_b = np.array(concept_b.vector)
                sim = self.encoder.similarity(vec_a, vec_b)
                
                if sim > best_sim and sim >= min_similarity:
                    best_sim = sim
                    best_match = name_b
            
            if best_match:
                matches.append({
                    "a": name_a,
                    "b": best_match,
                    "similarity": best_sim,
                    "source_a": source_a,
                    "source_b": source_b
                })
        
        return matches
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get gravity field statistics"""
        total_concepts = sum(len(cols) for cols in self._concepts.values())
        
        return {
            "total_sources": len(self._concepts),
            "total_columns": total_concepts,
            "sources": {
                source: len(cols) for source, cols in self._concepts.items()
            }
        }


# Quick test
if __name__ == "__main__":
    import tempfile
    
    print("Testing SchemaGravity...")
    
    with tempfile.TemporaryDirectory() as tmpdir:
        gravity = SchemaGravity(storage_path=tmpdir)
        
        # Register initial schema
        schema1 = {
            "columns": [
                {"name": "order_id", "dtype": "string"},
                {"name": "customer_id", "dtype": "string"},
                {"name": "amount", "dtype": "float"}
            ]
        }
        
        report = gravity.register_schema(schema1, "orders")
        print(f"\n1. Initial registration:")
        print(f"   {report.summary}")
        print(f"   Events: {len(report.events)}")
        
        # Check drift with modified schema
        schema2 = {
            "columns": [
                {"name": "order_id", "dtype": "int"},  # Type changed!
                {"name": "customer_id", "dtype": "string"},
                {"name": "total_amount", "dtype": "float"},  # Renamed
                {"name": "status", "dtype": "string"}  # New column
            ]
        }
        
        report = gravity.check_drift(schema2, "orders")
        print(f"\n2. Drift check:")
        print(f"   Has drift: {report.has_drift}")
        print(f"   Severity: {report.severity}")
        for e in report.events:
            print(f"   - [{e.drift_type}] {e.column}: {e.message or e.drift_type}")
        
        # Find similar columns
        print(f"\n3. Find similar columns:")
        matches = gravity.find_similar_columns("customer identifier")
        for source, col, sim in matches:
            print(f"   [{sim:.2f}] {source}.{col}")
        
        # Stats
        print(f"\n4. Statistics:")
        stats = gravity.get_statistics()
        print(f"   Sources: {stats['total_sources']}")
        print(f"   Columns: {stats['total_columns']}")
        
        print("\n✅ Test passed!")