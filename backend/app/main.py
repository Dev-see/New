"""FastAPI application exposing the gateway.

Public endpoints:

* ``GET  /health``               — liveness probe.
* ``GET  /v1/providers``         — provider list + which are configured.
* ``POST /v1/providers``         — set a provider API key at runtime.
* ``GET  /v1/tools``             — the agent's built-in tool specs.
* ``POST /v1/chat/completions``  — OpenAI-compatible single-turn chat.
* ``POST /v1/agent``             — run the tool-using agent loop.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agent import AgentRunner
from app.config import CredentialStore, known_providers
from app.models import ChatRequest, Message
from app.routing import UnknownModelError, resolve_provider
from app.tools import default_registry

WORKSPACE = os.environ.get("AGENT_WORKSPACE", os.path.join(os.getcwd(), "workspace"))

app = FastAPI(title="AI Gateway", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

credentials = CredentialStore()
registry = default_registry(WORKSPACE)
agent_runner = AgentRunner(registry)


class SetKeyRequest(BaseModel):
    provider: str
    api_key: str


class AgentRequest(BaseModel):
    model: str
    messages: list[Message]
    temperature: float = 0.7
    max_tokens: int = 1024
    max_steps: int = 10


def _provider_for(model: str):
    try:
        provider_name, bare_model = resolve_provider(model)
    except UnknownModelError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not credentials.has_key(provider_name):
        raise HTTPException(
            status_code=400,
            detail=f"no API key configured for provider {provider_name!r}",
        )
    return credentials.get_provider(provider_name), provider_name, bare_model


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/v1/providers")
def list_providers() -> dict[str, Any]:
    configured = set(credentials.configured_providers())
    return {
        "providers": [
            {"name": name, "configured": name in configured} for name in known_providers()
        ]
    }


@app.post("/v1/providers")
def set_provider_key(body: SetKeyRequest) -> dict[str, Any]:
    try:
        credentials.set_key(body.provider, body.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"provider": body.provider, "configured": True}


@app.get("/v1/tools")
def list_tools() -> dict[str, Any]:
    return {"tools": [spec.model_dump() for spec in registry.specs()]}


@app.post("/v1/chat/completions")
async def chat_completions(req: ChatRequest) -> dict[str, Any]:
    provider, _, bare_model = _provider_for(req.model)
    routed = req.model_copy(update={"model": bare_model})
    async with httpx.AsyncClient(timeout=60) as client:
        try:
            response = await provider.chat(routed, client=client)
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=exc.response.status_code,
                detail=f"upstream provider error: {exc.response.text}",
            ) from exc
    return response.model_dump()


@app.post("/v1/agent")
async def run_agent(body: AgentRequest) -> dict[str, Any]:
    provider, provider_name, bare_model = _provider_for(body.model)
    runner = AgentRunner(registry, max_steps=body.max_steps)
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            result = await runner.run(
                provider,
                bare_model,
                body.messages,
                client=client,
                temperature=body.temperature,
                max_tokens=body.max_tokens,
            )
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=exc.response.status_code,
                detail=f"upstream provider error: {exc.response.text}",
            ) from exc
    return {
        "provider": provider_name,
        "model": body.model,
        "final_message": result.final_message.model_dump(),
        "transcript": result.transcript(),
    }
