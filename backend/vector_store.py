import os
import pickle
import jieba
import numpy as np
from rank_bm25 import BM25Okapi
from typing import List, Tuple

from config import settings, PROJECT_ROOT
from knowledge_loader import get_knowledge_loader, Chunk

DICT_PATH = str(PROJECT_ROOT / "backend" / "data" / "stardew_dict.txt")
STOPWORDS_PATH = str(PROJECT_ROOT / "backend" / "data" / "stopwords.txt")

_SECTION_BOOST = 1.5
_SOURCE_BOOST = 1.3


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


class VectorStore:
    def __init__(self):
        self.bm25: BM25Okapi = None
        self.chunks: List[Chunk] = []
        self.tokenized_corpus: List[List[str]] = []

    def build_index(self, force: bool = False) -> int:
        index_dir = settings.vector_db_path
        bm25_path = os.path.join(index_dir, "bm25.pkl")
        chunks_path = os.path.join(index_dir, "chunks.pkl")
        corpus_path = os.path.join(index_dir, "corpus.pkl")

        if not force and os.path.exists(bm25_path) and os.path.exists(chunks_path):
            self._load_index(bm25_path, chunks_path, corpus_path)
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
        return len(self.chunks)

    def search(self, query: str, top_k: int = None, category: str = "") -> List[Tuple[Chunk, float]]:
        if self.bm25 is None or not self.chunks:
            return []

        k = top_k or settings.top_k
        tokenized_query = _tokenize(query)

        if not tokenized_query:
            return []

        base_scores = self.bm25.get_scores(tokenized_query)

        boosted_scores = self._apply_field_boost(base_scores, tokenized_query, category)

        top_indices = np.argsort(boosted_scores)[::-1][:k]

        results = []
        for idx in top_indices:
            score = float(boosted_scores[idx])
            if score > 0:
                results.append((self.chunks[idx], score))

        return results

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


vector_store = VectorStore()
