import json
import asyncio
import uuid
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional

from fastapi import FastAPI, Request, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel
from openai import OpenAI
from sqlalchemy.orm import Session

from config import settings
from intent_classifier import intent_classifier
from vector_store import vector_store
from conversation import conversation_manager
from database import get_db, engine
from models import Base, User, Conversation, Message
from schemas import UserCreate, UserOut, Token, ConversationCreate, ConversationOut, ConversationDetail, MessageOut


Base.metadata.create_all(bind=engine)


import bcrypt
import jwt

SECRET_KEY = settings.jwt_secret or "jingming-dev-secret-change-in-production"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_access_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def get_current_user(token: Optional[str] = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Optional[User]:
    if not token:
        return None
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if not user_id:
            return None
        return db.query(User).filter(User.id == int(user_id)).first()
    except Exception:
        return None


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        count = vector_store.build_index()
        print(f"[启动] BM25 索引就绪，共 {count} 个文档块")
    except Exception as e:
        print(f"[启动] BM25 索引构建失败: {e}")
        print("[启动] 请确保 DEEPSEEK_API_KEY 已正确设置")
    yield


app = FastAPI(title="星露谷百事通 API", version="3.0.0", lifespan=lifespan)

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
    conversation_id: Optional[int] = None


class ClearRequest(BaseModel):
    session_id: str = ""


# ===== Auth =====

@app.post("/api/auth/register", response_model=UserOut)
def register(req: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.username == req.username).first():
        raise HTTPException(status_code=400, detail="用户名已存在")
    user = User(username=req.username, password_hash=hash_password(req.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post("/api/auth/login", response_model=Token)
def login(req: UserCreate, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = create_access_token({"sub": str(user.id)})
    return {"access_token": token}


@app.get("/api/auth/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(status_code=401, detail="未登录")
    return current_user


# ===== Conversations =====

@app.post("/api/conversations", response_model=ConversationOut)
def create_conversation(req: ConversationCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user:
        raise HTTPException(status_code=401, detail="未登录")
    conv = Conversation(user_id=current_user.id, title=req.title or "新对话")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


@app.get("/api/conversations", response_model=list[ConversationOut])
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user:
        raise HTTPException(status_code=401, detail="未登录")
    return db.query(Conversation).filter(Conversation.user_id == current_user.id).order_by(Conversation.updated_at.desc()).all()


@app.get("/api/conversations/{conv_id}", response_model=ConversationDetail)
def get_conversation(conv_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user:
        raise HTTPException(status_code=401, detail="未登录")
    conv = db.query(Conversation).filter(Conversation.id == conv_id, Conversation.user_id == current_user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")
    return conv


@app.delete("/api/conversations/{conv_id}")
def delete_conversation(conv_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not current_user:
        raise HTTPException(status_code=401, detail="未登录")
    conv = db.query(Conversation).filter(Conversation.id == conv_id, Conversation.user_id == current_user.id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="对话不存在")
    db.delete(conv)
    db.commit()
    return {"status": "ok"}


# ===== Query =====

@app.post("/api/query")
async def query(req: QueryRequest, current_user: Optional[User] = Depends(get_current_user), db: Session = Depends(get_db)):
    session_id = str(uuid.uuid4())
    conv_id = req.conversation_id

    # Load previous messages if conversation_id provided
    previous_messages = []
    if current_user and conv_id:
        conv = db.query(Conversation).filter(Conversation.id == conv_id, Conversation.user_id == current_user.id).first()
        if conv:
            for msg in conv.messages:
                previous_messages.append({"role": msg.role, "content": msg.content})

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

        # Build message list for LLM
        system_content = f"{SYSTEM_PROMPT_PREFIX}\n\n{CATEGORY_PROMPTS.get(category, CATEGORY_PROMPTS['闲聊'])}\n\n{CHAT_SYSTEM_PROMPT}"
        if context:
            system_content += f"\n\n参考知识库：\n{context}"

        messages = [{"role": "system", "content": system_content}]
        for msg in previous_messages[-10:]:  # keep last 10 messages for context window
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

            # Save to DB if logged in
            if current_user and conv_id:
                conv = db.query(Conversation).filter(Conversation.id == conv_id, Conversation.user_id == current_user.id).first()
                if conv:
                    db.add(Message(conversation_id=conv.id, role="user", content=req.query))
                    db.add(Message(conversation_id=conv.id, role="assistant", content=full_response, intent=category))
                    conv.updated_at = datetime.utcnow()
                    db.commit()

            yield {"type": "done", "data": "", "conversation_id": conv_id}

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


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "index_size": len(vector_store.chunks),
    }


@app.post("/api/clear")
async def clear(req: ClearRequest):
    conversation_manager.clear(req.session_id)
    return {"status": "ok", "message": "会话已清空"}
