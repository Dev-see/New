# AI Gateway

One agent, any model. A unified, OpenAI-compatible gateway that lets a single
tool-using agent run on many providers interchangeably — so the agent's core
capabilities (terminal, test-running, file editing) stay identical no matter
which model backs it, and other agents can wrap the gateway to call those same
tools.

**Providers:** OpenAI, Anthropic (Claude), Google Gemini (native adapters),
plus Groq, Mistral, DeepSeek, OpenRouter, xAI (Grok) and local Ollama
(OpenAI-compatible). Pick a model with a provider prefix (`groq/…`,
`openrouter/…`) or a well-known name (`gpt-4o`, `claude-…`, `gemini-…`).

## Why

Each provider speaks a different dialect for chat and, especially, for
tool/function calling:

| Concept        | OpenAI                    | Anthropic                   | Gemini                          |
| -------------- | ------------------------- | --------------------------- | ------------------------------- |
| System prompt  | `system` message          | top-level `system`          | `systemInstruction`             |
| Tool schema    | `tools[].function`        | `tools[].input_schema`      | `tools[].functionDeclarations`  |
| Tool call      | `tool_calls`              | `tool_use` block            | `functionCall` part             |
| Tool result    | `role: tool`              | `tool_result` block         | `functionResponse` part         |
| Assistant role | `assistant`               | `assistant`                 | `model`                         |

The gateway normalizes all of this to one internal format, so the agent loop
and the built-in tools never need to know which provider is in use.

## Architecture

```
frontend/ (React + Vite + Tailwind + Framer Motion)
   │  animated chat UI · provider keys · subagents · MCP servers · transcript
   ▼
backend/  (FastAPI)
   /v1/chat/completions   single-turn, OpenAI-compatible
   /v1/agent              tool-using agent loop (optionally with subagents)
   /v1/providers          set/inspect provider keys
   /v1/tools              list built-in + MCP-bridged agent tools
   /v1/tools/execute      directly invoke a tool (for other agents)
   /v1/subagents          roster of specialist subagents (add/remove/run)
   /v1/mcp/servers        connect/inspect stdio MCP servers
   /v1/mcp/call           directly invoke a bridged MCP tool
      │
      ├─ routing.py         model name → provider
      ├─ providers/*        per-provider request/response adapters
      ├─ agent.py           provider-agnostic tool loop
      ├─ subagents.py       specialist roster + delegating orchestrator
      ├─ mcp.py             stdio MCP client + tool bridging
      ├─ tools.py           run_shell · run_tests · read_file · write_file
      ├─ auth.py            optional bearer-token gate
      └─ client.py          Python client (see gateway_cli.py)
```

## Subagents

The orchestrator is a top-level agent loop with one extra tool,
`delegate_to_subagent`, so the model can hand focused work to a pre-prompted
specialist and get its answer back. Four ship by default — `researcher`,
`coder`, `reviewer`, `tester` — each with its own system prompt and step
budget; register more at runtime via `POST /v1/subagents`. Every subagent runs
the same provider-agnostic tool loop (and any bridged MCP tools), so it works
on any provider. Toggle delegation from the UI header, the `use_subagents`
flag on `/v1/agent`, or `--subagents` on the CLI. Delegations appear as
expandable cards in the transcript.

## MCP (Model Context Protocol)

Connect local stdio MCP servers and their tools are bridged into the agent's
namespace as `mcp_<server>_<tool>`, callable exactly like the built-ins:

```bash
python gateway_cli.py mcp add filesystem npx -y @modelcontextprotocol/server-filesystem /tmp
python gateway_cli.py mcp list
python gateway_cli.py tools           # now includes the bridged MCP tools
```

Or add one from the **MCP** tab in the UI.

The built-in tools run inside a sandboxed workspace directory (path traversal
outside it is blocked).

## Using it from another agent

Any agent can drive the gateway over HTTP. From Python:

```python
from app.client import GatewayClient

with GatewayClient("http://localhost:8000") as gw:
    gw.set_key("gemini", "…")                       # or seed via env
    turn = gw.run_agent("gemini-1.5-pro", "create hi.txt then read it back")
    print(turn.content)                             # terminal/file tools ran via Gemini

    # or call a tool directly, no model involved:
    gw.list_tools()
```

Or from the CLI:

```bash
python gateway_cli.py providers
python gateway_cli.py run --model gpt-4o -v "run the tests in ."
```

## Auth

Set `GATEWAY_API_TOKEN` to require `Authorization: Bearer <token>` on every
`/v1/*` endpoint (`/health` stays open). Leave it unset for open local dev.
Provider keys are seeded from env vars (`OPENAI_API_KEY`, `GROQ_API_KEY`, …) and
can also be added/updated at runtime via `POST /v1/providers`.

## Run locally

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

Provider keys can be supplied via env (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`,
`GEMINI_API_KEY`) or set at runtime through the UI / `POST /v1/providers`.

### Frontend

```bash
cd frontend
npm install
npm run dev   # http://localhost:5173, proxies /v1 to the backend on :8000
```

## Tests

```bash
cd backend
pytest                       # 97 unit tests
pytest --cov=app             # coverage report
ruff check .                 # lint
```

The adapter translation logic is split into pure `build_request` /
`parse_response` functions so it is fully unit-tested without any network
calls; the agent loop is tested with a scripted fake provider.

## Security notes

- Provider API keys live only in the gateway process and are never serialized
  back to the browser.
- `run_shell` executes commands on the host inside the workspace directory.
  Treat the gateway as a trusted, local-only service; do not expose it to
  untrusted input without further sandboxing.
