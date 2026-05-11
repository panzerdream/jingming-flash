# 🌾 星露谷百事通 · 景明

基于 **DeepSeek + FAISS + RAG** 的星露谷物语（Stardew Valley）知识库智能问答系统。

> 从阿里云百炼混合 RAG 系统精简重构而来，专注核心链路，响应更快，附带星露谷物语 8-bit 像素风互动界面。

---

## ✨ 特性

- 🧠 **意图识别** — DeepSeek 自动判定人物 / 物品 / 攻略 / 闲聊四类意图
- 🔍 **向量检索** — FAISS 高效语义检索，精准定位知识库片段
- 💬 **流式对话** — SSE 逐字推送，打字机效果实时展示
- 🌿 **DeepSeek 驱动** — 全部 LLM 调用基于 DeepSeek API（Chat + Embedding）
- 🎮 **星露谷像素风 UI** — 暖棕 + 草绿 + 落日橙配色，HUD 状态栏，8-bit 动画
- ⚡ **精简架构** — 去除 GraphRAG、BM25、工具系统、Redis 等复杂模块

---

## 🏗️ 系统架构

```
用户提问 → Vue 前端 → FastAPI
                          │
                    ┌─────▼──────┐
                    │  意图识别   │ ← DeepSeek Chat
                    └─────┬──────┘
                          │
                    ┌─────▼──────┐
                    │  FAISS 检索 │ ← DeepSeek Embedding
                    └─────┬──────┘
                          │
                    ┌─────▼──────┐
                    │ 答案生成    │ ← DeepSeek Chat (SSE 流式)
                    └────────────┘
```

---

## 📦 项目结构

```
new_rag/
├── backend/                  # FastAPI 后端 (端口 8100)
│   ├── main.py               # API 入口 + SSE 流式
│   ├── config.py             # 配置管理
│   ├── intent_classifier.py  # 意图识别
│   ├── vector_store.py       # FAISS 向量存储
│   ├── knowledge_loader.py   # Markdown 分块加载
│   ├── conversation.py       # 会话管理
│   └── requirements.txt
├── frontend/                 # Vue 3 前端 (端口 5175)
│   ├── src/App.vue           # 像素风聊天界面
│   ├── vite.config.js
│   └── package.json
├── data/
│   └── knowledge/            # 知识库 Markdown
│       ├── 人物.md
│       ├── 物品.md
│       └── 节日.md
└── docs/                     # 设计文档
```

---

## 🚀 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- DeepSeek API Key

### 1. 克隆项目

```bash
git clone https://gitee.com/panzerdream/jingming.git
cd jingming
```

### 2. 配置 API Key

```bash
cp backend/.env.example backend/.env
```

编辑 `backend/.env`，填入 Key：

```env
DEEPSEEK_API_KEY=sk-your-api-key-here
```

### 3. 启动后端

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8100
```

启动时会自动构建 FAISS 索引（首次约需 10-30 秒）。

### 4. 启动前端

```bash
cd frontend
npm install
npm run dev
```

浏览器打开 `http://localhost:5175/` 即可使用。

---

## 🔌 API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/query` | 查询接口（SSE 流式返回） |
| `POST` | `/api/clear` | 清空会话 |
| `GET` | `/api/health` | 健康检查 |

**查询请求示例**：

```json
{
  "query": "阿比盖尔喜欢什么礼物？",
  "session_id": ""
}
```

---

## 🎨 意图分类

| 意图 | 示例 | 检索策略 |
|------|------|---------|
| 🎭 人物 | "塞巴斯蒂安几点起床？" | 人物知识库优先 |
| 📦 物品 | "上古水果怎么种？" | 物品知识库优先 |
| 📖 攻略 | "第一年春天该做什么？" | 全量检索 |
| 💬 闲聊 | "你好呀" | 跳过检索 |

---

## ⚙️ 配置项

| 环境变量 | 默认值 | 说明 |
|----------|--------|------|
| `DEEPSEEK_API_KEY` | — | **必填**，DeepSeek API 密钥 |
| `DEEPSEEK_BASE_URL` | `https://api.deepseek.com/v1` | API 地址 |
| `DEEPSEEK_MODEL` | `deepseek-chat` | 对话模型 |
| `TOP_K` | `5` | 检索返回文档数 |
| `CHUNK_SIZE` | `800` | 文档分块大小 |
| `CHUNK_OVERLAP` | `100` | 分块重叠字符数 |
| `BACKEND_PORT` | `8100` | 后端端口 |

---

## 📝 扩展知识库

在 `data/knowledge/` 下添加 Markdown 文件即可，支持多级目录。按 `##` 标题自动分块。

```markdown
## 作物名称

作物的详细描述、价格、生长周期等信息。
```

删除 `data/vector_db/` 目录后重启服务会自动重建索引。

---

## 🛠️ 技术栈

| 层级 | 技术 |
|------|------|
| LLM | DeepSeek Chat + Embedding |
| 向量检索 | FAISS |
| 后端框架 | FastAPI + Uvicorn |
| 前端框架 | Vue 3 + Vite |
| Markdown 渲染 | marked |
| 字体 | Press Start 2P + Noto Sans SC |

---

## 📄 许可

MIT License
