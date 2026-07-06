import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.main import app, credentials
from app.providers.openai_provider import OPENAI_API_URL


@pytest.fixture
def client(tmp_path, monkeypatch):
    # Isolate credentials per test.
    credentials._keys.clear()
    return TestClient(app)


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert "auth_required" in body


def test_list_providers_reports_unconfigured(client):
    data = client.get("/v1/providers").json()
    names = {p["name"]: p["configured"] for p in data["providers"]}
    # key-requiring providers start unconfigured
    assert names["openai"] is False
    assert names["anthropic"] is False
    assert names["gemini"] is False
    # keyless local providers (ollama) are always available
    assert names["ollama"] is True


def test_set_provider_key(client):
    resp = client.post("/v1/providers", json={"provider": "openai", "api_key": "sk-x"})
    assert resp.json() == {"provider": "openai", "configured": True}
    data = client.get("/v1/providers").json()
    assert {p["name"]: p["configured"] for p in data["providers"]}["openai"] is True


def test_set_unknown_provider_is_rejected(client):
    resp = client.post("/v1/providers", json={"provider": "llama", "api_key": "x"})
    assert resp.status_code == 400


def test_list_tools(client):
    names = {t["name"] for t in client.get("/v1/tools").json()["tools"]}
    assert names == {"run_shell", "run_tests", "read_file", "write_file"}


def test_execute_tool_endpoint(client):
    resp = client.post(
        "/v1/tools/execute",
        json={"name": "run_shell", "arguments": {"command": "echo hello"}},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["tool"] == "run_shell"
    assert "hello" in body["output"]


def test_execute_unknown_tool_is_rejected(client):
    resp = client.post("/v1/tools/execute", json={"name": "nope", "arguments": {}})
    assert resp.status_code == 400


def test_chat_requires_configured_key(client):
    resp = client.post(
        "/v1/chat/completions",
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 400
    assert "no API key configured" in resp.json()["detail"]


def test_chat_rejects_unknown_model(client):
    resp = client.post(
        "/v1/chat/completions",
        json={"model": "llama-3", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 400


@respx.mock
def test_chat_completions_proxies_to_openai(client):
    client.post("/v1/providers", json={"provider": "openai", "api_key": "sk-x"})
    route = respx.post(OPENAI_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"role": "assistant", "content": "pong"}, "finish_reason": "stop"}
                ],
                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
            },
        )
    )
    resp = client.post(
        "/v1/chat/completions",
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "ping"}]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["message"]["content"] == "pong"
    assert route.called
    # the gateway must strip any provider prefix before calling upstream
    sent = route.calls.last.request
    assert b'"model": "gpt-4o"' in sent.content or b'"model":"gpt-4o"' in sent.content


@respx.mock
def test_chat_strips_provider_prefix(client):
    client.post("/v1/providers", json={"provider": "openai", "api_key": "sk-x"})
    route = respx.post(OPENAI_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={"choices": [{"message": {"role": "assistant", "content": "ok"}, "finish_reason": "stop"}]},
        )
    )
    resp = client.post(
        "/v1/chat/completions",
        json={"model": "openai/gpt-4o", "messages": [{"role": "user", "content": "x"}]},
    )
    assert resp.status_code == 200
    import json

    sent = json.loads(route.calls.last.request.content)
    assert sent["model"] == "gpt-4o"


@respx.mock
def test_agent_endpoint_runs_a_turn(client):
    client.post("/v1/providers", json={"provider": "openai", "api_key": "sk-x"})
    respx.post(OPENAI_API_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "choices": [
                    {"message": {"role": "assistant", "content": "all done"}, "finish_reason": "stop"}
                ]
            },
        )
    )
    resp = client.post(
        "/v1/agent",
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "hi"}]},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["provider"] == "openai"
    assert body["final_message"]["content"] == "all done"
    assert body["transcript"] == [{"type": "message", "content": "all done"}]


@respx.mock
def test_upstream_error_is_surfaced(client):
    client.post("/v1/providers", json={"provider": "openai", "api_key": "sk-x"})
    respx.post(OPENAI_API_URL).mock(return_value=httpx.Response(401, text="bad key"))
    resp = client.post(
        "/v1/chat/completions",
        json={"model": "gpt-4o", "messages": [{"role": "user", "content": "x"}]},
    )
    assert resp.status_code == 401
