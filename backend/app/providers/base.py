"""Provider adapter contract.

Each adapter is split into three concerns so the translation logic can be unit
tested without any network access:

* :meth:`build_request` — pure function: unified request -> (url, headers, body)
* :meth:`parse_response` — pure function: raw provider JSON -> unified response
* :meth:`chat` — performs the HTTP call, delegating translation to the two above.
"""

from __future__ import annotations

import abc
from typing import Any

import httpx

from app.models import ChatRequest, ChatResponse


class BuiltRequest:
    """A ready-to-send HTTP request produced by an adapter."""

    __slots__ = ("url", "headers", "body")

    def __init__(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> None:
        self.url = url
        self.headers = headers
        self.body = body

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, BuiltRequest):
            return NotImplemented
        return (self.url, self.headers, self.body) == (other.url, other.headers, other.body)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"BuiltRequest(url={self.url!r}, headers={self.headers!r}, body={self.body!r})"


class Provider(abc.ABC):
    """Base class for all provider adapters."""

    #: Short provider identifier, e.g. "openai".
    name: str = ""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    @abc.abstractmethod
    def build_request(self, req: ChatRequest) -> BuiltRequest:
        """Translate a unified request into a provider-specific HTTP request."""

    @abc.abstractmethod
    def parse_response(self, raw: dict[str, Any], model: str) -> ChatResponse:
        """Translate a provider's raw JSON response into the unified format."""

    async def chat(self, req: ChatRequest, *, client: httpx.AsyncClient) -> ChatResponse:
        """Perform the request against the provider and return a unified response."""
        built = self.build_request(req)
        resp = await client.post(built.url, headers=built.headers, json=built.body)
        resp.raise_for_status()
        return self.parse_response(resp.json(), req.model)
