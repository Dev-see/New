"""Minimal MCP (Model Context Protocol) client over stdio.

Connects to MCP servers launched as local subprocesses speaking JSON-RPC 2.0
over newline-delimited stdio (the MCP stdio transport). Tools discovered on
connected servers are bridged into the gateway's tool namespace as
``mcp_<server>_<tool>`` so the agent (and the orchestrator's subagents) can
call them exactly like built-in tools.
"""

from __future__ import annotations

import json
import os
import select
import subprocess
from typing import Any

from pydantic import BaseModel, Field

from app.models import ToolSpec
from app.tools import ToolError

PROTOCOL_VERSION = "2024-11-05"
CLIENT_INFO = {"name": "ai-gateway", "version": "0.1.0"}


class MCPError(Exception):
    """Raised when an MCP server cannot be reached or returns an error."""


class MCPServerConfig(BaseModel):
    name: str
    command: str
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)


class MCPServer:
    """One connected stdio MCP server."""

    def __init__(self, config: MCPServerConfig, *, timeout: float = 30.0) -> None:
        self.config = config
        self.timeout = timeout
        self._proc: subprocess.Popen[str] | None = None
        self._next_id = 0
        self.tools: list[dict[str, Any]] = []

    # --- transport ------------------------------------------------------

    def start(self) -> None:
        env = {**os.environ, **self.config.env}
        try:
            self._proc = subprocess.Popen(
                [self.config.command, *self.config.args],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                env=env,
            )
        except OSError as exc:
            raise MCPError(f"failed to launch {self.config.command!r}: {exc}") from exc
        self._request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": CLIENT_INFO,
            },
        )
        self._notify("notifications/initialized")
        self.refresh_tools()

    def stop(self) -> None:
        if self._proc is not None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._proc.kill()
            self._proc = None

    @property
    def alive(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def _send(self, payload: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise MCPError(f"server {self.config.name!r} is not running")
        try:
            self._proc.stdin.write(json.dumps(payload) + "\n")
            self._proc.stdin.flush()
        except (BrokenPipeError, ValueError) as exc:
            raise MCPError(f"server {self.config.name!r} closed its stdin") from exc

    def _notify(self, method: str, params: dict[str, Any] | None = None) -> None:
        msg: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)

    def _request(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._next_id += 1
        req_id = self._next_id
        msg: dict[str, Any] = {"jsonrpc": "2.0", "id": req_id, "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)
        return self._read_response(req_id)

    def _read_response(self, req_id: int) -> dict[str, Any]:
        assert self._proc is not None and self._proc.stdout is not None
        stdout = self._proc.stdout
        while True:
            ready, _, _ = select.select([stdout], [], [], self.timeout)
            if not ready:
                raise MCPError(
                    f"timed out waiting for response from server {self.config.name!r}"
                )
            line = stdout.readline()
            if not line:
                raise MCPError(f"server {self.config.name!r} closed the connection")
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue  # skip non-JSON noise on stdout
            if msg.get("id") != req_id:
                continue  # notification or unrelated response
            if "error" in msg:
                err = msg["error"]
                raise MCPError(f"{err.get('message', 'unknown error')} (code {err.get('code')})")
            return msg.get("result", {})

    # --- MCP operations ---------------------------------------------------

    def refresh_tools(self) -> list[dict[str, Any]]:
        result = self._request("tools/list")
        self.tools = result.get("tools", [])
        return self.tools

    def call_tool(self, name: str, arguments: dict[str, Any]) -> str:
        result = self._request("tools/call", {"name": name, "arguments": arguments})
        parts: list[str] = []
        for block in result.get("content", []):
            if block.get("type") == "text":
                parts.append(block.get("text", ""))
            else:
                parts.append(json.dumps(block))
        text = "\n".join(parts)
        if result.get("isError"):
            return f"ERROR: {text}"
        return text


class MCPManager:
    """Manages connected MCP servers and bridges their tools."""

    PREFIX = "mcp_"

    def __init__(self) -> None:
        self._servers: dict[str, MCPServer] = {}

    def add_server(self, config: MCPServerConfig) -> MCPServer:
        if config.name in self._servers:
            self._servers[config.name].stop()
        server = MCPServer(config)
        try:
            server.start()
        except MCPError:
            server.stop()
            raise
        self._servers[config.name] = server
        return server

    def remove_server(self, name: str) -> None:
        server = self._servers.pop(name, None)
        if server is None:
            raise KeyError(f"unknown MCP server: {name!r}")
        server.stop()

    def list_servers(self) -> list[dict[str, Any]]:
        return [
            {
                "name": s.config.name,
                "command": s.config.command,
                "args": s.config.args,
                "alive": s.alive,
                "tools": [t.get("name", "") for t in s.tools],
            }
            for s in self._servers.values()
        ]

    def tool_specs(self) -> list[ToolSpec]:
        specs: list[ToolSpec] = []
        for server in self._servers.values():
            for tool in server.tools:
                specs.append(
                    ToolSpec(
                        name=f"{self.PREFIX}{server.config.name}_{tool.get('name', '')}",
                        description=f"[MCP:{server.config.name}] {tool.get('description', '')}",
                        parameters=tool.get(
                            "inputSchema", {"type": "object", "properties": {}}
                        ),
                    )
                )
        return specs

    def owns(self, tool_name: str) -> bool:
        return self._resolve(tool_name) is not None

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> str:
        resolved = self._resolve(tool_name)
        if resolved is None:
            raise ToolError(f"unknown MCP tool: {tool_name!r}")
        server, bare_name = resolved
        try:
            return server.call_tool(bare_name, arguments)
        except MCPError as exc:
            raise ToolError(str(exc)) from exc

    def _resolve(self, tool_name: str) -> tuple[MCPServer, str] | None:
        if not tool_name.startswith(self.PREFIX):
            return None
        rest = tool_name[len(self.PREFIX):]
        for server in self._servers.values():
            prefix = f"{server.config.name}_"
            if rest.startswith(prefix):
                bare = rest[len(prefix):]
                if any(t.get("name") == bare for t in server.tools):
                    return server, bare
        return None

    def shutdown(self) -> None:
        for server in self._servers.values():
            server.stop()
        self._servers.clear()
