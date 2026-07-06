"""Optional bearer-token auth for the gateway.

If ``GATEWAY_API_TOKEN`` is set in the environment, every protected endpoint
requires ``Authorization: Bearer <token>``. If it is unset (the default for
local development), the gateway is open and the dependency is a no-op.
"""

from __future__ import annotations

import os
import secrets

from fastapi import Header, HTTPException


def _expected_token() -> str | None:
    token = os.environ.get("GATEWAY_API_TOKEN", "").strip()
    return token or None


def auth_enabled() -> bool:
    return _expected_token() is not None


def require_token(authorization: str | None = Header(default=None)) -> None:
    """FastAPI dependency enforcing the bearer token when auth is enabled."""
    expected = _expected_token()
    if expected is None:
        return

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="missing bearer token")

    presented = authorization[len("Bearer ") :].strip()
    # Constant-time comparison to avoid leaking the token via timing.
    if not secrets.compare_digest(presented, expected):
        raise HTTPException(status_code=401, detail="invalid token")
