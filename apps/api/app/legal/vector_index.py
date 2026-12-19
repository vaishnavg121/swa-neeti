"""Vectorised cosine scoring over stored chunk embeddings.

Retrieval used to score every chunk with a pure-Python cosine (7,417 statute chunks x
1,024 dimensions), which took ~10 s per query and blocked the event loop. The matrix is
built once per (repository, embedding profile, vector count) and reused.
"""
from __future__ import annotations

import threading
from typing import Callable, Iterable, Hashable
from weakref import WeakKeyDictionary

import numpy as np

_lock = threading.Lock()
_cache: WeakKeyDictionary[object, dict[str, tuple[int, int | None, "VectorIndex"]]] = WeakKeyDictionary()


class VectorIndex:
    def __init__(self, keys: list[Hashable], matrix: np.ndarray):
        self.keys = keys
        self.rows = {key: i for i, key in enumerate(keys)}
        self.matrix = matrix

    def scores(self, query: list[float]) -> dict[Hashable, float]:
        if not self.keys:
            return {}
        q = np.asarray(query, dtype=np.float32)
        if q.shape[0] != self.matrix.shape[1]:
            return {}
        norm = float(np.linalg.norm(q)) or 1.0
        values = self.matrix @ (q / norm)
        return dict(zip(self.keys, values.tolist()))


def vector_index(owner: object, profile_id: str, dimension_hint: int | None, items: Callable[[], Iterable[tuple[Hashable, list[float]]]], count: int) -> VectorIndex:
    """Return the cached index for ``owner``/``profile_id``; rebuild when the vector count changes."""
    with _lock:
        indexes = _cache.setdefault(owner, {})
        cached = indexes.get(profile_id)
        if cached is not None and cached[:2] == (count, dimension_hint):
            return cached[2]
        keys: list[Hashable] = []
        vectors: list[list[float]] = []
        dimension = dimension_hint
        for item_key, vector in items():
            if dimension is None:
                dimension = len(vector)
            if len(vector) != dimension:
                continue
            keys.append(item_key)
            vectors.append(vector)
        matrix = np.asarray(vectors, dtype=np.float32) if vectors else np.zeros((0, dimension or 1), dtype=np.float32)
        if len(matrix):
            norms = np.linalg.norm(matrix, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            matrix = matrix / norms
        index = VectorIndex(keys, matrix)
        indexes[profile_id] = (count, dimension_hint, index)
        return index


def corpus_index(repository: object, profile_id: str, dimension: int | None, items: Callable[[], Iterable[tuple[Hashable, list[float]]]], count: int) -> VectorIndex | None:
    """Vectors of a whole corpus: packed ones from a release file, or those stored with each chunk."""
    packed = getattr(repository, "packed_vectors", {}).get(profile_id)
    if packed is not None:
        return packed
    return vector_index(repository, profile_id, dimension, items, count) if count else None
