"""Pluggable LLM. Pick with SPF_LLM = none | groq | openai | ollama.

"none" means no LLM at all: each reason is then built from database facts,
so the project works with zero keys.
"""
from __future__ import annotations

from . import config

DEFAULT_MODELS = {
    "groq": "openai/gpt-oss-20b",
    "openai": "gpt-4o-mini",
    "ollama": "llama3.2",
}


def get_llm(provider: str | None = None, model: str | None = None):
    provider = (provider or config.LLM_PROVIDER).lower()
    model = model or config.LLM_MODEL or DEFAULT_MODELS.get(provider, "")
    if provider == "none":
        return None
    if provider == "groq":
        from langchain_groq import ChatGroq  # free tier, needs GROQ_API_KEY

        return ChatGroq(model=model, temperature=0, timeout=15, reasoning_effort="low")
    if provider == "openai":
        from langchain_openai import ChatOpenAI  # needs OPENAI_API_KEY

        return ChatOpenAI(model=model, temperature=0)
    if provider == "ollama":
        from langchain_ollama import ChatOllama  # free, local: `ollama pull llama3.2`

        return ChatOllama(model=model, temperature=0)
    raise ValueError(f"Unknown SPF_LLM={provider!r}")
