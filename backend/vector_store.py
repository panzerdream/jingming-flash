import os
import pickle
import jieba
import numpy as np
import faiss
from sklearn.feature_extraction.text import TfidfVectorizer
from typing import List, Tuple

from config import settings
from knowledge_loader import get_knowledge_loader, Chunk


class VectorStore:
    def __init__(self):
        self.index: faiss.IndexFlatIP = None
        self.chunks: List[Chunk] = []
        self.vectorizer: TfidfVectorizer = None

    def _tokenize(self, text: str) -> str:
        """用 jieba 分词，以空格分隔"""
        return " ".join(jieba.cut(text))

    def build_index(self, force: bool = False) -> int:
        index_dir = os.path.join(settings.vector_db_path)
        index_path = os.path.join(index_dir, "index.faiss")
        chunks_path = os.path.join(index_dir, "chunks.pkl")
        vec_path = os.path.join(index_dir, "vectorizer.pkl")

        if not force and os.path.exists(index_path) and os.path.exists(chunks_path):
            self._load_index(index_path, chunks_path, vec_path)
            return len(self.chunks)

        os.makedirs(index_dir, exist_ok=True)

        loader = get_knowledge_loader(
            settings.knowledge_path,
            settings.chunk_size,
            settings.chunk_overlap,
        )
        self.chunks = loader.load_all()

        if not self.chunks:
            return 0

        # 构建 TF-IDF 向量
        texts = [chunk.content for chunk in self.chunks]
        tokenized = [self._tokenize(t) for t in texts]

        self.vectorizer = TfidfVectorizer(
            max_features=4096,
            sublinear_tf=True,
            norm="l2",
            analyzer="word",
        )
        embeddings = self.vectorizer.fit_transform(tokenized).toarray().astype(np.float32)

        dim = embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dim)  # 内积 = cosine (已 L2 归一化)
        self.index.add(embeddings)

        self._save_index(index_path, chunks_path, vec_path)
        return len(self.chunks)

    def search(self, query: str, top_k: int = None) -> List[Tuple[Chunk, float]]:
        if self.index is None or self.index.ntotal == 0:
            return []

        k = top_k or settings.top_k
        tokenized = self._tokenize(query)
        query_vec = self.vectorizer.transform([tokenized]).toarray().astype(np.float32)

        scores, indices = self.index.search(query_vec, k)
        results = []
        for score, idx in zip(scores[0], indices[0]):
            if idx != -1 and idx < len(self.chunks):
                results.append((self.chunks[idx], float(score)))

        return results

    def _save_index(self, index_path: str, chunks_path: str, vec_path: str):
        faiss.write_index(self.index, index_path)
        with open(chunks_path, "wb") as f:
            pickle.dump(self.chunks, f)
        with open(vec_path, "wb") as f:
            pickle.dump(self.vectorizer, f)

    def _load_index(self, index_path: str, chunks_path: str, vec_path: str):
        self.index = faiss.read_index(index_path)
        with open(chunks_path, "rb") as f:
            self.chunks = pickle.load(f)
        with open(vec_path, "rb") as f:
            self.vectorizer = pickle.load(f)


vector_store = VectorStore()
