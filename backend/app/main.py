"""FastAPI application exposing the gateway.

Public endpoints:

* ``GET  /health``               — liveness probe.
* ``GET  /v1/providers``         — provider list + which are configured.
* ``POST /v1/providers``         — set a provider API key at runtime.
* ``GET  /v1/tools``             — the agent's built-in tool specs.
* ``POST /v1/tools/execute``     — directly invoke a built-in tool (for other agents).
* ``POST /v1/chat/completions``  — OpenAI-compatible single-turn chat.
* ``POST /v1/agent``             — run the tool-using agent loop (optionally with subagents).
* ``GET  /v1/subagents``         — the subagent roster.
* ``POST /v1/subagents``         — add/update a custom subagent.
* ``DELETE /v1/subagents/{name}``— remove a subagent.
* ``POST /v1/subagents/run``     — run a single subagent directly.
* ``GET  /v1/mcp/servers``       — connected MCP servers and their tools.
* ``POST /v1/mcp/servers``       — connect a stdio MCP server.
* ``DELETE /v1/mcp/servers/{name}`` — disconnect an MCP server.
* ``POST /v1/mcp/call``          — invoke a bridged MCP tool directly.

When ``GATEWAY_API_TOKEN`` is set, every endpoint except ``/health`` requires
``Authorization: Bearer <token>``.
"""

from __future__ import annotations

import os
from typing import Any

import httpx
from fastapi import APIRouter, Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.agent import AgentRunner
from app.auth import auth_enabled, require_token
from app.config import CredentialStore, known_providers
from app.mcp import MCPError, MCPManager, MCPServerConfig
from app.models import ChatRequest, Message, ToolSpec
from app.routing import UnknownModelError, resolve_provider
from app.subagents import Orchestrator, SubagentSpec, default_subagents
from app.tools import ToolError, ToolRegistry, default_registry

WORKSPACE = os.environ.get("AGENT_WORKSPACE", os.path.join(os.getcwd(), "workspace"))

app = FastAPI(title="AI Gateway", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# All /v1 endpoints are gated by the (optional) bearer token; /health is not.
v1 = APIRouter(prefix="/v1", dependencies=[Depends(require_token)])

credentials = CredentialStore()
registry = default_registry(WORKSPACE)
agent_runner = AgentRunner(registry)
subagents = default_subagents()
mcp = MCPManager()


class Toolbox:
    """Built-in tools plus any tools bridged from connected MCP servers."""

    def __init__(self, builtin: ToolRegistry, mcp_manager: MCPManager) -> None:
        self.builtin = builtin
        self.mcp = mcp_manager

    def specs(self) -> list[ToolSpec]:
        return [*self.builtin.specs(), *self.mcp.tool_specs()]

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        if self.mcp.owns(name):
            return self.mcp.execute(name, arguments)
        return self.builtin.execute(name, arguments)


toolbox = Toolbox(registry, mcp)


class SetKeyRequest(BaseModel):
    provider: str
    api_key: str


class ToolExecuteRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = {}


class AgentRequest(BaseModel):
    model: str
    messages: list[Message]
    temperature: float = 0.7
    max_tokens: int = 1024
    max_steps: int = 10
    use_subagents: bool = False


class SubagentRunRequest(BaseModel):
    subagent: str
    task: str
    model: str
    temperature: float = 0.7
    max_tokens: int = 1024


class MCPCallRequest(BaseModel):
    name: str
    arguments: dict[str, Any] = {}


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
def health() -> dict[str, Any]:
    return {"status": "ok", "auth_required": auth_enabled()}


@v1.get("/providers")
def list_providers() -> dict[str, Any]:
    configured = set(credentials.configured_providers())
    return {
        "providers": [
            {"name": name, "configured": name in configured} for name in known_providers()
        ]
    }


@v1.post("/providers")
def set_provider_key(body: SetKeyRequest) -> dict[str, Any]:
    try:
        credentials.set_key(body.provider, body.api_key)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"provider": body.provider, "configured": True}


