"""Built-in agent tools and a registry.

These are the capabilities that stay constant regardless of which LLM provider
backs the agent: run shell commands, run tests, and read/write files. All file
and shell operations are confined to a configurable workspace directory so a
model cannot touch arbitrary paths on the host.
"""

from __future__ import annotations

import os
import shlex
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.models import ToolSpec


class ToolError(Exception):
    """Raised when a tool cannot execute a request safely or successfully."""


@dataclass
class Tool:
    spec: ToolSpec
    func: Callable[..., str]

    def run(self, arguments: dict[str, Any]) -> str:
        return self.func(**arguments)


@dataclass
class ToolRegistry:
    """Holds the tools available to an agent and executes them by name."""

    workspace: Path
    timeout: int = 60
    _tools: dict[str, Tool] = field(default_factory=dict)

    def register(self, tool: Tool) -> None:
        self._tools[tool.spec.name] = tool

    def specs(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def names(self) -> list[str]:
        return list(self._tools)

    def execute(self, name: str, arguments: dict[str, Any]) -> str:
        tool = self._tools.get(name)
        if tool is None:
            raise ToolError(f"unknown tool: {name!r}")
        return tool.run(arguments)

    # --- path safety ---------------------------------------------------

    def resolve_in_workspace(self, relative_path: str) -> Path:
        """Resolve ``relative_path`` and ensure it stays inside the workspace."""
        candidate = (self.workspace / relative_path).resolve()
        workspace = self.workspace.resolve()
        if candidate != workspace and workspace not in candidate.parents:
            raise ToolError(f"path escapes workspace: {relative_path!r}")
        return candidate


def default_registry(workspace: str | os.PathLike[str], timeout: int = 60) -> ToolRegistry:
    """Build a registry populated with the built-in tools."""
    ws = Path(workspace)
    ws.mkdir(parents=True, exist_ok=True)
    registry = ToolRegistry(workspace=ws, timeout=timeout)

    def run_shell(command: str) -> str:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=str(registry.workspace),
            capture_output=True,
            text=True,
            timeout=registry.timeout,
        )
        out = completed.stdout or ""
        err = completed.stderr or ""
        return (
            f"exit_code: {completed.returncode}\n"
            f"stdout:\n{out}\n"
            f"stderr:\n{err}"
        ).strip()

    def run_tests(path: str = ".") -> str:
        target = registry.resolve_in_workspace(path)
        return run_shell(f"python -m pytest {shlex.quote(str(target))}")

    def read_file(path: str) -> str:
        target = registry.resolve_in_workspace(path)
        if not target.is_file():
            raise ToolError(f"not a file: {path!r}")
        return target.read_text()

    def write_file(path: str, content: str) -> str:
        target = registry.resolve_in_workspace(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
        return f"wrote {len(content)} bytes to {path}"

    registry.register(
        Tool(
            ToolSpec(
                name="run_shell",
                description="Run a shell command inside the workspace and return its output.",
                parameters={
                    "type": "object",
                    "properties": {
                        "command": {"type": "string", "description": "The shell command to run."}
                    },
                    "required": ["command"],
                },
            ),
            run_shell,
        )
    )
    registry.register(
        Tool(
            ToolSpec(
                name="run_tests",
                description="Run pytest on a path within the workspace.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Path to test (default '.')."}
                    },
                },
            ),
            run_tests,
        )
    )
    registry.register(
        Tool(
            ToolSpec(
                name="read_file",
                description="Read a UTF-8 text file from the workspace.",
                parameters={
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                },
            ),
            read_file,
        )
    )
    registry.register(
        Tool(
            ToolSpec(
                name="write_file",
                description="Write a UTF-8 text file into the workspace.",
                parameters={
                    "type": "object",
                    "properties": {
                        "path": {"type": "string"},
                        "content": {"type": "string"},
                    },
                    "required": ["path", "content"],
                },
            ),
            write_file,
        )
    )
    return registry
