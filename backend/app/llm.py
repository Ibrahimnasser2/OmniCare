"""Optional LLM client. Defaults to mock so the app runs with zero cost."""

from __future__ import annotations

import logging
from typing import Any

from app.config import get_settings

logger = logging.getLogger(__name__)

_model: Any | None = None
_loaded = False


def get_chat_model() -> Any | None:
    """Return a LangChain chat model, or None when using the mock provider."""
    global _model, _loaded
    if _loaded:
        return _model

    settings = get_settings()
    provider = settings.provider
    _loaded = True

    if provider in {"mock", "none", ""}:
        logger.info("LLM provider is '%s'; using deterministic local generation", provider)
        _model = None
        return None

    try:
        from langchain_openai import ChatOpenAI
    except ImportError:
        logger.warning("langchain-openai is not installed; falling back to mock generation")
        _model = None
        return None

    if provider == "openai":
        if not settings.openai_api_key:
            logger.warning("OPENAI_API_KEY missing; falling back to mock generation")
            _model = None
            return None
        kwargs: dict[str, Any] = {
            "model": settings.model_name,
            "api_key": settings.openai_api_key,
            "temperature": 0,
        }
        if settings.openai_base_url:
            kwargs["base_url"] = settings.openai_base_url
        _model = ChatOpenAI(**kwargs)
        return _model

    if provider == "groq":
        if not settings.groq_api_key:
            logger.warning("GROQ_API_KEY missing; falling back to mock generation")
            _model = None
            return None
        _model = ChatOpenAI(
            model=settings.model_name or "llama-3.1-8b-instant",
            api_key=settings.groq_api_key,
            base_url="https://api.groq.com/openai/v1",
            temperature=0,
        )
        return _model

    if provider == "ollama":
        _model = ChatOpenAI(
            model=settings.model_name or "llama3.1",
            api_key="ollama",
            base_url=settings.ollama_base_url,
            temperature=0,
        )
        return _model

    logger.warning("Unknown LLM_PROVIDER '%s'; using mock generation", provider)
    _model = None
    return None


def reset_chat_model() -> None:
    global _model, _loaded
    _model = None
    _loaded = False


def generate_text(prompt: str, system: str | None = None) -> str | None:
    """Best-effort LLM generation. Returns None when no model is configured or the call fails."""
    model = get_chat_model()
    if model is None:
        return None
    try:
        from langchain_core.messages import HumanMessage, SystemMessage

        messages = []
        if system:
            messages.append(SystemMessage(content=system))
        messages.append(HumanMessage(content=prompt))
        result = model.invoke(messages)
        content = getattr(result, "content", None)
        if isinstance(content, str) and content.strip():
            return content.strip()
    except Exception:
        logger.exception("LLM generation failed; using local fallback response")
    return None
