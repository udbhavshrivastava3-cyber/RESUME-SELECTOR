"""Cosine similarity helpers (vectors are pre-normalized by embedding_service)."""
import numpy as np


def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Cosine similarity between two vectors; safe for zero vectors."""
    a = np.asarray(a, dtype=np.float32).flatten()
    b = np.asarray(b, dtype=np.float32).flatten()
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return 0.0
    return float(np.dot(a, b) / (na * nb))


def cosine_matrix(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """Pairwise cosine similarity between rows of A and rows of B."""
    A = np.atleast_2d(np.asarray(A, dtype=np.float32))
    B = np.atleast_2d(np.asarray(B, dtype=np.float32))
    na = np.linalg.norm(A, axis=1, keepdims=True)
    nb = np.linalg.norm(B, axis=1, keepdims=True)
    na[na == 0] = 1.0
    nb[nb == 0] = 1.0
    return (A / na) @ (B / nb).T


def semantic_to_score(sim: float) -> float:
    """Map cosine similarity in [-1, 1] (practically [0,1] for text) to 0-100.

    Cosine values for unrelated resume/job text typically sit around 0.0-0.2;
    strong matches reach 0.6-0.8. A mild rescale spreads the usable range.
    """
    clipped = max(0.0, min(1.0, sim))
    return float(round(min(100.0, clipped * 115.0), 2))
