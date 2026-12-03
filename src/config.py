from dataclasses import dataclass
from dotenv import load_dotenv
import os

load_dotenv()


@dataclass
class Settings:
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    model_fast: str = os.getenv("MODEL_FAST", "deepseek/deepseek-r1-distill-llama-70b")
    model_smart: str = os.getenv("MODEL_SMART", "anthropic/claude-opus-4-5")


settings = Settings()
