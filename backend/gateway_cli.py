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


def cmd_run(client: GatewayClient, args: argparse.Namespace) -> int:
    turn = client.run_agent(args.model, args.prompt, max_steps=args.max_steps)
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="AI Gateway CLI client")
    parser.add_argument("--url", default="http://localhost:8000", help="Gateway base URL")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="Run a tool-using agent turn")
    run.add_argument("prompt", help="The user prompt")
    run.add_argument("--model", default="gpt-4o")
    run.add_argument("--max-steps", type=int, default=8)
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
