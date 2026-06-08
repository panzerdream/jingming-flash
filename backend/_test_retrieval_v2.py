"""检索质量对比测试（wiki 补充前后）"""
from vector_store import vector_store, _tokenize

vector_store.build_index()

print(f"\nBM25 索引总块数: {len(vector_store.chunks)}\n")

queries = [
    ("塞巴斯蒂安几点起床", "人物"),
    ("第一年春天该做什么", "攻略"),
    ("矿洞每层有什么怪物", "攻略"),
    ("哈维的生日和最喜欢的礼物", "人物"),
    ("上古水果怎么种", "物品"),
    ("秋季作物有哪些", "攻略"),
    ("怎么提升钓鱼技能", "攻略"),
    ("春季能钓到什么鱼", "物品"),
]

for q, cat in queries:
    print(f"=== 「{q}」  (intent={cat}) ===")
    results = vector_store.search(q, top_k=5, category=cat)
    for i, (chunk, score) in enumerate(results[:3], 1):
        src = chunk.source_file
        sec = chunk.section[:40]
        print(f"  #{i} [{score:.3f}] {src} :: {sec}")
    print()
