import os
import pickle
import time
from typing import List, Tuple

import faiss
import numpy as np
from openai import OpenAI

from config import settings
from knowledge_loader import get_knowledge_loader, Chunk


class VectorStore:
    def __init__(self):
        self.client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
        )
        self.index: faiss.IndexFlatL2 = None
        self.chunks: List[Chunk] = []

    def build_index(self, force: bool = False) -> int:
        index_dir = os.path.join(settings.vector_db_path)
        index_path = os.path.join(index_dir, "index.faiss")
        chunks_path = os.path.join(index_dir, "chunks.pkl")

        if not force and os.path.exists(index_path) and os.path.exists(chunks_path):
            self._load_index(index_path, chunks_path)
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

        embeddings = self._embed_chunks(self.chunks)
        dim = embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dim)
        self.index.add(embeddings)

        self._save_index(index_path, chunks_path)
        return len(self.chunks)

    def _embed_chunks(self, chunks: List[Chunk]) -> np.ndarray:
        texts = [chunk.content for chunk in chunks]
        embeddings = []
        batch_size = 32

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            resp = self.client.embeddings.create(
                model="text-embedding-v1",
                input=batch,
            )
            batch_embeddings = [item.embedding for item in resp.data]
            embeddings.extend(batch_embeddings)
            if i + batch_size < len(texts):
                time.sleep(0.3)

        return np.array(embeddings, dtype=np.float32)

    def search(self, query: str, top_k: int = None) -> List[Tuple[Chunk, float]]:
        if self.index is None or self.index.ntotal == 0:
            return []

        k = top_k or settings.top_k
        resp = self.client.embeddings.create(
            model="text-embedding-v1",
            input=[query],
        )
        query_embedding = np.array([resp.data[0].embedding], dtype=np.float32)

        distances, indices = self.index.search(query_embedding, k)
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx != -1 and idx < len(self.chunks):
                similarity = 1.0 / (1.0 + float(dist))
                results.append((self.chunks[idx], similarity))

        return results

    def _save_index(self, index_path: str, chunks_path: str):
        faiss.write_index(self.index, index_path)
        with open(chunks_path, "wb") as f:
            pickle.dump(self.chunks, f)

    def _load_index(self, index_path: str, chunks_path: str):
        self.index = faiss.read_index(index_path)
        with open(chunks_path, "rb") as f:
            self.chunks = pickle.load(f)


vector_store = VectorStore()
