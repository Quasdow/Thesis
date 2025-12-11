"""
Configuration for Holographic Memory Module
"""

from dataclasses import dataclass, field
from typing import Optional, List
from pathlib import Path
import os


@dataclass
class HolographicConfig:
    """
    Configuration settings for holographic memory.
    
    Attributes:
        storage_path: Path for persistent storage
        encoder_mode: Embedding encoder mode ("auto", "semantic", "hash")
        embedding_dim: Dimension of embeddings (384 for MiniLM, 128 for hash)
        min_similarity: Minimum similarity threshold for recall
        max_results: Maximum results to return
        decay_rate: Rate at which unused analyses decay
        enable_gravity: Whether to use gravity-based drift detection
    """
    # Storage
    storage_path: str = "./holographic_store"
    
    # Encoder settings
    encoder_mode: str = "auto"  # "auto", "semantic", "hash"
    embedding_dim: int = 384
    normalize_embeddings: bool = True
    
    # Memory settings
    min_similarity: float = 0.3
    max_results: int = 10
    decay_rate: float = 0.01
    max_analyses: int = 10000
    
    # Gravity settings
    enable_gravity: bool = True
    drift_warning_threshold: float = 0.3
    drift_critical_threshold: float = 0.5
    
    # Query parser settings
    extract_relations: bool = True
    
    def __post_init__(self):
        """Create storage directory if needed"""
        Path(self.storage_path).mkdir(parents=True, exist_ok=True)
    
    @classmethod
    def from_env(cls) -> "HolographicConfig":
        """Load config from environment variables"""
        return cls(
            storage_path=os.getenv("HOLOGRAPHIC_STORAGE", "./holographic_store"),
            encoder_mode=os.getenv("HOLOGRAPHIC_ENCODER", "auto"),
            min_similarity=float(os.getenv("HOLOGRAPHIC_MIN_SIM", "0.3")),
            enable_gravity=os.getenv("HOLOGRAPHIC_GRAVITY", "true").lower() == "true"
        )
    
    def to_dict(self) -> dict:
        """Convert to dictionary"""
        return {
            "storage_path": self.storage_path,
            "encoder_mode": self.encoder_mode,
            "embedding_dim": self.embedding_dim,
            "min_similarity": self.min_similarity,
            "max_results": self.max_results,
            "decay_rate": self.decay_rate,
            "enable_gravity": self.enable_gravity,
            "drift_warning_threshold": self.drift_warning_threshold,
            "drift_critical_threshold": self.drift_critical_threshold
        }


# Default config instance
default_config = HolographicConfig()