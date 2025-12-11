"""
Embedding Encoders for Holographic Memory
==========================================

Simplified version for MCP Analytics integration.

Provides:
- HashEncoder: Fast fallback (no dependencies)
- SemanticEncoder: Full semantic search (needs sentence-transformers)
- create_encoder(): Factory with auto-fallback
"""

import hashlib
import numpy as np
from abc import ABC, abstractmethod
from typing import List, Optional
import logging

logger = logging.getLogger(__name__)


class EmbeddingEncoder(ABC):
    """Abstract base class for embedding encoders"""
    
    @property
    @abstractmethod
    def dimension(self) -> int:
        pass
    
    @abstractmethod
    def encode(self, text: str) -> np.ndarray:
        pass
    
    def encode_batch(self, texts: List[str]) -> np.ndarray:
        """Encode multiple texts"""
        return np.array([self.encode(t) for t in texts])
    
    def similarity(self, vec1: np.ndarray, vec2: np.ndarray) -> float:
        """Compute cosine similarity"""
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(np.dot(vec1, vec2) / (norm1 * norm2))


class HashEncoder(EmbeddingEncoder):
    """
    Lightweight hash-based encoder.
    
    No ML dependencies required. Uses deterministic hashing
    to create pseudo-embeddings. Good for testing and
    environments without sentence-transformers.
    """
    
    def __init__(self, dim: int = 384):
        self._dim = dim
        self._cache = {}
        self.encoder_type = "hash"
    
    @property
    def dimension(self) -> int:
        return self._dim
    
    def _hash_word(self, word: str) -> np.ndarray:
        """Hash single word to vector"""
        if word in self._cache:
            return self._cache[word]
        
        hash_bytes = hashlib.sha256(word.encode()).digest()
        seed = int.from_bytes(hash_bytes[:4], 'big')
        rng = np.random.RandomState(seed)
        vec = rng.randn(self._dim).astype(np.float32)
        vec = vec / (np.linalg.norm(vec) + 1e-8)
        
        self._cache[word] = vec
        return vec
    
    def encode(self, text: str) -> np.ndarray:
        """Encode text using hash-based approach"""
        words = text.lower().split()
        if not words:
            return np.zeros(self._dim, dtype=np.float32)
        
        vectors = [self._hash_word(w) for w in words]
        avg_vec = np.mean(vectors, axis=0)
        norm = np.linalg.norm(avg_vec)
        if norm > 0:
            avg_vec = avg_vec / norm
        
        return avg_vec.astype(np.float32)


class SemanticEncoder(EmbeddingEncoder):
    """
    Semantic encoder using sentence-transformers.
    
    Provides true semantic understanding.
    Requires: pip install sentence-transformers
    """
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None
        self._dim = 384
        self._cache = {}
        self.encoder_type = "semantic"
    
    def _initialize(self):
        """Lazy initialization"""
        if self._model is not None:
            return
        
        try:
            from sentence_transformers import SentenceTransformer
            logger.info(f"Loading semantic model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
            logger.info("Semantic encoder ready")
        except ImportError:
            raise ImportError(
                "sentence-transformers required. "
                "Install: pip install sentence-transformers"
            )
    
    @property
    def dimension(self) -> int:
        return self._dim
    
    def encode(self, text: str) -> np.ndarray:
        """Encode text using transformer"""
        self._initialize()
        
        if text in self._cache:
            return self._cache[text]
        
        embedding = self._model.encode(
            text,
            normalize_embeddings=True,
            show_progress_bar=False
        )
        
        self._cache[text] = embedding
        return embedding


def create_encoder(mode: str = "auto") -> EmbeddingEncoder:
    """
    Factory function to create encoder.
    
    Args:
        mode: "auto" (try semantic, fallback hash), 
              "semantic" (force semantic),
              "hash" (force hash)
    
    Returns:
        EmbeddingEncoder instance
    """
    if mode == "hash":
        logger.info("Using HashEncoder")
        return HashEncoder()
    
    if mode == "semantic":
        return SemanticEncoder()
    
    # Auto mode: try semantic, fallback to hash
    try:
        encoder = SemanticEncoder()
        encoder._initialize()  # Test if it works
        logger.info("Using SemanticEncoder (sentence-transformers)")
        return encoder
    except ImportError:
        logger.warning(
            "sentence-transformers not available, using HashEncoder. "
            "For better results: pip install sentence-transformers"
        )
        return HashEncoder()


# Quick test
if __name__ == "__main__":
    encoder = create_encoder("auto")
    print(f"Encoder: {encoder.encoder_type}")
    print(f"Dimension: {encoder.dimension}")
    
    v1 = encoder.encode("revenue by category")
    v2 = encoder.encode("sales by product type")
    print(f"Similarity: {encoder.similarity(v1, v2):.3f}")