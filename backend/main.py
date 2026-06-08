import json
import asyncio
import uuid
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from openai import OpenAI


from config import settings
from intent_classifier import intent_classifier
from vector_store import vector_store
from conversation import conversation_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        count = vector_store.build_index()
        print(f"[启动] BM25 索引就绪，共 {count} 个文档块")
    except Exception as e:
        print(f"[启动] BM25 索引构建失败: {e}")
        print("[启动] 请确保 DEEPSEEK_API_KEY 已正确设置")
    yield


app = FastAPI(title="星露谷百事通 API", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

llm_client = OpenAI(
    api_key=settings.deepseek_api_key,
    base_url=settings.deepseek_base_url,
)


SYSTEM_PROMPT_PREFIX = """你叫「景明」，是星露谷百事通助手，一位热爱星露谷物语的资深玩家。"""

CATEGORY_PROMPTS = {
    "人物": "用户正在查询星露谷物语的人物信息。请像一位热情的导游，生动介绍这个角色的特点、喜好、生日、住址和人际关系。用轻松活泼的语气，适当加入游戏中的趣闻。",
    "物品": "用户正在查询星露谷物语的物品信息。请提供准确的物品说明，包括用途、获取方式、价格等实用信息。用清晰有条理的方式呈现，可以适当给出小技巧。",
    "攻略": "用户正在咨询游戏攻略。请提供实用的策略建议和步骤指引，用鼓励的语气帮助玩家解决问题。如涉及具体数据可列出关键信息。",
    "闲聊": "用户正在闲聊或打招呼。请友好回应，保持星露谷物语主题的温暖氛围，可以聊聊游戏中的趣事。",
}

CHAT_SYSTEM_PROMPT = """你只需要回答与星露谷物语相关的问题。
如果用户问与游戏无关的问题，请礼貌地引导回星露谷的话题。
回答用中文，风格温暖友好，像一位农场老友。"""


class QueryRequest(BaseModel):
    query: str
    session_id: str = ""


class ClearRequest(BaseModel):
    session_id: str = ""


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "index_size": len(vector_store.chunks),
    }


@app.post("/api/query")
async def query(req: QueryRequest):
    session_id = req.session_id or str(uuid.uuid4())

    async def event_stream() -> AsyncGenerator[dict, None]:
        intent = intent_classifier.classify(req.query)
        category = intent["category"]

        yield {"type": "intent", "data": intent}

        if category == "闲聊":
            context = ""
        else:
            results = vector_store.search(req.query, category=category)
            if results:
                max_score = results[0][1]
                threshold = max_score * 0.5
                context = "\n\n".join(
                    f"[来源: {chunk.source_file}]\n{chunk.content}"
                    for chunk, score in results
                    if score >= threshold
                )
            else:
                context = ""

        conv = conversation_manager.get_or_create(session_id)
        conv.add_user_message(req.query)
        history = conv.get_history()
        recent = history[:-1] if history else []

        system_content = f"{SYSTEM_PROMPT_PREFIX}\n\n{CATEGORY_PROMPTS.get(category, CATEGORY_PROMPTS['闲聊'])}\n\n{CHAT_SYSTEM_PROMPT}"
        if context:
            system_content += f"\n\n参考知识库：\n{context}"

        messages = [{"role": "system", "content": system_content}]
        for msg in recent:
            messages.append(msg)
        messages.append({"role": "user", "content": req.query})

        try:
            stream = llm_client.chat.completions.create(
                model=settings.deepseek_model,
                messages=messages,
                temperature=0.7,
                max_tokens=2048,
                stream=True,
            )

            full_response = ""
            for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    text = chunk.choices[0].delta.content
                    full_response += text
                    yield {"type": "chunk", "data": text}
                    await asyncio.sleep(0.01)

            conv.add_assistant_message(full_response)
            yield {"type": "done", "data": "", "session_id": session_id}

        except Exception as e:
            yield {"type": "error", "data": f"生成回答时出错: {str(e)}"}

    return StreamingResponse(
        _sse_wrapper(event_stream()),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def _sse_wrapper(generator: AsyncGenerator[dict, None]):
    async for data in generator:
        yield f"data: {json.dumps(data, ensure_ascii=False)}\n\n"
    yield "data: [DONE]\n\n"
    await asyncio.sleep(0.05)


@app.post("/api/clear")
async def clear(req: ClearRequest):
    conversation_manager.clear(req.session_id)
    return {"status": "ok", "message": "会话已清空"}
