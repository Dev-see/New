"""Subagent roster and an orchestrator that can delegate to them.

A subagent is a named, pre-prompted specialist (researcher, coder, reviewer,
tester, …) that runs its own provider-agnostic tool loop. The orchestrator is
a super-agent loop that exposes one extra tool — ``delegate_to_subagent`` —
so the top-level model can hand focused tasks to a specialist and receive its
final answer back, with the specialist's full transcript preserved for the UI.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, Field

from app.agent import AgentRunner
from app.models import ChatRequest, Message, ToolSpec
from app.providers.base import Provider
from app.tools import ToolError


class SubagentSpec(BaseModel):
    """A named specialist with its own system prompt and loop budget."""

    name: str
    description: str = ""
    system_prompt: str
    model: str | None = None  # optional per-subagent model override
    max_steps: int = Field(default=6, ge=1, le=25)


DEFAULT_SUBAGENTS: list[SubagentSpec] = [
    SubagentSpec(
        name="researcher",
        description="Explores the workspace, reads files, and gathers context.",
        system_prompt=(
            "You are a research subagent. Explore the workspace with the "
            "available tools, read the relevant files, and report back a "
            "concise, factual summary of what you found. Do not modify files."
        ),
    ),
    SubagentSpec(
        name="coder",
        description="Writes and edits files to implement a described change.",
        system_prompt=(
            "You are a coding subagent. Implement the requested change by "
            "reading and writing files in the workspace. Keep edits minimal "
            "and report exactly which files you changed and why."
        ),
    ),
    SubagentSpec(
        name="reviewer",
        description="Reviews code in the workspace and reports issues.",
        system_prompt=(
            "You are a code review subagent. Read the relevant files and "
            "report bugs, risks, and concrete improvement suggestions. Do not "
            "modify any files."
        ),
    ),
    SubagentSpec(
        name="tester",
        description="Runs the test suite and diagnoses failures.",
        system_prompt=(
            "You are a testing subagent. Run the tests with the available "
            "tools, then summarize the results. If tests fail, diagnose the "
            "failure from the output and suggest a fix."
        ),
    ),
]


class SubagentRegistry:
    """Holds the subagent roster; supports runtime add/remove."""

    def __init__(self, specs: list[SubagentSpec] | None = None) -> None:
        self._specs: dict[str, SubagentSpec] = {}
        for spec in specs or []:
            self._specs[spec.name] = spec

    def register(self, spec: SubagentSpec) -> None:
        self._specs[spec.name] = spec

    def remove(self, name: str) -> None:
        if name not in self._specs:
            raise KeyError(f"unknown subagent: {name!r}")
        del self._specs[name]

    def get(self, name: str) -> SubagentSpec:
        spec = self._specs.get(name)
        if spec is None:
            raise KeyError(f"unknown subagent: {name!r}")
        return spec

    def list(self) -> list[SubagentSpec]:
        return list(self._specs.values())

    def names(self) -> list[str]:
        return list(self._specs)


def default_subagents() -> SubagentRegistry:
    return SubagentRegistry(list(DEFAULT_SUBAGENTS))


class ProviderResolver(Protocol):
    """Resolves a model name to a (provider, bare_model) pair."""

    def __call__(self, model: str) -> tuple[Provider, str]: ...


def delegate_tool_spec(registry: SubagentRegistry) -> ToolSpec:
    roster = "; ".join(f"{s.name}: {s.description}" for s in registry.list())
    return ToolSpec(
        name="delegate_to_subagent",
        description=(
            "Delegate a focused task to a specialist subagent and get its "
            f"final answer back. Available subagents — {roster}"
        ),
        parameters={
            "type": "object",
            "properties": {
                "subagent": {
                    "type": "string",
                    "description": "Name of the subagent to delegate to.",
                    "enum": registry.names(),
                },
                "task": {
                    "type": "string",
                    "description": "A clear, self-contained task description.",
                },
            },
            "required": ["subagent", "task"],
        },
    )


@dataclass
class Delegation:
    subagent: str
    task: str
    result: str
    transcript: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class OrchestratorResult:
    final_message: Message
    events: list[dict[str, Any]] = field(default_factory=list)


class Orchestrator:
    """A top-level agent loop with built-in tools plus subagent delegation."""

    def __init__(
        self,
        tool_registry: Any,
        subagents: SubagentRegistry,
        *,
        max_steps: int = 10,
        provider_resolver: ProviderResolver | None = None,
    ) -> None:
        self.tool_registry = tool_registry
        self.subagents = subagents
        self.max_steps = max_steps
        self.provider_resolver = provider_resolver

    async def run(
        self,
        provider: Provider,
        model: str,
        messages: list[Message],
        *,
        client: httpx.AsyncClient,
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> OrchestratorResult:
        history = list(messages)
        tool_specs = [*self.tool_registry.specs(), delegate_tool_spec(self.subagents)]
        events: list[dict[str, Any]] = []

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
                if assistant_msg.content:
                    events.append({"type": "message", "content": assistant_msg.content})
                return OrchestratorResult(final_message=assistant_msg, events=events)

            for call in assistant_msg.tool_calls:
                if call.name == "delegate_to_subagent":
                    output = await self._delegate(
                        call.arguments,
                        provider,
                        model,
                        client=client,
                        temperature=temperature,
                        max_tokens=max_tokens,
                        events=events,
                    )
                else:
                    events.append(
                        {"type": "tool_call", "name": call.name, "arguments": call.arguments}
                    )
                    try:
                        output = self.tool_registry.execute(call.name, call.arguments)
                    except ToolError as exc:
                        output = f"ERROR: {exc}"
                    except Exception as exc:  # noqa: BLE001 - surface failures to the model
                        output = f"ERROR: tool raised {type(exc).__name__}: {exc}"
                    events.append({"type": "tool_result", "name": call.name, "content": output})
                history.append(
                    Message(role="tool", content=output, tool_call_id=call.id, name=call.name)
                )

        final = Message(
            role="assistant",
            content="Agent stopped: reached the maximum number of tool-calling steps.",
        )
        return OrchestratorResult(final_message=final, events=events)

    async def _delegate(
        self,
        arguments: dict[str, Any],
        provider: Provider,
        model: str,
        *,
        client: httpx.AsyncClient,
        temperature: float,
        max_tokens: int,
        events: list[dict[str, Any]],
    ) -> str:
        name = str(arguments.get("subagent", ""))
        task = str(arguments.get("task", ""))
        try:
            spec = self.subagents.get(name)
        except KeyError as exc:
            return f"ERROR: {exc}"
        if not task:
            return "ERROR: delegation requires a non-empty 'task'"

        sub_provider, sub_model = provider, model
        if spec.model and self.provider_resolver is not None:
            try:
                sub_provider, sub_model = self.provider_resolver(spec.model)
            except Exception as exc:  # noqa: BLE001 - fall back to the parent model
                events.append(
                    {
                        "type": "message",
                        "content": f"subagent model override failed ({exc}); using {model}",
                    }
                )

        runner = AgentRunner(self.tool_registry, max_steps=spec.max_steps)
        sub_messages = [
            Message(role="system", content=spec.system_prompt),
            Message(role="user", content=task),
        ]
        result = await runner.run(
            sub_provider,
            sub_model,
            sub_messages,
            client=client,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        content = result.final_message.content or ""
        events.append(
            {
                "type": "delegation",
                "subagent": name,
                "task": task,
                "result": content,
                "transcript": result.transcript(),
            }
        )
        return f"[{name}] {content}" if content else f"[{name}] (no output)"
