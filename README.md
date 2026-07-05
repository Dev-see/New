# AI Gateway

One agent, any model. A unified, OpenAI-compatible gateway that lets a single
tool-using agent run on **OpenAI, Anthropic (Claude), or Google Gemini** keys
interchangeably — so the agent's core capabilities (terminal, test-running,
file editing) stay identical no matter which provider backs it.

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
frontend/ (React + Vite + Tailwind)
   │  chat UI · provider-key settings · agent transcript
   ▼
backend/  (FastAPI)
   /v1/chat/completions   single-turn, OpenAI-compatible
   /v1/agent              tool-using agent loop
   /v1/providers          set/inspect provider keys
   /v1/tools              list built-in agent tools
      │
      ├─ routing.py         model name → provider
      ├─ providers/*        per-provider request/response adapters
      ├─ agent.py           provider-agnostic tool loop
      └─ tools.py           run_shell · run_tests · read_file · write_file
```

The built-in tools run inside a sandboxed workspace directory (path traversal
outside it is blocked).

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
pytest                       # 68 unit tests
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
