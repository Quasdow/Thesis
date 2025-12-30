"""
Configuration for Intelligence Layer (AWAM + Schema Gravity)
"""

from dataclasses import dataclass
from pathlib import Path
import os


@dataclass
class IntelligenceConfig:
    """
    Configuration for MCP Intelligence Layer.

    Covers:
    - Activation-Weighted Analytical Memory (AWAM)
    - Schema Gravity (impact-weighted drift detection)
    """

    # Storage
    storage_path: str = "./data/intelligence_store"

    # Encoder
    encoder_mode: str = "auto"  # auto | semantic | hash
    embedding_dim: int = 384
    normalize_embeddings: bool = True

    # AWAM parameters
    min_similarity: float = 0.3
    max_results: int = 10
    decay_rate: float = 0.02
    max_analyses: int = 10000

    # Schema Gravity
    enable_schema_gravity: bool = True
    drift_warning_threshold: float = 1.0
    drift_critical_threshold: float = 2.0

    # Query parsing
    extract_relations: bool = True

    def __post_init__(self):
        Path(self.storage_path).mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_env(cls) -> "IntelligenceConfig":
        return cls(
            storage_path=os.getenv("INTELLIGENCE_STORAGE", "./data/intelligence_store"),
            encoder_mode=os.getenv("INTELLIGENCE_ENCODER", "auto"),
            min_similarity=float(os.getenv("INTELLIGENCE_MIN_SIM", "0.3")),
        )

    def to_dict(self) -> dict:
        return self.__dict__


# Default instance
default_config = IntelligenceConfig()
