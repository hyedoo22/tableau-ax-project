/**
 * API client for the FastAPI backend.
 * All backend communication is centralized here so that
 * swapping the base URL or adding auth headers only needs to happen in one place.
 */

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

// ── Request / Response types (mirror backend Pydantic models) ──────────────

export interface ChatRequest {
  question: string;
  session_id?: string;
}

export interface FilterInstruction {
  field: string;
  value: string | number;
  /** "filter" | "highlight" | "change_view" */
  action: string;
}

export interface ChatResponse {
  intent: string;
  filter_instruction?: FilterInstruction;
  answer: string;
  session_id?: string;
}

// ── API calls ──────────────────────────────────────────────────────────────

/**
 * Send a natural language question to the backend.
 * Returns intent, optional filter instruction, and a natural language answer.
 *
 * Future: this will also receive LLM-generated SQL or Tableau filter instructions.
 */
export async function sendChatMessage(
  request: ChatRequest
): Promise<ChatResponse> {
  const res = await fetch(`${API_BASE_URL}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });

  if (!res.ok) {
    throw new Error(`Backend error: ${res.status} ${res.statusText}`);
  }

  return res.json() as Promise<ChatResponse>;
}

/**
 * Health check — useful for verifying backend connectivity on startup.
 */
export async function checkHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API_BASE_URL}/health`);
  return res.json();
}
