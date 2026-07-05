"""Agent-loop tests using a scripted fake provider (no network, no real model)."""

from typing import Any

import pytest

from app.agent import AgentRunner
from app.models import ChatRequest, ChatResponse, Message, ToolCall
from app.providers.base import BuiltRequest, Provider
from app.tools import default_registry


class ScriptedProvider(Provider):
    """Returns a queued list of ChatResponses, one per chat() call.

    Records every ChatRequest it receives so tests can assert the loop feeds
    tool results back into the conversation.
    """

    name = "scripted"

    def __init__(self, responses: list[ChatResponse]) -> None:
        super().__init__(api_key="fake")
        self._responses = list(responses)
        self.seen_requests: list[ChatRequest] = []

    def build_request(self, req: ChatRequest) -> BuiltRequest:  # pragma: no cover - unused
        return BuiltRequest("http://fake", {}, {})

    def parse_response(self, raw: dict[str, Any], model: str) -> ChatResponse:  # pragma: no cover
        raise NotImplementedError

    async def chat(self, req: ChatRequest, *, client: Any = None) -> ChatResponse:
        self.seen_requests.append(req)
        return self._responses.pop(0)


def _assistant(content=None, tool_calls=None):
    return ChatResponse(
        model="scripted",
        message=Message(role="assistant", content=content, tool_calls=tool_calls or []),
    )


async def test_agent_returns_immediately_without_tool_calls(tmp_path):
    provider = ScriptedProvider([_assistant(content="just an answer")])
    runner = AgentRunner(default_registry(tmp_path))
    result = await runner.run(provider, "m", [Message(role="user", content="hi")], client=None)

    assert result.final_message.content == "just an answer"
    assert len(result.steps) == 1
    assert result.transcript() == [{"type": "message", "content": "just an answer"}]


async def test_agent_executes_tool_then_finishes(tmp_path):
    provider = ScriptedProvider(
        [
            _assistant(
                tool_calls=[ToolCall(id="c1", name="write_file", arguments={"path": "f.txt", "content": "hey"})]
            ),
            _assistant(content="wrote the file"),
        ]
    )
    registry = default_registry(tmp_path)
    runner = AgentRunner(registry)
    result = await runner.run(provider, "m", [Message(role="user", content="write f.txt")], client=None)

    # the file was actually created by the tool
    assert (tmp_path / "f.txt").read_text() == "hey"
    assert result.final_message.content == "wrote the file"

    # second request to the provider must include the tool result message
    second_req = provider.seen_requests[1]
    tool_msgs = [m for m in second_req.messages if m.role == "tool"]
    assert tool_msgs and tool_msgs[0].tool_call_id == "c1"
    assert "wrote 3 bytes" in tool_msgs[0].content

    transcript = result.transcript()
    assert transcript[0]["type"] == "tool_call"
    assert transcript[0]["name"] == "write_file"
    assert transcript[1]["type"] == "tool_result"
    assert transcript[-1] == {"type": "message", "content": "wrote the file"}


async def test_tool_errors_are_fed_back_not_raised(tmp_path):
    provider = ScriptedProvider(
        [
            _assistant(tool_calls=[ToolCall(id="c1", name="read_file", arguments={"path": "missing.txt"})]),
            _assistant(content="handled the error"),
        ]
    )
    runner = AgentRunner(default_registry(tmp_path))
    result = await runner.run(provider, "m", [Message(role="user", content="read it")], client=None)

    tool_result = provider.seen_requests[1].messages[-1]
    assert tool_result.role == "tool"
    assert tool_result.content.startswith("ERROR:")
    assert result.final_message.content == "handled the error"


async def test_agent_stops_at_max_steps(tmp_path):
    # Always asks to call a tool -> never terminates on its own.
    responses = [
        _assistant(tool_calls=[ToolCall(id=f"c{i}", name="run_shell", arguments={"command": "echo hi"})])
        for i in range(5)
    ]
    provider = ScriptedProvider(responses)
    runner = AgentRunner(default_registry(tmp_path), max_steps=3)
    result = await runner.run(provider, "m", [Message(role="user", content="loop")], client=None)

    assert len(result.steps) == 3
    assert "maximum number of tool-calling steps" in result.final_message.content


async def test_provider_receives_tool_specs(tmp_path):
    provider = ScriptedProvider([_assistant(content="ok")])
    registry = default_registry(tmp_path)
    runner = AgentRunner(registry)
    await runner.run(provider, "m", [Message(role="user", content="hi")], client=None)

    sent_tool_names = {t.name for t in provider.seen_requests[0].tools}
    assert sent_tool_names == set(registry.names())


@pytest.mark.parametrize("max_steps", [1, 2, 4])
async def test_step_count_matches_tool_iterations(tmp_path, max_steps):
    responses = [
        _assistant(tool_calls=[ToolCall(id=f"c{i}", name="run_shell", arguments={"command": "echo x"})])
        for i in range(max_steps - 1)
    ]
    responses.append(_assistant(content="done"))
    provider = ScriptedProvider(responses)
    runner = AgentRunner(default_registry(tmp_path), max_steps=10)
    result = await runner.run(provider, "m", [Message(role="user", content="go")], client=None)
    assert len(result.steps) == max_steps
    assert result.final_message.content == "done"
