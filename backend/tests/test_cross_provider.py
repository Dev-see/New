"""The whole point of the gateway: a tool call from any provider normalizes to
the same unified ToolCall, so the agent loop is provider-agnostic."""

from app.providers.anthropic_provider import AnthropicProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.openai_provider import OpenAIProvider

OPENAI_RAW = {
    "choices": [
        {
            "message": {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"id": "x", "function": {"name": "run_shell", "arguments": '{"command": "ls -la"}'}}
                ],
            },
            "finish_reason": "tool_calls",
        }
    ]
}

ANTHROPIC_RAW = {
    "content": [{"type": "tool_use", "id": "x", "name": "run_shell", "input": {"command": "ls -la"}}],
    "stop_reason": "tool_use",
}

GEMINI_RAW = {
    "candidates": [
        {
            "content": {"parts": [{"functionCall": {"name": "run_shell", "args": {"command": "ls -la"}}}]},
            "finishReason": "STOP",
        }
    ]
}


def test_all_providers_normalize_tool_call_identically():
    parsed = [
        OpenAIProvider("k").parse_response(OPENAI_RAW, "gpt-4o"),
        AnthropicProvider("k").parse_response(ANTHROPIC_RAW, "claude"),
        GeminiProvider("k").parse_response(GEMINI_RAW, "gemini"),
    ]
    for resp in parsed:
        assert resp.finish_reason == "tool_calls"
        assert len(resp.message.tool_calls) == 1
        tc = resp.message.tool_calls[0]
        assert tc.name == "run_shell"
        assert tc.arguments == {"command": "ls -la"}