@v1.get("/tools")
def list_tools() -> dict[str, Any]:
    return {"tools": [spec.model_dump() for spec in toolbox.specs()]}


@v1.post("/tools/execute")
def execute_tool(body: ToolExecuteRequest) -> dict[str, Any]:
    """Directly invoke a built-in tool, so external agents can wrap them."""
    try:
        output = toolbox.execute(body.name, body.arguments)
    except ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"tool": body.name, "output": output}


@v1.post("/chat/completions")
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


def _resolve_for_orchestrator(model: str):
    provider, _, bare_model = _provider_for(model)
    return provider, bare_model


@v1.post("/agent")
async def run_agent(body: AgentRequest) -> dict[str, Any]:
    provider, provider_name, bare_model = _provider_for(body.model)
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            if body.use_subagents:
                orchestrator = Orchestrator(
                    toolbox,
                    subagents,
                    max_steps=body.max_steps,
                    provider_resolver=_resolve_for_orchestrator,
                )
                orch_result = await orchestrator.run(
                    provider,
                    bare_model,
                    body.messages,
                    client=client,
                    temperature=body.temperature,
                    max_tokens=body.max_tokens,
                )
                final_message = orch_result.final_message
                transcript = orch_result.events
            else:
                runner = AgentRunner(toolbox, max_steps=body.max_steps)
                result = await runner.run(
                    provider,
                    bare_model,
                    body.messages,
                    client=client,
                    temperature=body.temperature,
                    max_tokens=body.max_tokens,
                )
                final_message = result.final_message
                transcript = result.transcript()
        except httpx.HTTPStatusError as exc:
            raise HTTPException(
                status_code=exc.response.status_code,
                detail=f"upstream provider error: {exc.response.text}",
            ) from exc
    return {
        "provider": provider_name,
        "model": body.model,
        "final_message": final_message.model_dump(),
        "transcript": transcript,
    }


@v1.get("/subagents")
def list_subagents() -> dict[str, Any]:
    return {"subagents": [s.model_dump() for s in subagents.list()]}


@v1.post("/subagents")
def upsert_subagent(spec: SubagentSpec) -> dict[str, Any]:
    subagents.register(spec)
    return {"subagent": spec.name, "registered": True}


@v1.delete("/subagents/{name}")
def delete_subagent(name: str) -> dict[str, Any]:
    try:
        subagents.remove(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"subagent": name, "removed": True}


@v1.post("/subagents/run")
async def run_subagent(body: SubagentRunRequest) -> dict[str, Any]:
    try:
        spec = subagents.get(body.subagent)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    provider, provider_name, bare_model = _provider_for(spec.model or body.model)
    runner = AgentRunner(toolbox, max_steps=spec.max_steps)
    messages = [
        Message(role="system", content=spec.system_prompt),
        Message(role="user", content=body.task),
    ]
    async with httpx.AsyncClient(timeout=120) as client:
        try:
            result = await runner.run(
                provider,
                bare_model,
                messages,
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
        "subagent": spec.name,
        "final_message": result.final_message.model_dump(),
        "transcript": result.transcript(),
    }


@v1.get("/mcp/servers")
def list_mcp_servers() -> dict[str, Any]:
    return {"servers": mcp.list_servers()}


@v1.post("/mcp/servers")
def add_mcp_server(config: MCPServerConfig) -> dict[str, Any]:
    try:
        server = mcp.add_server(config)
    except MCPError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "server": config.name,
        "connected": True,
        "tools": [t.get("name", "") for t in server.tools],
    }


@v1.delete("/mcp/servers/{name}")
def remove_mcp_server(name: str) -> dict[str, Any]:
    try:
        mcp.remove_server(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"server": name, "removed": True}


@v1.post("/mcp/call")
def call_mcp_tool(body: MCPCallRequest) -> dict[str, Any]:
    try:
        output = mcp.execute(body.name, body.arguments)
    except ToolError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"tool": body.name, "output": output}


@app.on_event("shutdown")
def _shutdown_mcp() -> None:
    mcp.shutdown()


app.include_router(v1)
