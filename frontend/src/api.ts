import type { AgentResponse, McpServerInfo, ProviderInfo, SubagentInfo, ToolSpec } from "./types";

// In dev, Vite proxies these paths to the backend (see vite.config.ts).
// Override with VITE_GATEWAY_URL to point at a remote gateway.
const BASE = import.meta.env.VITE_GATEWAY_URL ?? "";

async function jsonOrThrow<T>(resp: Response): Promise<T> {
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const body = await resp.json();
      detail = body.detail ?? detail;
    } catch {
      /* ignore non-JSON error bodies */
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export async function getProviders(): Promise<ProviderInfo[]> {
  const resp = await fetch(`${BASE}/v1/providers`);
  const data = await jsonOrThrow<{ providers: ProviderInfo[] }>(resp);
  return data.providers;
}

export async function setProviderKey(provider: string, apiKey: string): Promise<void> {
  const resp = await fetch(`${BASE}/v1/providers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider, api_key: apiKey }),
  });
  await jsonOrThrow(resp);
}

export async function getTools(): Promise<ToolSpec[]> {
  const resp = await fetch(`${BASE}/v1/tools`);
  const data = await jsonOrThrow<{ tools: ToolSpec[] }>(resp);
  return data.tools;
}

export async function runAgent(
  model: string,
  messages: { role: string; content: string }[],
  maxSteps = 8,
  useSubagents = false,
): Promise<AgentResponse> {
  const resp = await fetch(`${BASE}/v1/agent`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ model, messages, max_steps: maxSteps, use_subagents: useSubagents }),
  });
  return jsonOrThrow<AgentResponse>(resp);
}

export async function getSubagents(): Promise<SubagentInfo[]> {
  const resp = await fetch(`${BASE}/v1/subagents`);
  const data = await jsonOrThrow<{ subagents: SubagentInfo[] }>(resp);
  return data.subagents;
}

export async function getMcpServers(): Promise<McpServerInfo[]> {
  const resp = await fetch(`${BASE}/v1/mcp/servers`);
  const data = await jsonOrThrow<{ servers: McpServerInfo[] }>(resp);
  return data.servers;
}

export async function addMcpServer(
  name: string,
  command: string,
  args: string[],
): Promise<string[]> {
  const resp = await fetch(`${BASE}/v1/mcp/servers`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, command, args }),
  });
  const data = await jsonOrThrow<{ tools: string[] }>(resp);
  return data.tools;
}

export async function removeMcpServer(name: string): Promise<void> {
  const resp = await fetch(`${BASE}/v1/mcp/servers/${encodeURIComponent(name)}`, {
    method: "DELETE",
  });
  await jsonOrThrow(resp);
}
