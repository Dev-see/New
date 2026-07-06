"""Unified data models for the gateway's internal, provider-agnostic representation.

The gateway speaks an OpenAI-compatible dialect on its public API, but internally
normalizes everything to these models so provider adapters have a single, stable
contract to translate to/from.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant", "tool"]


class ToolCall(BaseModel):
    """A model's request to invoke a tool/function."""

    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class Message(BaseModel):
    """A single chat message in the unified format."""

    role: Role
    content: str | None = None
    # Present on assistant messages that request tool invocations.
    tool_calls: list[ToolCall] = Field(default_factory=list)
    # For role == "tool": which tool call this result answers.
    tool_call_id: str | None = None
    name: str | None = None


class ToolSpec(BaseModel):
    """A tool the model may call, in JSON-Schema form (OpenAI-style parameters)."""

    name: str
    description: str = ""
    parameters: dict[str, Any] = Field(
        default_factory=lambda: {"type": "object", "properties": {}}
    )


class ChatRequest(BaseModel):
    """Unified chat request."""

    model: str
    messages: list[Message]
    tools: list[ToolSpec] = Field(default_factory=list)
    temperature: float = 0.7
    max_tokens: int = 1024
    stream: bool = False


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class ChatResponse(BaseModel):
    """Unified chat response."""

    model: str
    message: Message
    finish_reason: str = "stop"
    usage: Usage = Field(default_factory=Usage)


class ProviderCredential(BaseModel):
    provider: str
    api_key: str
