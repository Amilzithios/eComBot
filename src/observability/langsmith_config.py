"""
observability/langsmith_config.py — LangSmith tracing setup for eComBot.

Call `setup_tracing()` once at startup. After that every LiteLLM/LangChain
call is automatically traced.

Environment variables required (see .env.example):
    LANGSMITH_API_KEY
    LANGCHAIN_TRACING_V2=true
    LANGCHAIN_PROJECT=ecombot
"""
import os
import logging
from src.config.settings import settings

logger = logging.getLogger("ecombot.observability")


def setup_tracing() -> bool:
    """
    Enable LangSmith tracing if the API key is configured.

    Returns True if tracing was successfully enabled, False otherwise.
    """
    if not settings.langsmith_api_key:
        logger.warning("[LangSmith] LANGSMITH_API_KEY not set — tracing disabled.")
        return False

    os.environ["LANGCHAIN_API_KEY"] = settings.langsmith_api_key
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_PROJECT"] = settings.langchain_project

    logger.info(
        f"[LangSmith] ✅ Tracing enabled → project='{settings.langchain_project}'"
    )
    return True


def get_trace_metadata(agent_name: str, model: str) -> dict:
    """
    Build a metadata dict to attach to LangSmith runs.

    Usage:
        with langsmith.trace(metadata=get_trace_metadata("support_agent", "gpt-4o-mini")):
            ...
    """
    return {
        "agent": agent_name,
        "model": model,
        "project": settings.langchain_project,
        "env": os.getenv("ENV", "development"),
    }


def log_session_cost(session_id: str, tokens_in: int, tokens_out: int, model: str):
    """
    Log token cost for a session. In production this would push to LangSmith
    via the feedback API. Here we log locally for development.
    """
    # Approximate cost per 1K tokens (USD)
    cost_table = {
        "gpt-4o-mini": (0.00015, 0.00060),
        "gpt-4o": (0.00250, 0.01000),
        "gemini-2.5-flash": (0.000075, 0.000300),
        "gemini-2.5-pro": (0.00125, 0.01000),
    }
    model_key = next((k for k in cost_table if k in model), None)
    if model_key:
        in_cost, out_cost = cost_table[model_key]
        total = (tokens_in / 1000 * in_cost) + (tokens_out / 1000 * out_cost)
        logger.info(
            f"[Cost] session={session_id} model={model} "
            f"in={tokens_in} out={tokens_out} cost=${total:.6f}"
        )
    else:
        logger.info(
            f"[Cost] session={session_id} model={model} "
            f"in={tokens_in} out={tokens_out} (cost unknown)"
        )
