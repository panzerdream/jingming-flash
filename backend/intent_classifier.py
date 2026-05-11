import json
from openai import OpenAI
from config import settings


INTENT_SYSTEM_PROMPT = """你是一个意图分类器，判断用户关于星露谷物语的提问属于哪种类型。

分类规则：
- "人物"：询问NPC角色信息，如喜好、生日、住址、关系、行程等
- "物品"：询问游戏物品，如作物、矿物、工具、食物、鱼类的价格、用途、获取方式等
- "攻略"：询问游戏玩法、任务流程、技巧策略等
- "闲聊"：打招呼、寒暄、与游戏无关的问题

请以JSON格式返回：
{"category": "人物|物品|攻略|闲聊", "confidence": "high|medium|low"}
只返回JSON，不要其他内容。"""


class IntentClassifier:
    def __init__(self):
        self.client = OpenAI(
            api_key=settings.deepseek_api_key,
            base_url=settings.deepseek_base_url,
        )

    def classify(self, query: str) -> dict:
        try:
            response = self.client.chat.completions.create(
                model=settings.deepseek_model,
                messages=[
                    {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                    {"role": "user", "content": query},
                ],
                temperature=0.0,
                max_tokens=64,
                response_format={"type": "json_object"},
            )
            result = json.loads(response.choices[0].message.content.strip())
            return {
                "category": result.get("category", "闲聊"),
                "confidence": result.get("confidence", "medium"),
            }
        except Exception:
            return {"category": "闲聊", "confidence": "low"}


intent_classifier = IntentClassifier()
