"""Runtime configuration: provider credentials and adapter construction."""

from __future__ import annotations

import os
from collections.abc import Callable

from app.providers import AnthropicProvider, GeminiProvider, OpenAIProvider, Provider
from app.providers.openai_compatible import COMPAT_SPECS, make_compat_provider

# Native adapters: provider -> (factory, env var).
_NATIVE: dict[str, tuple[Callable[[str], Provider], str]] = {
    "openai": (lambda key: OpenAIProvider(key), "OPENAI_API_KEY"),
    "anthropic": (lambda key: AnthropicProvider(key), "ANTHROPIC_API_KEY"),
    "gemini": (lambda key: GeminiProvider(key), "GEMINI_API_KEY"),
}


def _factory(provider: str) -> Callable[[str], Provider]:
    if provider in _NATIVE:
        return _NATIVE[provider][0]
    if provider in COMPAT_SPECS:
        return lambda key, _p=provider: make_compat_provider(_p, key)
    raise ValueError(f"unknown provider: {provider!r}")


def _env_var(provider: str) -> str:
    if provider in _NATIVE:
        return _NATIVE[provider][1]
    return COMPAT_SPECS[provider].env_var


def _requires_key(provider: str) -> bool:
    if provider in COMPAT_SPECS:
        return COMPAT_SPECS[provider].requires_key
    return True


class CredentialStore:
    """Holds provider API keys.

    Keys can be seeded from environment variables and overridden at runtime via
    the settings API. Values are never serialized back to clients.
    """

    def __init__(self, seed_from_env: bool = True) -> None:
        self._keys: dict[str, str] = {}
        if seed_from_env:
            for provider in known_providers():
                value = os.environ.get(_env_var(provider))
                if value:
                    self._keys[provider] = value

    def set_key(self, provider: str, api_key: str) -> None:
        if provider not in known_providers():
            raise ValueError(f"unknown provider: {provider!r}")
        if not api_key and _requires_key(provider):
            raise ValueError("api_key must be non-empty")
        self._keys[provider] = api_key

    def has_key(self, provider: str) -> bool:
        if provider in self._keys:
            return True
        # Keyless providers (e.g. local Ollama) are always "available".
        return provider in known_providers() and not _requires_key(provider)

    def configured_providers(self) -> list[str]:
        explicit = set(self._keys)
        keyless = {p for p in known_providers() if not _requires_key(p)}
        return sorted(explicit | keyless)

    def get_provider(self, provider: str) -> Provider:
        if provider not in known_providers():
            raise ValueError(f"unknown provider: {provider!r}")
        key = self._keys.get(provider, "")
        if not key and _requires_key(provider):
            raise KeyError(f"no API key configured for provider {provider!r}")
        return _factory(provider)(key)


def known_providers() -> list[str]:
    return sorted(set(_NATIVE) | set(COMPAT_SPECS))
