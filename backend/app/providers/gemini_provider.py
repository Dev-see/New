"""Adapter for Google's Gemini (generativelanguage) API.

Gemini uses ``contents`` with ``parts`` and the role name ``model`` for the
assistant. Tool calls are ``functionCall`` parts and results are
``functionResponse`` parts. Tools are declared under
``tools[].functionDeclarations``. The system prompt goes in
``systemInstruction``.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.models import ChatRequest, ChatResponse, Message, ToolCall, Usage
from app.providers.base import BuiltRequest, Provider

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"


class GeminiProvider(Provider):
    name = "gemini"

    def build_request(self, req: ChatRequest) -> BuiltRequest:
        system_parts: list[str] = []
        contents: list[dict[str, Any]] = []

        for m in req.messages:
            if m.role == "system":
                if m.content:
                    system_parts.append(m.content)
            elif m.role == "assistant" and m.tool_calls:
                parts: list[dict[str, Any]] = []
                if m.content:
                    parts.append({"text": m.content})
                for tc in m.tool_calls:
                    parts.append({"functionCall": {"name": tc.name, "args": tc.arguments}})
                contents.append({"role": "model", "parts": parts})
            elif m.role == "tool":
                contents.append(
                    {
                        "role": "user",
                        "parts": [
                            {
                                "functionResponse": {
                                    "name": m.name or m.tool_call_id or "tool",
                                    "response": {"result": m.content or ""},
                                }
                            }
                        ],
                    }
                )
            else:
                role = "model" if m.role == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": m.content or ""}]})

        body: dict[str, Any] = {
            "contents": contents,
            "generationConfig": {
                "temperature": req.temperature,
                "maxOutputTokens": req.max_tokens,
            },
        }
        if system_parts:
            body["systemInstruction"] = {"parts": [{"text": "\n\n".join(system_parts)}]}
        if req.tools:
            body["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": t.name,
                            "description": t.description,
                            "parameters": t.parameters,
                        }
                        for t in req.tools
                    ]
                }
            ]

        url = f"{GEMINI_BASE_URL}/{req.model}:generateContent?key={self.api_key}"
        headers = {"Content-Type": "application/json"}
        return BuiltRequest(url, headers, body)

    def parse_response(self, raw: dict[str, Any], model: str) -> ChatResponse:
        candidates = raw.get("candidates") or []
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []
        finish_reason = "stop"

        if candidates:
            cand = candidates[0]
            finish_reason = _map_finish_reason(cand.get("finishReason"))
            for part in (cand.get("content") or {}).get("parts") or []:
                if "text" in part:
                    text_parts.append(part["text"])
                elif "functionCall" in part:
                    fc = part["functionCall"]
                    tool_calls.append(
                        ToolCall(
                            id=f"call_{uuid.uuid4().hex[:8]}",
                            name=fc["name"],
                            arguments=fc.get("args") or {},
                        )
                    )

        if tool_calls:
            finish_reason = "tool_calls"

        usage_raw = raw.get("usageMetadata") or {}
        prompt = usage_raw.get("promptTokenCount", 0)
        completion = usage_raw.get("candidatesTokenCount", 0)
        return ChatResponse(
            model=model,
            message=Message(
                role="assistant",
                content="".join(text_parts) or None,
                tool_calls=tool_calls,
            ),
            finish_reason=finish_reason,
            usage=Usage(
                prompt_tokens=prompt,
                completion_tokens=completion,
                total_tokens=usage_raw.get("totalTokenCount", prompt + completion),
            ),
        )


def _map_finish_reason(reason: str | None) -> str:
    return {
        "STOP": "stop",
        "MAX_TOKENS": "length",
        "SAFETY": "content_filter",
        "RECITATION": "content_filter",
    }.get(reason or "", "stop")
