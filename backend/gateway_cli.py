#!/usr/bin/env python3
"""Command-line client for the AI Gateway.

Examples:
    # one-shot agent turn against a running gateway
    python gateway_cli.py run --model gpt-4o "create hello.txt with 'hi' then read it back"

    # inspect what's configured
    python gateway_cli.py providers
    python gateway_cli.py tools

    # set a provider key
    python gateway_cli.py set-key --provider gemini --api-key "$GEMINI_API_KEY"
"""

from __future__ import annotations

import argparse
import sys

from app.client import GatewayClient, GatewayError


def _print_transcript(transcript: list[dict]) -> None:
    for event in transcript:
        if event["type"] == "tool_call":
            print(f"  \u25b8 {event['name']}({event['arguments']})")
        elif event["type"] == "tool_result":
            snippet = event["content"].strip().splitlines()
            head = snippet[0] if snippet else ""
            print(f"  \u25c2 {head}")
        elif event["type"] == "delegation":
            print(f"  \u21b3 [{event['subagent']}] {event['task']}")
            head = (event.get("result") or "").strip().splitlines()
            if head:
                print(f"    \u25c2 {head[0]}")


def cmd_run(client: GatewayClient, args: argparse.Namespace) -> int:
    turn = client.run_agent(
        args.model, args.prompt, max_steps=args.max_steps, use_subagents=args.subagents
    )
    print(f"[{turn.provider} / {turn.model}]")
    if args.verbose:
        _print_transcript(turn.transcript)
    print(turn.content)
    return 0


def cmd_providers(client: GatewayClient, _: argparse.Namespace) -> int:
    for p in client.list_providers():
        mark = "\u2713" if p["configured"] else "\u2717"
        print(f"  {mark} {p['name']}")
    return 0


def cmd_tools(client: GatewayClient, _: argparse.Namespace) -> int:
    for t in client.list_tools():
        print(f"  {t['name']}: {t['description']}")
    return 0


def cmd_set_key(client: GatewayClient, args: argparse.Namespace) -> int:
    client.set_key(args.provider, args.api_key)
    print(f"configured {args.provider}")
    return 0


def cmd_subagents(client: GatewayClient, _: argparse.Namespace) -> int:
    for s in client.list_subagents():
        model = f" (model: {s['model']})" if s.get("model") else ""
        print(f"  {s['name']}{model}: {s['description']}")
    return 0


def cmd_delegate(client: GatewayClient, args: argparse.Namespace) -> int:
    turn = client.run_subagent(args.subagent, args.task, args.model)
    print(f"[{turn.provider} / {args.subagent}]")
    if args.verbose:
        _print_transcript(turn.transcript)
    print(turn.content)
    return 0


def cmd_mcp(client: GatewayClient, args: argparse.Namespace) -> int:
    if args.mcp_command == "list":
        servers = client.list_mcp_servers()
        if not servers:
            print("  (no MCP servers connected)")
        for s in servers:
            status = "up" if s["alive"] else "down"
            print(f"  [{status}] {s['name']}: {s['command']} {' '.join(s['args'])}")
            for t in s["tools"]:
                print(f"      \u2192 {t}")
    elif args.mcp_command == "add":
        tools = client.add_mcp_server(args.name, args.server_command, args.args)
        print(f"connected {args.name} ({len(tools)} tools: {', '.join(tools)})")
    elif args.mcp_command == "remove":
        client.remove_mcp_server(args.name)
        print(f"disconnected {args.name}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AI Gateway CLI client")
    parser.add_argument("--url", default="http://localhost:8000", help="Gateway base URL")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run a tool-using agent turn")
    run.add_argument("prompt", help="The user prompt")
    run.add_argument("--model", default="gpt-4o")
    run.add_argument("--max-steps", type=int, default=8)
    run.add_argument(
        "--subagents", action="store_true", help="Let the agent delegate to subagents"
    )
    run.add_argument("-v", "--verbose", action="store_true", help="Print the tool transcript")
    run.set_defaults(func=cmd_run)

    providers = sub.add_parser("providers", help="List providers and whether they are configured")
    providers.set_defaults(func=cmd_providers)

    tools = sub.add_parser("tools", help="List the agent's built-in tools")
    tools.set_defaults(func=cmd_tools)

    set_key = sub.add_parser("set-key", help="Set a provider API key")
    set_key.add_argument("--provider", required=True)
    set_key.add_argument("--api-key", required=True)
    set_key.set_defaults(func=cmd_set_key)

    subagents = sub.add_parser("subagents", help="List the subagent roster")
    subagents.set_defaults(func=cmd_subagents)

    delegate = sub.add_parser("delegate", help="Run a single subagent directly")
    delegate.add_argument("subagent", help="Subagent name (e.g. researcher, coder)")
    delegate.add_argument("task", help="The task to delegate")
    delegate.add_argument("--model", default="gpt-4o")
    delegate.add_argument("-v", "--verbose", action="store_true")
    delegate.set_defaults(func=cmd_delegate)

    mcp = sub.add_parser("mcp", help="Manage MCP servers")
    mcp_sub = mcp.add_subparsers(dest="mcp_command", required=True)
    mcp_list = mcp_sub.add_parser("list", help="List connected MCP servers")
    mcp_list.set_defaults(func=cmd_mcp)
    mcp_add = mcp_sub.add_parser("add", help="Connect a stdio MCP server")
    mcp_add.add_argument("name")
    mcp_add.add_argument("server_command", help="Executable to launch")
    mcp_add.add_argument("args", nargs="*", help="Arguments for the executable")
    mcp_add.set_defaults(func=cmd_mcp)
    mcp_remove = mcp_sub.add_parser("remove", help="Disconnect an MCP server")
    mcp_remove.add_argument("name")
    mcp_remove.set_defaults(func=cmd_mcp)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    with GatewayClient(args.url) as client:
        try:
            return args.func(client, args)
        except GatewayError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        except httpx_connect_error() as exc:  # pragma: no cover - network dependent
            print(f"could not reach gateway at {args.url}: {exc}", file=sys.stderr)
            return 2


def httpx_connect_error() -> type[Exception]:
    import httpx

    return httpx.ConnectError


if __name__ == "__main__":
    raise SystemExit(main())
