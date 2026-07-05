from app.models import ChatRequest, Message, ToolCall, ToolSpec
from app.providers.gemini_provider import GeminiProvider, _map_finish_reason


def _provider():
    return GeminiProvider(api_key="g-test")


def test_url_embeds_model_and_key():
    req = ChatRequest(model="gemini-1.5-pro", messages=[Message(role="user", content="hi")])
    built = _provider().build_request(req)
    assert built.url.endswith("/models/gemini-1.5-pro:generateContent?key=g-test")


def test_system_instruction_and_roles():
    req = ChatRequest(
        model="gemini-1.5-pro",
        messages=[
            Message(role="system", content="sys"),
            Message(role="user", content="u1"),
            Message(role="assistant", content="a1"),
        ],
    )
    body = _provider().build_request(req).body
    assert body["systemInstruction"]["parts"][0]["text"] == "sys"
    assert body["contents"][0] == {"role": "user", "parts": [{"text": "u1"}]}
    # assistant is renamed to "model"
    assert body["contents"][1] == {"role": "model", "parts": [{"text": "a1"}]}


def test_generation_config():
    req = ChatRequest(
        model="gemini-1.5-pro",
        messages=[Message(role="user", content="x")],
        temperature=0.1,
        max_tokens=42,
    )
    cfg = _provider().build_request(req).body["generationConfig"]
    assert cfg["temperature"] == 0.1
    assert cfg["maxOutputTokens"] == 42


def test_tools_become_function_declarations():
    req = ChatRequest(
        model="gemini-1.5-pro",
        messages=[Message(role="user", content="go")],
        tools=[ToolSpec(name="write_file", description="w", parameters={"type": "object"})],
    )
    body = _provider().build_request(req).body
    decls = body["tools"][0]["functionDeclarations"]
    assert decls[0]["name"] == "write_file"
    assert decls[0]["parameters"] == {"type": "object"}


def test_function_call_and_result_round_trip():
    req = ChatRequest(
        model="gemini-1.5-pro",
        messages=[
            Message(role="user", content="list"),
            Message(
                role="assistant",
                content=None,
                tool_calls=[ToolCall(id="c1", name="run_shell", arguments={"command": "ls"})],
            ),
            Message(role="tool", tool_call_id="c1", name="run_shell", content="a.txt"),
        ],
    )
    contents = _provider().build_request(req).body["contents"]
    assert contents[1]["role"] == "model"
    assert contents[1]["parts"][0]["functionCall"] == {"name": "run_shell", "args": {"command": "ls"}}
    assert contents[2]["parts"][0]["functionResponse"]["name"] == "run_shell"
    assert contents[2]["parts"][0]["functionResponse"]["response"] == {"result": "a.txt"}


def test_parse_response_with_function_call():
    raw = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "ok"},
                        {"functionCall": {"name": "run_shell", "args": {"command": "pwd"}}},
                    ]
                },
                "finishReason": "STOP",
            }
        ],
        "usageMetadata": {"promptTokenCount": 8, "candidatesTokenCount": 3, "totalTokenCount": 11},
    }
    resp = _provider().parse_response(raw, "gemini-1.5-pro")
    assert resp.message.content == "ok"
    assert resp.message.tool_calls[0].name == "run_shell"
    assert resp.message.tool_calls[0].arguments == {"command": "pwd"}
    # presence of a tool call forces tool_calls finish reason
    assert resp.finish_reason == "tool_calls"
    assert resp.usage.total_tokens == 11


def test_parse_response_plain_text_maps_finish_reason():
    raw = {
        "candidates": [
            {"content": {"parts": [{"text": "done"}]}, "finishReason": "MAX_TOKENS"}
        ]
    }
    resp = _provider().parse_response(raw, "gemini-1.5-pro")
    assert resp.message.content == "done"
    assert resp.finish_reason == "length"


def test_map_finish_reason():
    assert _map_finish_reason("STOP") == "stop"
    assert _map_finish_reason("MAX_TOKENS") == "length"
    assert _map_finish_reason("SAFETY") == "content_filter"
    assert _map_finish_reason(None) == "stop"
