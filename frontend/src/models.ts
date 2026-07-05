// Suggested models per provider. The gateway routes by name/prefix, so any
// valid model id works; these are just convenient defaults for the picker.
// Providers other than OpenAI/Anthropic/Gemini require an explicit prefix
// (e.g. "groq/llama-3.3-70b-versatile"), which is baked into the ids below.
export const MODELS_BY_PROVIDER: Record<string, string[]> = {
  openai: ["gpt-4o", "gpt-4o-mini", "o3-mini"],
  anthropic: ["claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022"],
  gemini: ["gemini-1.5-pro", "gemini-2.0-flash"],
  groq: ["groq/llama-3.3-70b-versatile", "groq/llama-3.1-8b-instant"],
  mistral: ["mistral/mistral-large-latest", "mistral/mistral-small-latest"],
  deepseek: ["deepseek/deepseek-chat", "deepseek/deepseek-reasoner"],
  openrouter: ["openrouter/openai/gpt-4o", "openrouter/anthropic/claude-3.5-sonnet"],
  xai: ["xai/grok-2-latest"],
  ollama: ["ollama/llama3.2", "ollama/qwen2.5"],
};

export const PROVIDER_LABELS: Record<string, string> = {
  openai: "OpenAI",
  anthropic: "Anthropic",
  gemini: "Google Gemini",
  groq: "Groq",
  mistral: "Mistral",
  deepseek: "DeepSeek",
  openrouter: "OpenRouter",
  xai: "xAI (Grok)",
  ollama: "Ollama (local)",
};

export const PROVIDER_ACCENT: Record<string, string> = {
  openai: "#10a37f",
  anthropic: "#d97757",
  gemini: "#4285f4",
  groq: "#f55036",
  mistral: "#fa5310",
  deepseek: "#4d6bfe",
  openrouter: "#8b5cf6",
  xai: "#e5e7eb",
  ollama: "#22c55e",
};

// Providers that don't require an API key (local runtimes).
export const KEYLESS_PROVIDERS = new Set(["ollama"]);

// Mirror of the backend routing: infer the provider from a model id.
export function providerForModel(model: string): string {
  const m = model.trim().toLowerCase();
  if (m.includes("/")) {
    const prefix = m.split("/", 1)[0];
    if (prefix in PROVIDER_LABELS) return prefix;
  }
  if (m.startsWith("claude")) return "anthropic";
  if (m.startsWith("gemini")) return "gemini";
  return "openai";
}
