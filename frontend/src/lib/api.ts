/**
 * Backend API client.
 * All fetch calls are centralized here — swap base URL or add auth headers once.
 */

import type {
  KpisResponse,
  DashboardContextResponse,
  AiContext,
  ChatRequest,
  ChatResponse,
} from "@/types";

export type ChatContextRequest = {
  selected_kpi?:   string;
  active_filters?: { field: string; value: string }[];
  platform?:       string;
};

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

// ── Endpoints ─────────────────────────────────────────────────────────────

export const api = {
  health: () =>
    request<{ status: string }>("/health"),

  kpis: (platform = "all") =>
    request<KpisResponse>(`/api/kpis?platform=${encodeURIComponent(platform)}`),

  dashboardContext: (platform = "all", period = "last_90d") =>
    request<DashboardContextResponse>(
      `/api/dashboard-context?platform=${platform}&period=${period}`
    ),

  /** Assemble and return structured AI context from the backend. */
  chatContext: (body: ChatContextRequest) =>
    request<AiContext>("/api/chat/context", {
      method: "POST",
      body:   JSON.stringify(body),
    }),

  /** Send a question + optional context → get AI answer. */
  chat: (body: ChatRequest) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body:   JSON.stringify(body),
    }),
};
