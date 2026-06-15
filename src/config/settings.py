import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Settings:
    # API Keys
    openrouter_api_key: str = os.getenv("OPENROUTER_API_KEY", "")
    langsmith_api_key: str = os.getenv("LANGSMITH_API_KEY", "")

    # LLM Models
    model: str = os.getenv("MODEL", "openrouter/google/gemini-2.5-flash")
    deep_model: str = os.getenv("DEEP_MODEL", "openrouter/google/gemini-2.5-pro")
    backup_model: str = os.getenv("BACKUP_MODEL", "openrouter/openai/gpt-4o-mini")

    # DB & Caching
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///ecombot.db")
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    session_backend: str = os.getenv("SESSION_BACKEND", "memory")   # memory, database, redis
    vector_backend: str = os.getenv("VECTOR_BACKEND", "memory")     # memory, persistent
    chroma_persist_dir: str = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    rag_top_k: int = 3

    # LangSmith tracing
    langchain_tracing_v2: bool = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
    langchain_project: str = os.getenv("LANGCHAIN_PROJECT", "ecombot")

    # Voice (LiveKit)
    livekit_url: str = os.getenv("LIVEKIT_URL", "ws://localhost:7880")
    livekit_api_key: str = os.getenv("LIVEKIT_API_KEY", "")
    livekit_api_secret: str = os.getenv("LIVEKIT_API_SECRET", "")

settings = Settings()
