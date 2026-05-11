import uuid
from collections import OrderedDict
from typing import List, Dict


class Message:
    def __init__(self, role: str, content: str):
        self.role = role
        self.content = content

    def to_dict(self) -> dict:
        return {"role": self.role, "content": self.content}


class Conversation:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.history: List[Message] = []

    def add_user_message(self, content: str):
        self.history.append(Message("user", content))

    def add_assistant_message(self, content: str):
        self.history.append(Message("assistant", content))

    def get_history(self, max_turns: int = 10) -> List[dict]:
        turns = self.history[-(max_turns * 2):]
        return [msg.to_dict() for msg in turns]

    def clear(self):
        self.history = []


class ConversationManager:
    def __init__(self, max_sessions: int = 1000):
        self._sessions: OrderedDict[str, Conversation] = OrderedDict()
        self.max_sessions = max_sessions

    def get_or_create(self, session_id: str = None) -> Conversation:
        if session_id and session_id in self._sessions:
            return self._sessions[session_id]

        new_id = session_id or str(uuid.uuid4())
        conv = Conversation(new_id)
        self._sessions[new_id] = conv

        if len(self._sessions) > self.max_sessions:
            self._sessions.popitem(last=False)

        return conv

    def clear(self, session_id: str):
        if session_id in self._sessions:
            self._sessions[session_id].clear()

    def remove(self, session_id: str):
        self._sessions.pop(session_id, None)


conversation_manager = ConversationManager()
