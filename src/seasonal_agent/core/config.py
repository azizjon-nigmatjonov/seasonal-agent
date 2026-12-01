import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]
Effort = Literal["low", "medium", "high", "xhigh", "max"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        # The second file, when given, wins: a server adds its own tokens to the key in .env.
        env_file=(ROOT / ".env", os.environ.get("SEASONAL_ENV_FILE", "")),
        extra="ignore",
    )

    env: Literal["development", "production", "test"] = "development"
    host: str = "127.0.0.1"
    port: int = 8430
    data_dir: Path = ROOT / "data"
    timezone: str = "Asia/Tashkent"

    anthropic_api_key: str = ""
    anthropic_base_url: str = ""
    agent_model: str = "claude-opus-5-5"
    review_model: str = "claude-opus-5-5"
    chat_effort: Effort = "medium"
    review_effort: Effort = "low"
    claude_fallbacks: bool = True
    daily_budget_usd: float = 5.0
    mock_llm: bool = False

    gateway_url: str = "http://127.0.0.1:8420"
    internal_token: str = Field(default="dev-internal-token-change-me", min_length=16)
    agent_token: str = Field(default="dev-agent-token-change-me", min_length=16)

    max_rounds: int = 8
    max_tokens: int = 16000
    max_tool_result_chars: int = 8000
    history_messages: int = 20

    def check(self) -> None:
        if self.env == "production" and self.mock_llm:
            raise RuntimeError("MOCK_LLM must be off in production")
        if self.env == "production" and "change-me" in self.internal_token + self.agent_token:
            raise RuntimeError("Set INTERNAL_TOKEN and AGENT_TOKEN in production")


@lru_cache
def get_settings() -> Settings:
    return Settings()
