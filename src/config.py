from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()


@dataclass
class Settings:
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_base_url: str = os.getenv("LLM_BASE_URL", "")
    model_fast: str = os.getenv("MODEL_FAST", "")
    model_smart: str = os.getenv("MODEL_SMART", "")


settings = Settings()
