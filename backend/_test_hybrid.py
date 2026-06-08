"""混合检索质量测试：对比 BM25-only vs Dense-only vs Hybrid(RRF)"""
from vector_store import vector_store
from embedding_store import EmbeddingStore

vector_store.build_index()

print(f"\n索引总块数: {len(vector_store.chunks)}\n")

queries = [
    ("塞巴斯蒂安喜欢什么", "人物"),
    ("紫发女孩是谁", "人物"),
    ("第一年春天种什么", "攻略"),
    ("上古水果怎么获得", "物品"),
    ("春季钓鱼地点", "物品"),
    ("矿洞怪物分布", "攻略"),
]

dense_only = EmbeddingStore()
dense_only.build_index(vector_store.chunks, force=False)

for q, cat in queries:
    print(f"=== 「{q}」 ===")

    # BM25 only
    bm25 = vector_store._bm25_search(q, 5, cat)
    print(f"  [BM25]   {len(bm25)} hits")
    for rank, (idx, score) in enumerate(bm25[:3]):
        c = vector_store.chunks[idx]
        print(f"    #{rank+1} [{score:.3f}] {c.source_file} :: {c.section[:35]}")

    # Dense only
    dense = dense_only.search(q, 5)
    print(f"  [Dense]  {len(dense)} hits")
    for rank, (idx, score) in enumerate(dense[:3]):
        c = vector_store.chunks[idx]
        print(f"    #{rank+1} [{score:.3f}] {c.source_file} :: {c.section[:35]}")

    # Hybrid
    hybrid = vector_store.search(q, top_k=5, category=cat)
    print(f"  [Hybrid] {len(hybrid)} hits")
    for rank, (chunk, score) in enumerate(hybrid[:3]):
        print(f"    #{rank+1} [{score:.4f}] {chunk.source_file} :: {chunk.section[:35]}")
    print()
