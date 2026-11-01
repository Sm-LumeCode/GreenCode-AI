"""Provider factory — resolves provider name to concrete AIProvider instance."""
from __future__ import annotations

from app.config import Settings
from generation.providers.base import AIProvider


def get_provider(name: str, settings: Settings) -> AIProvider:
    if name == "demo":
        from generation.providers.demo import DemoProvider
        return DemoProvider()
    if name == "groq":
        from generation.providers.groq import GroqProvider
        return GroqProvider(settings)
    if name == "ollama":
        from generation.providers.ollama import OllamaProvider
        return OllamaProvider(settings)
    if name == "chain":
        from generation.providers.chain import ProviderChain
        return ProviderChain(settings)
    raise ValueError(f"Unknown provider: {name!r}. Choose from demo | groq | ollama | chain.")
