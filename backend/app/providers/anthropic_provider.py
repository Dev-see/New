"""Adapter for Anthropic's Messages API.

Anthropic differs from OpenAI in several ways this adapter normalizes:

* The system prompt is a top-level ``system`` field, not a message.
* Assistant tool calls are ``tool_use`` content blocks; tool results are
  ``tool_result`` blocks inside a ``user`` message.
* Tools use ``input_schema`` rather than ``parameters``.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.models import ChatRequest, ChatResponse, Message, ToolCall, Usage
from app.providers.base import BuiltRequest, Provider

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class AnthropicProvider(Provider):
    name = "anthropic"

    def build_request(self, req: ChatRequest) -> BuiltRequest:
        system_parts: list[str] = []
        messages: list[dict[str, Any]] = []

        for m in req.messages:
            if m.role == "system":
                if m.content:
                    system_parts.append(m.content)
            elif m.role == "assistant" and m.tool_calls:
                blocks: list[dict[str, Any]] = []
                if m.content:
                    blocks.append({"type": "text", "text": m.content})
                for tc in m.tool_calls:
                    blocks.append(
                        {"type": "tool_use", "id": tc.id, "name": tc.name, "input": tc.arguments}
                    )
                messages.append({"role": "assistant", "content": blocks})
            elif m.role == "tool":
                messages.append(
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "tool_result",
                                "tool_use_id": m.tool_call_id,
                                "content": m.content or "",
                            }
                        ],
                    }
                )
            else:
                messages.append({"role": m.role, "content": m.content or ""})

        body: dict[str, Any] = {
            "model": req.model,
            "messages": messages,
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
        }
        if system_parts:
            body["system"] = "\n\n".join(system_parts)
        if req.tools:
            body["tools"] = [
                {
                    "name": t.name,
                    "description": t.description,
                    "input_schema": t.parameters,
                }
                for t in req.tools
            ]

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "Content-Type": "application/json",
        }
        return BuiltRequest(ANTHROPIC_API_URL, headers, body)

    def parse_response(self, raw: dict[str, Any], model: str) -> ChatResponse:
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        for block in raw.get("content") or []:
            btype = block.get("type")
            if btype == "text":
                text_parts.append(block.get("text", ""))
            elif btype == "tool_use":
                tool_calls.append(
                    ToolCall(
                        id=block.get("id") or f"call_{uuid.uuid4().hex[:8]}",
                        name=block["name"],
                        arguments=block.get("input") or {},
                    )
                )

        usage_raw = raw.get("usage") or {}
        prompt = usage_raw.get("input_tokens", 0)
        completion = usage_raw.get("output_tokens", 0)
        return ChatResponse(
            model=model,
            message=Message(
                role="assistant",
                content="".join(text_parts) or None,
                tool_calls=tool_calls,
            ),
            finish_reason=_map_stop_reason(raw.get("stop_reason")),
            usage=Usage(
                prompt_tokens=prompt,
                completion_tokens=completion,
                total_tokens=prompt + completion,
            ),
        )


def _map_stop_reason(reason: str | None) -> str:
    """Map Anthropic stop reasons onto the OpenAI-style finish_reason vocabulary."""
    return {
        "end_turn": "stop",
        "stop_sequence": "stop",
        "max_tokens": "length",
        "tool_use": "tool_calls",
    }.get(reason or "", "stop")
