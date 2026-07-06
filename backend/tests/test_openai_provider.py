import json

from app.models import ChatRequest, Message, ToolCall, ToolSpec
from app.providers.openai_provider import OPENAI_API_URL, OpenAIProvider


def _provider():
    return OpenAIProvider(api_key="sk-test")


def test_build_request_basic():
    req = ChatRequest(
        model="gpt-4o",
        messages=[
            Message(role="system", content="be helpful"),
            Message(role="user", content="hi"),
        ],
        temperature=0.3,
        max_tokens=256,
    )
    built = _provider().build_request(req)

    assert built.url == OPENAI_API_URL
    assert built.headers["Authorization"] == "Bearer sk-test"
    assert built.body["model"] == "gpt-4o"
    assert built.body["temperature"] == 0.3
    assert built.body["max_tokens"] == 256
    assert built.body["messages"] == [
        {"role": "system", "content": "be helpful"},
        {"role": "user", "content": "hi"},
    ]
    assert "tools" not in built.body


def test_build_request_includes_tools():
    req = ChatRequest(
        model="gpt-4o",
        messages=[Message(role="user", content="run ls")],
        tools=[
            ToolSpec(
                name="run_shell",
                description="run a command",
                parameters={"type": "object", "properties": {"command": {"type": "string"}}},
            )
        ],
    )
    body = _provider().build_request(req).body
    assert body["tools"][0]["type"] == "function"
    assert body["tools"][0]["function"]["name"] == "run_shell"
    assert body["tools"][0]["function"]["parameters"]["properties"]["command"]["type"] == "string"


def test_build_request_serializes_assistant_tool_calls_and_results():
    req = ChatRequest(
        model="gpt-4o",
        messages=[
            Message(role="user", content="list files"),
            Message(
                role="assistant",
                content=None,
                tool_calls=[ToolCall(id="call_1", name="run_shell", arguments={"command": "ls"})],
            ),
            Message(role="tool", tool_call_id="call_1", name="run_shell", content="a.txt"),
        ],
    )
    messages = _provider().build_request(req).body["messages"]

    assistant = messages[1]
    assert assistant["tool_calls"][0]["id"] == "call_1"
    assert assistant["tool_calls"][0]["function"]["name"] == "run_shell"
    assert json.loads(assistant["tool_calls"][0]["function"]["arguments"]) == {"command": "ls"}

    tool_msg = messages[2]
    assert tool_msg == {"role": "tool", "tool_call_id": "call_1", "content": "a.txt"}


def test_parse_response_plain_text():
    raw = {
        "choices": [{"message": {"role": "assistant", "content": "hello"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 7},
    }
    resp = _provider().parse_response(raw, "gpt-4o")
    assert resp.message.content == "hello"
    assert resp.message.tool_calls == []
    assert resp.finish_reason == "stop"
    assert resp.usage.total_tokens == 7


def test_parse_response_with_tool_calls():
    raw = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_abc",
                            "type": "function",
                            "function": {"name": "run_shell", "arguments": '{"command": "pwd"}'},
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ]
    }
    resp = _provider().parse_response(raw, "gpt-4o")
    assert resp.finish_reason == "tool_calls"
    assert len(resp.message.tool_calls) == 1
    tc = resp.message.tool_calls[0]
    assert tc.id == "call_abc"
    assert tc.name == "run_shell"
    assert tc.arguments == {"command": "pwd"}


def test_parse_response_tolerates_malformed_arguments():
    raw = {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "tool_calls": [
                        {"id": "c1", "function": {"name": "x", "arguments": "not-json"}}
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ]
    }
    resp = _provider().parse_response(raw, "gpt-4o")
    assert resp.message.tool_calls[0].arguments == {}
