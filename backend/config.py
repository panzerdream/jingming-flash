import os
from pathlib import Path
from pydantic_settings import BaseSettings

PROJECT_ROOT = Path(__file__).resolve().parent.parent  # jingming/


class Settings(BaseSettings):
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com/v1"
    deepseek_model: str = "deepseek-chat"

    top_k: int = 5
    chunk_size: int = 800
    chunk_overlap: int = 100
    backend_port: int = 8100

    jwt_secret: str = "jingming-dev-secret-key-32-bytes-long!!"

    vector_db_path: str = str(PROJECT_ROOT / "data" / "vector_db")
    knowledge_path: str = str(PROJECT_ROOT / "data" / "knowledge")

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
