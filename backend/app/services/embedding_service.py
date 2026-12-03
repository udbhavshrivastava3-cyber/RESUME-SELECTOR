"""Singleton embedding service.

Loads the sentence-transformer model ONCE per process (called from the FastAPI
lifespan). Falls back to a TF-IDF vectorizer if the model cannot be downloaded
so matching still works fully offline. Embeddings are L2-normalized so cosine
similarity is a dot product.
"""
import hashlib
import threading

import numpy as np

from app.config.settings import settings


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:32]


class EmbeddingService:
    def __init__(self):
        self.model = None
        self.model_name = settings.EMBEDDING_MODEL
        self.backend = "none"  # sentence-transformers | tfidf
        self._tfidf = None
        self._tfidf_lock = threading.Lock()
        self._fit_docs = []

    # ------------------------------------------------------------ lifecycle
    def load(self) -> str:
        """Load the model once at startup. Returns backend name."""
        if self.model is not None or self.backend == "tfidf":
            return self.backend
        try:
            from sentence_transformers import SentenceTransformer

            settings.MODEL_CACHE_DIR.mkdir(parents=True, exist_ok=True)
            self.model = SentenceTransformer(
                self.model_name, cache_folder=str(settings.MODEL_CACHE_DIR)
            )
            self.backend = "sentence-transformers"
        except Exception as exc:  # offline / no network / no wheel
            print(f"[embedding_service] ST model unavailable ({exc}); using TF-IDF fallback.")
            self.backend = "tfidf"
        return self.backend

    @property
    def ready(self) -> bool:
        return self.model is not None or self.backend == "tfidf"

    # -------------------------------------------------------------- encoding
    def encode_texts(self, texts: list) -> np.ndarray:
        """Encode a batch of texts into L2-normalized vectors."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        if self.model is not None:
            emb = self.model.encode(
                texts, batch_size=32, show_progress_bar=False,
                normalize_embeddings=True, convert_to_numpy=True,
            )
            return np.asarray(emb, dtype=np.float32)
        return self._encode_tfidf(texts)

    def _encode_tfidf(self, texts: list) -> np.ndarray:
        """TF-IDF fallback. Vectors are hashed to a fixed 384-dim space."""
        from sklearn.feature_extraction.text import TfidfVectorizer

        with self._tfidf_lock:
            all_docs = self._fit_docs + list(texts)
            for t in texts:
                if t not in self._fit_docs:
                    self._fit_docs.append(t)
            if len(self._fit_docs) > 500:
                self._fit_docs = self._fit_docs[-500:]
            try:
                self._tfidf = TfidfVectorizer(max_features=4096, stop_words="english")
                self._tfidf.fit(all_docs)
            except ValueError:
                self._tfidf = TfidfVectorizer(stop_words="english")
                self._tfidf.fit(all_docs)

        from sklearn.preprocessing import normalize

        mat = self._tfidf.transform(texts).toarray().astype(np.float32)
        # Deterministic feature hashing to fixed dimension for storage stability
        if mat.shape[1] != 384:
            hashed = np.zeros((mat.shape[0], 384), dtype=np.float32)
            features = self._tfidf.get_feature_names_out()
            for idx, feat in enumerate(features):
                slot = int(hashlib.md5(feat.encode()).hexdigest(), 16) % 384
                hashed[:, slot] += mat[:, idx]
            mat = hashed
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return normalize(mat)

    def embed_resume_text(self, text: str) -> list:
        return self.encode_texts([text])[0].tolist()

    def info(self) -> dict:
        return {
            "backend": self.backend,
            "model": self.model_name if self.backend == "sentence-transformers" else "tfidf-fallback",
            "ready": self.ready,
        }


embedding_service = EmbeddingService()
