import pytest

from app.routing import UnknownModelError, resolve_provider


@pytest.mark.parametrize(
    "model,expected",
    [
        ("gpt-4o", ("openai", "gpt-4o")),
        ("gpt-4o-mini", ("openai", "gpt-4o-mini")),
        ("o1-preview", ("openai", "o1-preview")),
        ("o3-mini", ("openai", "o3-mini")),
        ("chatgpt-4o-latest", ("openai", "chatgpt-4o-latest")),
        ("claude-3-5-sonnet-20241022", ("anthropic", "claude-3-5-sonnet-20241022")),
        ("gemini-1.5-pro", ("gemini", "gemini-1.5-pro")),
        ("gemini-2.0-flash", ("gemini", "gemini-2.0-flash")),
    ],
)
def test_resolve_by_name_pattern(model, expected):
    assert resolve_provider(model) == expected


@pytest.mark.parametrize(
    "model,expected",
    [
        ("openai/some-fine-tune", ("openai", "some-fine-tune")),
        ("anthropic/claude-x", ("anthropic", "claude-x")),
        ("gemini/gemini-exp", ("gemini", "gemini-exp")),
        ("OpenAI/Weird-Case", ("openai", "Weird-Case")),
    ],
)
def test_resolve_by_explicit_prefix(model, expected):
    assert resolve_provider(model) == expected


def test_prefix_is_case_insensitive_but_model_preserved():
    assert resolve_provider("ANTHROPIC/Claude-Custom") == ("anthropic", "Claude-Custom")


def test_whitespace_is_trimmed():
    assert resolve_provider("  gpt-4o  ") == ("openai", "gpt-4o")


@pytest.mark.parametrize("model", ["", "   ", "llama-3", "mistral-large", "unknown/model"])
def test_unknown_models_raise(model):
    with pytest.raises(UnknownModelError):
        resolve_provider(model)


def test_prefix_without_model_raises():
    with pytest.raises(UnknownModelError):
        resolve_provider("openai/")
