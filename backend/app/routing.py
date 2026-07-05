"""Model-to-provider routing.

A model string is mapped to a provider by explicit prefix (``openai/gpt-4o``),
or by well-known name patterns (``claude-*`` -> anthropic, ``gemini-*`` ->
gemini, ``gpt-*``/``o1-*`` -> openai). This is intentionally a pure function so
it is trivially testable.
"""

from __future__ import annotations

PROVIDER_PREFIXES = {
    "openai",
    "anthropic",
    "gemini",
    "groq",
    "mistral",
    "deepseek",
    "openrouter",
    "xai",
    "ollama",
}


class UnknownModelError(ValueError):
    """Raised when a model string cannot be routed to a known provider."""


def resolve_provider(model: str) -> tuple[str, str]:
    """Return ``(provider_name, bare_model)`` for a requested model string.

    Raises :class:`UnknownModelError` if the provider cannot be determined.
    """
    if not model or not model.strip():
        raise UnknownModelError("model must be a non-empty string")

    model = model.strip()

    if "/" in model:
        prefix, _, rest = model.partition("/")
        prefix = prefix.lower()
        if prefix in PROVIDER_PREFIXES and rest:
            return prefix, rest
        raise UnknownModelError(f"unknown provider prefix: {prefix!r}")

    lowered = model.lower()
    if lowered.startswith("claude"):
        return "anthropic", model
    if lowered.startswith("gemini"):
        return "gemini", model
    if lowered.startswith(("gpt-", "gpt", "o1", "o3", "o4", "chatgpt")):
        return "openai", model

    raise UnknownModelError(
        f"could not infer provider for model {model!r}; "
        "prefix it explicitly, e.g. 'openai/my-model'"
    )
