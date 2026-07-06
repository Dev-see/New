"""Adapters for OpenAI-compatible providers.

Groq, Mistral, DeepSeek, OpenRouter, xAI (Grok) and local Ollama all speak the
OpenAI Chat Completions dialect — including the ``tools`` / ``tool_calls``
format — so they reuse :class:`OpenAIProvider`'s translation logic and only
differ by base URL (and, for some, auth quirks).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models import ChatRequest
from app.providers.base import BuiltRequest
from app.providers.openai_provider import OpenAIProvider


@dataclass(frozen=True)
class CompatSpec:
    name: str
    api_url: str
    env_var: str
    default_models: tuple[str, ...] = ()
    #: Some local providers (Ollama) don't require an API key.
    requires_key: bool = True


COMPAT_SPECS: dict[str, CompatSpec] = {
    "groq": CompatSpec(
        "groq",
        "https://api.groq.com/openai/v1/chat/completions",
        "GROQ_API_KEY",
        ("llama-3.3-70b-versatile", "llama-3.1-8b-instant"),
    ),
    "mistral": CompatSpec(
        "mistral",
        "https://api.mistral.ai/v1/chat/completions",
        "MISTRAL_API_KEY",
        ("mistral-large-latest", "mistral-small-latest"),
    ),
    "deepseek": CompatSpec(
        "deepseek",
        "https://api.deepseek.com/v1/chat/completions",
        "DEEPSEEK_API_KEY",
        ("deepseek-chat", "deepseek-reasoner"),
    ),
    "openrouter": CompatSpec(
        "openrouter",
        "https://openrouter.ai/api/v1/chat/completions",
        "OPENROUTER_API_KEY",
        ("openai/gpt-4o", "anthropic/claude-3.5-sonnet"),
    ),
    "xai": CompatSpec(
        "xai",
        "https://api.x.ai/v1/chat/completions",
        "XAI_API_KEY",
        ("grok-2-latest",),
    ),
    "ollama": CompatSpec(
        "ollama",
        "http://localhost:11434/v1/chat/completions",
        "OLLAMA_API_KEY",
        ("llama3.2", "qwen2.5"),
        requires_key=False,
    ),
}


class OpenAICompatibleProvider(OpenAIProvider):
    """An OpenAI-compatible provider that only overrides the endpoint URL."""

    def __init__(self, api_key: str, *, spec: CompatSpec) -> None:
        super().__init__(api_key or "not-needed")
        self.name = spec.name
        self._spec = spec

    def build_request(self, req: ChatRequest) -> BuiltRequest:
        built = super().build_request(req)
        return BuiltRequest(self._spec.api_url, built.headers, built.body)


def make_compat_provider(name: str, api_key: str) -> OpenAICompatibleProvider:
    spec = COMPAT_SPECS[name]
    return OpenAICompatibleProvider(api_key, spec=spec)
