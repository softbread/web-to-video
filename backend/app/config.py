from pydantic_settings import BaseSettings
from typing import Optional, Literal


class Settings(BaseSettings):
    GEMINI_API_KEY: str
    MINIMAX_API_KEY: str = ""
    MINIMAX_GROUP_ID: str = ""
    ZHIPU_API_KEY: str = ""
    DATABASE_URL: str = "sqlite+aiosqlite:///./webtovideo.db"
    GEMINI_IMAGE_MODEL: str = "gemini-3-pro-image-preview"
    GEMINI_TEXT_MODEL: str = "gemini-3-flash-preview"
    MINIMAX_BASE_URL: str = "https://api.minimax.io"
    MINIMAX_TTS_URL: str = "https://api.minimaxi.chat"
    MINIMAX_MODEL: str = "MiniMax-Hailuo-2.3"

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
