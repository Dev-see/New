"""Runtime configuration: provider credentials and adapter construction."""

from __future__ import annotations

import os

from app.providers import AnthropicProvider, GeminiProvider, OpenAIProvider, Provider

_PROVIDER_CLASSES: dict[str, type[Provider]] = {
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "gemini": GeminiProvider,
}

_ENV_VARS = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


class CredentialStore:
    """Holds provider API keys.

    Keys can be seeded from environment variables and overridden at runtime via
    the settings API. Values are never serialized back to clients.
    """

    def __init__(self, seed_from_env: bool = True) -> None:
        self._keys: dict[str, str] = {}
        if seed_from_env:
            for provider, env_var in _ENV_VARS.items():
                value = os.environ.get(env_var)
                if value:
                    self._keys[provider] = value

    def set_key(self, provider: str, api_key: str) -> None:
        if provider not in _PROVIDER_CLASSES:
            raise ValueError(f"unknown provider: {provider!r}")
        if not api_key:
            raise ValueError("api_key must be non-empty")
        self._keys[provider] = api_key

    def has_key(self, provider: str) -> bool:
        return provider in self._keys

    def configured_providers(self) -> list[str]:
        return sorted(self._keys)

    def get_provider(self, provider: str) -> Provider:
        if provider not in _PROVIDER_CLASSES:
            raise ValueError(f"unknown provider: {provider!r}")
        key = self._keys.get(provider)
        if not key:
            raise KeyError(f"no API key configured for provider {provider!r}")
        return _PROVIDER_CLASSES[provider](api_key=key)


def known_providers() -> list[str]:
    return sorted(_PROVIDER_CLASSES)
