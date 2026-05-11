import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    top_k: int = 5
    chunk_size: int = 800
    chunk_overlap: int = 100
    backend_port: int = 8100

    vector_db_path: str = "data/vector_db"
    knowledge_path: str = "data/knowledge"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
