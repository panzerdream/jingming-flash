import os
import pickle
import faiss
import numpy as np
from typing import List, Tuple

from config import settings, PROJECT_ROOT

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

_EMBEDDING_MODEL = None


def _get_model():
    global _EMBEDDING_MODEL
    if _EMBEDDING_MODEL is None:
        from sentence_transformers import SentenceTransformer
        _EMBEDDING_MODEL = SentenceTransformer("BAAI/bge-small-zh-v1.5")
    return _EMBEDDING_MODEL


class EmbeddingStore:
    def __init__(self):
        self.index: faiss.Index = None
        self.chunks = []
        self.dim = 512
        self._index_dir = str(PROJECT_ROOT / "data" / "vector_db" / "dense")

    def build_index(self, chunks: List, force: bool = False) -> int:
        faiss_path = os.path.join(self._index_dir, "faiss.index")
        chunks_path = os.path.join(self._index_dir, "chunks_dense.pkl")

        if not force and os.path.exists(faiss_path) and os.path.exists(chunks_path):
            self._load_index(faiss_path, chunks_path)
            return len(self.chunks)

        os.makedirs(self._index_dir, exist_ok=True)
        self.chunks = chunks

        if not chunks:
            return 0

        texts = [chunk.content for chunk in chunks]
        model = _get_model()
        embeddings = model.encode(texts, batch_size=256, show_progress_bar=True, normalize_embeddings=True)

        self.index = faiss.IndexFlatIP(self.dim)
        self.index.add(np.array(embeddings, dtype=np.float32))

        self._save_index(faiss_path, chunks_path)
        return len(self.chunks)

    def search(self, query: str, top_k: int = 10) -> List[Tuple[int, float]]:
        if self.index is None or not self.chunks:
            return []

        model = _get_model()
        q_emb = model.encode([query], normalize_embeddings=True)
        q_emb = np.array(q_emb, dtype=np.float32)

        scores, indices = self.index.search(q_emb, min(top_k, len(self.chunks)))

        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx >= 0 and score > 0:
                results.append((int(idx), float(score)))
        return results

    def _save_index(self, faiss_path: str, chunks_path: str):
        faiss.write_index(self.index, faiss_path)
        with open(chunks_path, "wb") as f:
            pickle.dump(self.chunks, f)

    def _load_index(self, faiss_path: str, chunks_path: str):
        self.index = faiss.read_index(faiss_path)
        with open(chunks_path, "rb") as f:
            self.chunks = pickle.load(f)
