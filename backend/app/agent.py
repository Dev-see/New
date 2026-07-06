"""Provider-agnostic agent loop.

The loop is identical no matter which provider backs it: send the conversation
plus the available tool specs, and if the model responds with tool calls,
execute them locally, append the results, and iterate. Because provider
differences are absorbed by the adapters (see :mod:`app.providers`), the exact
same terminal/testing/file capabilities work whether the model is GPT, Claude,
or Gemini.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import httpx

from app.models import ChatRequest, Message
from app.providers.base import Provider
from app.tools import ToolError, ToolRegistry


@dataclass
class AgentStep:
    """One iteration of the agent loop, for display in a transcript."""

    assistant: Message
    tool_results: list[Message] = field(default_factory=list)


@dataclass
class AgentResult:
    steps: list[AgentStep]
    final_message: Message

    def transcript(self) -> list[dict[str, Any]]:
        events: list[dict[str, Any]] = []
        for step in self.steps:
            for tc in step.assistant.tool_calls:
                events.append({"type": "tool_call", "name": tc.name, "arguments": tc.arguments})
            for tr in step.tool_results:
                events.append({"type": "tool_result", "name": tr.name, "content": tr.content})
            if step.assistant.content and not step.assistant.tool_calls:
                events.append({"type": "message", "content": step.assistant.content})
        return events


class AgentRunner:
    def __init__(self, registry: ToolRegistry, max_steps: int = 10) -> None:
        self.registry = registry
        self.max_steps = max_steps

    async def run(
        self,
        provider: Provider,
        model: str,
        messages: list[Message],
        *,
        client: httpx.AsyncClient,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> AgentResult:
        history = list(messages)
        tool_specs = self.registry.specs()
        steps: list[AgentStep] = []

        for _ in range(self.max_steps):
            req = ChatRequest(
                model=model,
                messages=history,
                tools=tool_specs,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            response = await provider.chat(req, client=client)
            assistant_msg = response.message
            history.append(assistant_msg)

            if not assistant_msg.tool_calls:
                steps.append(AgentStep(assistant=assistant_msg))
                return AgentResult(steps=steps, final_message=assistant_msg)

            tool_results = self._execute_tool_calls(assistant_msg)
            history.extend(tool_results)
            steps.append(AgentStep(assistant=assistant_msg, tool_results=tool_results))

        # Ran out of steps without a terminal (tool-free) message.
        final = Message(
            role="assistant",
            content="Agent stopped: reached the maximum number of tool-calling steps.",
        )
        return AgentResult(steps=steps, final_message=final)

    def _execute_tool_calls(self, assistant_msg: Message) -> list[Message]:
        results: list[Message] = []
        for call in assistant_msg.tool_calls:
            try:
                output = self.registry.execute(call.name, call.arguments)
            except ToolError as exc:
                output = f"ERROR: {exc}"
            except Exception as exc:  # noqa: BLE001 - surface tool failures to the model
                output = f"ERROR: tool raised {type(exc).__name__}: {exc}"
            results.append(
                Message(
                    role="tool",
                    content=output,
                    tool_call_id=call.id,
                    name=call.name,
                )
            )
        return results
