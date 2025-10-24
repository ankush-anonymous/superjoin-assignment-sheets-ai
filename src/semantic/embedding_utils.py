"""Lightweight embedding helpers for semantic modules.

These helpers provide deterministic pseudo-embeddings so components such as
the ranker and tagging logic can share the same implementation without
importing each other and causing circular dependencies.
"""

from __future__ import annotations

import numpy as np


EMBED_DIM = 768


def get_embedding(text: str, dim: int = EMBED_DIM) -> np.ndarray:
    """Return a deterministic pseudo-embedding vector for the given text."""
    if text is None:
        text = ""
    rng = np.random.default_rng(abs(hash(text)) % (2 ** 32))
    return rng.random(dim)


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """Cosine similarity between two vectors, guarding against zero norms."""
    if vec1 is None or vec2 is None:
        return 0.0
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)
    if norm1 == 0 or norm2 == 0:
        return 0.0
    return float(np.dot(vec1, vec2) / (norm1 * norm2))

