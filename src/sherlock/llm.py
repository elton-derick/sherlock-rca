"""Thin LLM wrapper that picks OpenAI or Azure based on config."""
from __future__ import annotations

from typing import Any

from langchain_openai import AzureChatOpenAI, ChatOpenAI

from sherlock.config import get_settings


def chat_model(strong: bool = False, **kwargs: Any):
    s = get_settings()
    model_name = s.openai_strong_model if strong else s.openai_model
    if s.llm_provider == "azure":
        return AzureChatOpenAI(
            azure_endpoint=s.azure_openai_endpoint,
            api_key=s.azure_openai_api_key,
            azure_deployment=s.azure_openai_deployment,
            api_version=s.azure_openai_api_version,
            temperature=0,
            **kwargs,
        )
    return ChatOpenAI(
        model=model_name,
        api_key=s.openai_api_key or "sk-noop",
        temperature=0,
        **kwargs,
    )
