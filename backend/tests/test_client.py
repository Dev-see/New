import httpx
import pytest
import respx

from app.client import GatewayClient, GatewayError

BASE = "http://gw.test"


@pytest.fixture
def client():
    c = GatewayClient(BASE)
    yield c
    c.close()


@respx.mock
def test_health(client):
    respx.get(f"{BASE}/health").mock(return_value=httpx.Response(200, json={"status": "ok"}))
    assert client.health() is True


@respx.mock
def test_list_providers(client):
    respx.get(f"{BASE}/v1/providers").mock(
        return_value=httpx.Response(200, json={"providers": [{"name": "openai", "configured": True}]})
    )
    assert client.list_providers() == [{"name": "openai", "configured": True}]


@respx.mock
def test_set_key(client):
    route = respx.post(f"{BASE}/v1/providers").mock(
        return_value=httpx.Response(200, json={"provider": "gemini", "configured": True})
    )
    client.set_key("gemini", "g-key")
    assert route.called
    import json

    assert json.loads(route.calls.last.request.content) == {"provider": "gemini", "api_key": "g-key"}


@respx.mock
def test_run_agent_parses_turn(client):
    respx.post(f"{BASE}/v1/agent").mock(
        return_value=httpx.Response(
            200,
            json={
                "provider": "gemini",
                "model": "gemini-1.5-pro",
                "final_message": {"role": "assistant", "content": "done"},
                "transcript": [
                    {"type": "tool_call", "name": "run_shell", "arguments": {"command": "ls"}},
                    {"type": "tool_result", "name": "run_shell", "content": "a.txt"},
                ],
            },
        )
    )
    turn = client.run_agent("gemini-1.5-pro", "list files")
    assert turn.provider == "gemini"
    assert turn.content == "done"
    assert turn.transcript[0]["type"] == "tool_call"


@respx.mock
def test_run_agent_accepts_message_list(client):
    route = respx.post(f"{BASE}/v1/agent").mock(
        return_value=httpx.Response(
            200,
            json={"provider": "openai", "model": "gpt-4o", "final_message": {"content": "ok"}, "transcript": []},
        )
    )
    msgs = [{"role": "system", "content": "be terse"}, {"role": "user", "content": "hi"}]
    client.run_agent("gpt-4o", msgs)
    import json

    sent = json.loads(route.calls.last.request.content)
    assert sent["messages"] == msgs


@respx.mock
def test_error_response_raises(client):
    respx.get(f"{BASE}/v1/providers").mock(
        return_value=httpx.Response(400, json={"detail": "boom"})
    )
    with pytest.raises(GatewayError) as exc:
        client.list_providers()
    assert "boom" in str(exc.value)
