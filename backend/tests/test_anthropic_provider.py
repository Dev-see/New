from app.models import ChatRequest, Message, ToolCall, ToolSpec
from app.providers.anthropic_provider import (
    ANTHROPIC_API_URL,
    ANTHROPIC_VERSION,
    AnthropicProvider,
    _map_stop_reason,
)


def _provider():
    return AnthropicProvider(api_key="ant-test")


def test_system_prompt_is_hoisted_to_top_level():
    req = ChatRequest(
        model="claude-3-5-sonnet",
        messages=[
            Message(role="system", content="rule one"),
            Message(role="system", content="rule two"),
            Message(role="user", content="hi"),
        ],
    )
    built = _provider().build_request(req)
    assert built.url == ANTHROPIC_API_URL
    assert built.headers["x-api-key"] == "ant-test"
    assert built.headers["anthropic-version"] == ANTHROPIC_VERSION
    assert built.body["system"] == "rule one\n\nrule two"
    # system messages must not remain in the messages array
    assert built.body["messages"] == [{"role": "user", "content": "hi"}]


def test_tools_use_input_schema():
    req = ChatRequest(
        model="claude-3-5-sonnet",
        messages=[Message(role="user", content="go")],
        tools=[ToolSpec(name="run_tests", description="d", parameters={"type": "object"})],
    )
    body = _provider().build_request(req).body
    assert body["tools"][0]["name"] == "run_tests"
    assert body["tools"][0]["input_schema"] == {"type": "object"}


def test_assistant_tool_calls_become_tool_use_blocks():
    req = ChatRequest(
        model="claude-3-5-sonnet",
        messages=[
            Message(role="user", content="list"),
            Message(
                role="assistant",
                content="let me look",
                tool_calls=[ToolCall(id="tu_1", name="run_shell", arguments={"command": "ls"})],
            ),
            Message(role="tool", tool_call_id="tu_1", name="run_shell", content="a.txt"),
        ],
    )
    messages = _provider().build_request(req).body["messages"]

    assistant_blocks = messages[1]["content"]
    assert assistant_blocks[0] == {"type": "text", "text": "let me look"}
    assert assistant_blocks[1] == {
        "type": "tool_use",
        "id": "tu_1",
        "name": "run_shell",
        "input": {"command": "ls"},
    }

    tool_result = messages[2]
    assert tool_result["role"] == "user"
    assert tool_result["content"][0] == {
        "type": "tool_result",
        "tool_use_id": "tu_1",
        "content": "a.txt",
    }


def test_parse_response_text_and_tool_use():
    raw = {
        "content": [
            {"type": "text", "text": "sure"},
            {"type": "tool_use", "id": "tu_9", "name": "run_shell", "input": {"command": "pwd"}},
        ],
        "stop_reason": "tool_use",
        "usage": {"input_tokens": 10, "output_tokens": 4},
    }
    resp = _provider().parse_response(raw, "claude-3-5-sonnet")
    assert resp.message.content == "sure"
    assert resp.message.tool_calls[0].id == "tu_9"
    assert resp.message.tool_calls[0].arguments == {"command": "pwd"}
    assert resp.finish_reason == "tool_calls"
    assert resp.usage.prompt_tokens == 10
    assert resp.usage.completion_tokens == 4
    assert resp.usage.total_tokens == 14


def test_map_stop_reason():
    assert _map_stop_reason("end_turn") == "stop"
    assert _map_stop_reason("max_tokens") == "length"
    assert _map_stop_reason("tool_use") == "tool_calls"
    assert _map_stop_reason(None) == "stop"
    assert _map_stop_reason("weird") == "stop"
