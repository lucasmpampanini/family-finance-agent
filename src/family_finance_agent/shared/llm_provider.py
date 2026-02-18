from __future__ import annotations

import os
from typing import Any

from family_finance_agent.shared.config import Settings


SUPPORTED_PROVIDERS = {"openrouter", "openai"}


def configure_llm_provider(settings: Settings) -> None:
    provider = settings.llm_provider.strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        supported = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise ValueError(f"LLM_PROVIDER invalido: {settings.llm_provider}. Use: {supported}")

    if provider == "openrouter":
        if not settings.openrouter_api_key.strip():
            raise ValueError("Defina OPENROUTER_API_KEY no .env")

        os.environ["OPENAI_API_KEY"] = settings.openrouter_api_key
        os.environ["OPENAI_BASE_URL"] = settings.openrouter_base_url

        if settings.openrouter_http_referer.strip():
            os.environ["OPENROUTER_HTTP_REFERER"] = settings.openrouter_http_referer

        if settings.openrouter_app_name.strip():
            os.environ["OPENROUTER_APP_NAME"] = settings.openrouter_app_name

        return

    if not settings.openai_api_key.strip():
        raise ValueError("Defina OPENAI_API_KEY no .env")

    os.environ["OPENAI_API_KEY"] = settings.openai_api_key
    if settings.openai_base_url.strip():
        os.environ["OPENAI_BASE_URL"] = settings.openai_base_url


def build_openai_chat_kwargs(settings: Settings) -> dict[str, Any]:
    provider = settings.llm_provider.strip().lower()

    kwargs: dict[str, Any] = {
        "id": settings.agno_model,
        "temperature": settings.agno_temperature,
        "max_tokens": settings.agno_max_tokens,
        "max_completion_tokens": settings.agno_max_tokens,
        "timeout": settings.agno_timeout_seconds,
    }

    if provider == "openrouter":
        kwargs["api_key"] = settings.openrouter_api_key
        kwargs["base_url"] = settings.openrouter_base_url

        headers: dict[str, str] = {}
        if settings.openrouter_http_referer.strip():
            headers["HTTP-Referer"] = settings.openrouter_http_referer
        if settings.openrouter_app_name.strip():
            headers["X-Title"] = settings.openrouter_app_name
        if headers:
            kwargs["extra_headers"] = headers

        return kwargs

    kwargs["api_key"] = settings.openai_api_key
    if settings.openai_base_url.strip():
        kwargs["base_url"] = settings.openai_base_url

    return kwargs
