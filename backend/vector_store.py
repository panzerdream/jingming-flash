import os
import pickle
import jieba
import numpy as np
from rank_bm25 import BM25Okapi
from typing import List, Tuple

from config import settings, PROJECT_ROOT
from knowledge_loader import get_knowledge_loader, Chunk
from embedding_store import EmbeddingStore

DICT_PATH = str(PROJECT_ROOT / "backend" / "data" / "stardew_dict.txt")
STOPWORDS_PATH = str(PROJECT_ROOT / "backend" / "data" / "stopwords.txt")

_SECTION_BOOST = 1.5
_SOURCE_BOOST = 1.3
_RRF_K = 60


def _load_stopwords() -> set:
    stopwords = set()
    if os.path.exists(STOPWORDS_PATH):
        with open(STOPWORDS_PATH, "r", encoding="utf-8") as f:
            for line in f:
                word = line.strip()
                if word and not word.startswith("#"):
                    stopwords.add(word)
    return stopwords


def _load_custom_dict():
    if os.path.exists(DICT_PATH):
        jieba.load_userdict(DICT_PATH)


_load_custom_dict()
_stopwords = _load_stopwords()


def _tokenize(text: str) -> List[str]:
    tokens = jieba.lcut(text)
    return [t for t in tokens if t.strip() and t not in _stopwords]


class HybridStore:
    def __init__(self):
        self.bm25: BM25Okapi = None
        self.dense = EmbeddingStore()
        self.chunks: List[Chunk] = []
        self.tokenized_corpus: List[List[str]] = []

    def build_index(self, force: bool = False) -> int:
        index_dir = settings.vector_db_path
        bm25_path = os.path.join(index_dir, "bm25.pkl")
        chunks_path = os.path.join(index_dir, "chunks.pkl")
        corpus_path = os.path.join(index_dir, "corpus.pkl")

        if not force and os.path.exists(bm25_path) and os.path.exists(chunks_path):
            self._load_index(bm25_path, chunks_path, corpus_path)
            self.dense.build_index(self.chunks, force=False)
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

        self.tokenized_corpus = [_tokenize(chunk.content) for chunk in self.chunks]
        self.bm25 = BM25Okapi(self.tokenized_corpus)

        self._save_index(bm25_path, chunks_path, corpus_path)
        self.dense.build_index(self.chunks, force=True)
        return len(self.chunks)

    def search(self, query: str, top_k: int = None, category: str = "") -> List[Tuple[Chunk, float]]:
        if not self.chunks:
            return []

        k = top_k or settings.top_k
        k_fetch = k * 3

        bm25_results = self._bm25_search(query, k_fetch, category)
        dense_results = self.dense.search(query, k_fetch)

        return self._rrf_fuse(bm25_results, dense_results, k)

    def _bm25_search(self, query: str, top_k: int, category: str) -> List[Tuple[int, float]]:
        if self.bm25 is None:
            return []

        tokenized_query = _tokenize(query)
        if not tokenized_query:
            return []

        base_scores = self.bm25.get_scores(tokenized_query)
        boosted_scores = self._apply_field_boost(base_scores, tokenized_query, category)

        top_indices = np.argsort(boosted_scores)[::-1][:top_k]
        return [(int(idx), float(boosted_scores[idx])) for idx in top_indices if boosted_scores[idx] > 0]

    def _apply_field_boost(self, base_scores: np.ndarray, query_tokens: List[str], category: str = "") -> np.ndarray:
        scores = base_scores.copy()
        for i, chunk in enumerate(self.chunks):
            boost = 1.0
            section_tokens = set(_tokenize(chunk.section)) if chunk.section else set()
            query_set = set(query_tokens)
            section_overlap = len(section_tokens & query_set)
            if section_overlap > 0:
                boost *= _SECTION_BOOST * section_overlap

            source = chunk.source_file.lower()
            if category == "人物" and ("人物" in source or "居民" in source):
                boost *= _SOURCE_BOOST
            elif category == "物品" and "物品" in source:
                boost *= _SOURCE_BOOST
            elif category == "攻略" and ("节日" in source or "攻略" in source):
                boost *= _SOURCE_BOOST

            content_tokens = set(self.tokenized_corpus[i]) if i < len(self.tokenized_corpus) else set()
            name_overlap = len(query_set & content_tokens)
            if name_overlap >= 2:
                boost *= 1.0 + 0.3 * name_overlap

            scores[i] *= boost
        return scores

    def _rrf_fuse(
        self,
        bm25_results: List[Tuple[int, float]],
        dense_results: List[Tuple[int, float]],
        top_k: int,
    ) -> List[Tuple[Chunk, float]]:
        scores = {}

        for rank, (idx, _) in enumerate(bm25_results):
            scores[idx] = scores.get(idx, 0.0) + 1.0 / (_RRF_K + rank + 1)

        for rank, (idx, _) in enumerate(dense_results):
            scores[idx] = scores.get(idx, 0.0) + 1.0 / (_RRF_K + rank + 1)

        sorted_indices = sorted(scores.keys(), key=lambda i: scores[i], reverse=True)
        return [(self.chunks[i], scores[i]) for i in sorted_indices[:top_k]]

    def _save_index(self, bm25_path: str, chunks_path: str, corpus_path: str):
        with open(bm25_path, "wb") as f:
            pickle.dump(self.bm25, f)
        with open(chunks_path, "wb") as f:
            pickle.dump(self.chunks, f)
        with open(corpus_path, "wb") as f:
            pickle.dump(self.tokenized_corpus, f)

    def _load_index(self, bm25_path: str, chunks_path: str, corpus_path: str):
        with open(bm25_path, "rb") as f:
            self.bm25 = pickle.load(f)
        with open(chunks_path, "rb") as f:
            self.chunks = pickle.load(f)
        with open(corpus_path, "rb") as f:
            self.tokenized_corpus = pickle.load(f)


vector_store = HybridStore()
