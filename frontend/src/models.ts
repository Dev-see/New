// Suggested models per provider. The gateway routes by name/prefix, so any
// valid model id works; these are just convenient defaults for the picker.
export const MODELS_BY_PROVIDER: Record<string, string[]> = {
  openai: ["gpt-4o", "gpt-4o-mini", "o3-mini"],
  anthropic: ["claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022"],
  gemini: ["gemini-1.5-pro", "gemini-2.0-flash"],
};

export const PROVIDER_LABELS: Record<string, string> = {
  openai: "OpenAI",
  anthropic: "Anthropic",
  gemini: "Google Gemini",
};

export const PROVIDER_ACCENT: Record<string, string> = {
  openai: "#10a37f",
  anthropic: "#d97757",
  gemini: "#4285f4",
};
