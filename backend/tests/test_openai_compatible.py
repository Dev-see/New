import pytest

from app.config import CredentialStore, known_providers
from app.models import ChatRequest, Message
from app.providers.openai_compatible import COMPAT_SPECS, make_compat_provider
from app.routing import resolve_provider


@pytest.mark.parametrize("name", list(COMPAT_SPECS))
def test_compat_provider_targets_correct_url(name):
    provider = make_compat_provider(name, "key-123")
    req = ChatRequest(model="some-model", messages=[Message(role="user", content="hi")])
    built = provider.build_request(req)
    assert built.url == COMPAT_SPECS[name].api_url
    # OpenAI-compatible: request body still uses the OpenAI shape
    assert built.body["messages"] == [{"role": "user", "content": "hi"}]


def test_compat_provider_sends_bearer_auth():
    provider = make_compat_provider("groq", "gk-1")
    built = provider.build_request(
        ChatRequest(model="llama-3.3-70b-versatile", messages=[Message(role="user", content="x")])
    )
    assert built.headers["Authorization"] == "Bearer gk-1"


@pytest.mark.parametrize(
    "model,provider",
    [
        ("groq/llama-3.3-70b-versatile", "groq"),
        ("mistral/mistral-large-latest", "mistral"),
        ("deepseek/deepseek-chat", "deepseek"),
        ("openrouter/openai/gpt-4o", "openrouter"),
        ("xai/grok-2-latest", "xai"),
        ("ollama/llama3.2", "ollama"),
    ],
)
def test_routing_new_prefixes(model, provider):
    assert resolve_provider(model)[0] == provider


def test_new_providers_are_known():
    known = set(known_providers())
    assert {"groq", "mistral", "deepseek", "openrouter", "xai", "ollama"} <= known


def test_keyless_provider_is_available_without_key():
    store = CredentialStore(seed_from_env=False)
    # ollama does not require a key
    assert store.has_key("ollama") is True
    assert "ollama" in store.configured_providers()
    # but a key-requiring provider is not available until set
    assert store.has_key("groq") is False


def test_seed_from_env(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "env-groq")
    store = CredentialStore(seed_from_env=True)
    assert store.has_key("groq") is True
    provider = store.get_provider("groq")
    built = provider.build_request(
        ChatRequest(model="llama-3.1-8b-instant", messages=[Message(role="user", content="x")])
    )
    assert built.headers["Authorization"] == "Bearer env-groq"
