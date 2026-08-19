"""Local hashing/TF-IDF embeddings plus a Chroma-compatible wrapper."""

from __future__ import annotations

import math
import re
from collections import Counter

import numpy as np

TOKEN_RE = re.compile(r"[a-z0-9$]+")
EMBED_DIM = 256


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall((text or "").lower())


class HashingTfidfEmbedding:
    """
    Deterministic local embedding function.

    Tokens are hashed into a fixed-size vector and weighted by smoothed TF.
    This keeps the prototype zero-cost, offline, and test-stable while still
    storing vectors in ChromaDB.
    """

    def __init__(self, dimension: int = EMBED_DIM) -> None:
        self.dimension = dimension

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def name(self) -> str:
        return "hashing-tfidf"

    def __call__(self, input: list[str]) -> list[list[float]]:
        # Chroma EmbeddingFunction interface
        return self.embed_documents(list(input))

    def _embed(self, text: str) -> list[float]:
        tokens = tokenize(text)
        vector = np.zeros(self.dimension, dtype=np.float32)
        if not tokens:
            return vector.tolist()

        counts = Counter(tokens)
        total = float(len(tokens))
        for token, count in counts.items():
            bucket = (hash(token) & 0x7FFFFFFF) % self.dimension
            sign = -1.0 if (hash(token + "#sign") & 1) else 1.0
            tf = count / total
            vector[bucket] += sign * (1.0 + math.log(1.0 + tf * total))

        # Light character n-gram signal so close phrases still match
        compact = re.sub(r"[^a-z0-9]+", "", (text or "").lower())
        for i in range(max(0, len(compact) - 2)):
            gram = compact[i : i + 3]
            bucket = (hash(gram) & 0x7FFFFFFF) % self.dimension
            vector[bucket] += 0.15

        norm = float(np.linalg.norm(vector))
        if norm > 0:
            vector /= norm
        return vector.tolist()
