export interface ProviderInfo {
  name: string;
  configured: boolean;
}

export interface ToolSpec {
  name: string;
  description: string;
  parameters: Record<string, unknown>;
}

export type TranscriptEvent =
  | { type: "tool_call"; name: string; arguments: Record<string, unknown> }
  | { type: "tool_result"; name: string; content: string }
  | { type: "message"; content: string }
  | {
      type: "delegation";
      subagent: string;
      task: string;
      result: string;
      transcript: TranscriptEvent[];
    };

export interface SubagentInfo {
  name: string;
  description: string;
  system_prompt: string;
  model: string | null;
  max_steps: number;
}

export interface McpServerInfo {
  name: string;
  command: string;
  args: string[];
  alive: boolean;
  tools: string[];
}

export interface AgentResponse {
  provider: string;
  model: string;
  final_message: { role: string; content: string | null };
  transcript: TranscriptEvent[];
}

export interface ChatTurn {
  id: string;
  role: "user" | "assistant";
  content: string;
  provider?: string;
  model?: string;
  transcript?: TranscriptEvent[];
  error?: boolean;
}
