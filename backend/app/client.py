"""A small client for driving the AI Gateway from Python (or the CLI).

This is what lets an external agent — including Devin — talk to a running
gateway: point it at the gateway's base URL, set a provider key once, then run
tool-using agent turns against whichever model you choose.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class AgentTurn:
    """The result of one :meth:`GatewayClient.run_agent` call."""

    provider: str
    model: str
    content: str
    transcript: list[dict[str, Any]]


class GatewayClient:
    """Synchronous client for the gateway's HTTP API."""

    def __init__(self, base_url: str = "http://localhost:8000", timeout: float = 120.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.Client(base_url=self.base_url, timeout=timeout)

    def __enter__(self) -> GatewayClient:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def _raise_for_detail(self, resp: httpx.Response) -> None:
        if resp.is_success:
            return
        try:
            detail = resp.json().get("detail", resp.text)
        except Exception:  # noqa: BLE001
            detail = resp.text
        raise GatewayError(f"{resp.status_code}: {detail}")

    def health(self) -> bool:
        resp = self._client.get("/health")
        return resp.is_success and resp.json().get("status") == "ok"

    def list_providers(self) -> list[dict[str, Any]]:
        resp = self._client.get("/v1/providers")
        self._raise_for_detail(resp)
        return resp.json()["providers"]

    def set_key(self, provider: str, api_key: str) -> None:
        resp = self._client.post(
            "/v1/providers", json={"provider": provider, "api_key": api_key}
        )
        self._raise_for_detail(resp)

    def list_tools(self) -> list[dict[str, Any]]:
        resp = self._client.get("/v1/tools")
        self._raise_for_detail(resp)
        return resp.json()["tools"]

    def list_subagents(self) -> list[dict[str, Any]]:
        resp = self._client.get("/v1/subagents")
        self._raise_for_detail(resp)
        return resp.json()["subagents"]

    def run_subagent(self, subagent: str, task: str, model: str) -> AgentTurn:
        resp = self._client.post(
            "/v1/subagents/run",
            json={"subagent": subagent, "task": task, "model": model},
        )
        self._raise_for_detail(resp)
        data = resp.json()
        return AgentTurn(
            provider=data["provider"],
            model=model,
            content=data["final_message"].get("content") or "",
            transcript=data.get("transcript", []),
        )

    def list_mcp_servers(self) -> list[dict[str, Any]]:
        resp = self._client.get("/v1/mcp/servers")
        self._raise_for_detail(resp)
        return resp.json()["servers"]

    def add_mcp_server(
        self,
        name: str,
        command: str,
        args: list[str] | None = None,
        env: dict[str, str] | None = None,
    ) -> list[str]:
        resp = self._client.post(
            "/v1/mcp/servers",
            json={"name": name, "command": command, "args": args or [], "env": env or {}},
        )
        self._raise_for_detail(resp)
        return resp.json()["tools"]

    def remove_mcp_server(self, name: str) -> None:
        resp = self._client.delete(f"/v1/mcp/servers/{name}")
        self._raise_for_detail(resp)

    def run_agent(
        self,
        model: str,
        prompt: str | list[dict[str, str]],
        *,
        max_steps: int = 8,
        use_subagents: bool = False,
    ) -> AgentTurn:
        """Run a tool-using agent turn.

        ``prompt`` may be a plain string (treated as a single user message) or a
        full list of ``{"role": ..., "content": ...}`` messages.
        """
        messages = (
            [{"role": "user", "content": prompt}] if isinstance(prompt, str) else prompt
        )
        resp = self._client.post(
            "/v1/agent",
            json={
                "model": model,
                "messages": messages,
                "max_steps": max_steps,
                "use_subagents": use_subagents,
            },
        )
        self._raise_for_detail(resp)
        data = resp.json()
        return AgentTurn(
            provider=data["provider"],
            model=data["model"],
            content=data["final_message"].get("content") or "",
            transcript=data.get("transcript", []),
        )


class GatewayError(RuntimeError):
    """Raised when the gateway returns a non-success response."""
