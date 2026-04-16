"use client";

import { useState, useRef, useEffect, FormEvent } from "react";
import { api } from "@/lib/api";
import type { AiContext, ChatMessage, DashboardFilter } from "@/types";
import ChatMessageComponent from "./ChatMessage";
import SuggestedChips from "./SuggestedChips";

// ── Context-aware chips by selected KPI ───────────────────────────────────────

const DEFAULT_CHIPS = [
  "Give me a GEO performance summary",
  "What is the brand mention rate?",
  "Are there any anomalies or alerts?",
  "How does our competitive gap look?",
  "What actions should I take?",
];

const KPI_CHIPS: Record<string, string[]> = {
  brand_mention_rate: [
    "Why is our brand mention rate at this level?",
    "Which platform drives the most brand mentions?",
    "What content would improve our brand mention rate?",
    "How does our rate compare to competitors?",
  ],
  top_mention_rate: [
    "What determines top mention position?",
    "How do we improve our top mention rate?",
    "Which topics get us top placement in AI responses?",
    "What's the trend in top mention rate over time?",
  ],
  citation_share: [
    "Which domains are citing us most?",
    "How can we increase our citation share?",
    "Are competitor domains outperforming ours in citations?",
    "What content earns the most citations in AI responses?",
  ],
  accuracy_score: [
    "What accuracy issues are we seeing?",
    "Which platform shows the most inaccurate brand info?",
    "How do we improve AI accuracy about our brand?",
    "What are the most common accuracy failures?",
  ],
  competitive_gap: [
    "Who is outpacing us in AI mentions?",
    "How do we close the competitive gap?",
    "Which topics show the worst competitive gap?",
    "What is our competitive gap trend over time?",
  ],
};

function getChipsForKpi(kpiId?: string): string[] {
  if (kpiId && KPI_CHIPS[kpiId]) return KPI_CHIPS[kpiId];
  return DEFAULT_CHIPS;
}

// ── Context strip ─────────────────────────────────────────────────────────────

interface ContextStripProps {
  selectedKpi?:   string;
  activeFilters:  DashboardFilter[];
  platform:       string;
}

function ContextStrip({ selectedKpi, activeFilters, platform }: ContextStripProps) {
  const parts: string[] = [];
  if (platform && platform !== "all") parts.push(platform);
  if (selectedKpi) parts.push(selectedKpi.replace(/_/g, " "));
  if (activeFilters.length > 0) parts.push(`${activeFilters.length} filter${activeFilters.length !== 1 ? "s" : ""} active`);

  if (parts.length === 0) return null;

  return (
    <div className="flex flex-wrap items-center gap-1.5 border-b border-slate-100 bg-slate-50 px-4 py-1.5">
      <span className="text-xs text-slate-400">Context:</span>
      {parts.map(p => (
        <span
          key={p}
          className="rounded bg-blue-100 px-1.5 py-0.5 text-xs font-medium text-blue-700"
        >
          {p}
        </span>
      ))}
    </div>
  );
}

// ── Props ─────────────────────────────────────────────────────────────────────

interface Props {
  selectedKpi?:   string;
  activeFilters?: DashboardFilter[];
  platform?:      string;
}

/**
 * Right panel: AI chat assistant.
 *
 * Context is assembled fresh before every question:
 *   POST /api/chat/context → AiContext (KPI snapshot + active filters + anomalies)
 *   POST /api/chat         → ChatResponse
 *
 * Chips adapt to whichever KPI card is selected so follow-up questions
 * stay relevant to what the user is looking at.
 */
export default function ChatPanel({
  selectedKpi,
  activeFilters = [],
  platform = "all",
}: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input,    setInput]    = useState("");
  const [loading,  setLoading]  = useState(false);
  const [chips,    setChips]    = useState<string[]>(() => getChipsForKpi(selectedKpi));
  const bottomRef = useRef<HTMLDivElement>(null);

  // Update chips when KPI selection changes (only when no conversation yet)
  useEffect(() => {
    if (messages.length === 0) {
      setChips(getChipsForKpi(selectedKpi));
    }
  }, [selectedKpi, messages.length]);

  // Scroll to latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const submit = async (question: string) => {
    if (!question.trim() || loading) return;

    const userMsg: ChatMessage = { id: Date.now(), role: "user", content: question };
    setMessages(prev => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      // 1. Assemble grounded context from current KPI + filter state
      let context: AiContext | undefined;
      try {
        context = await api.chatContext({
          selected_kpi:   selectedKpi,
          active_filters: activeFilters,
          platform,
        });
      } catch {
        context = undefined;
      }

      // 2. Get AI answer
      const res = await api.chat({ question, context });

      const assistantMsg: ChatMessage = {
        id:         Date.now() + 1,
        role:       "assistant",
        content:    res.answer,
        groundedOn: res.grounded_on,
      };
      setMessages(prev => [...prev, assistantMsg]);

      // Follow-ups: prefer backend suggestions, else stay on KPI-specific chips
      setChips(
        res.suggested_follow_ups.length
          ? res.suggested_follow_ups
          : getChipsForKpi(selectedKpi)
      );
    } catch {
      setMessages(prev => [
        ...prev,
        {
          id:      Date.now() + 1,
          role:    "assistant" as const,
          content: "Could not reach the backend. Is FastAPI running on port 8000?",
          isError: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    submit(input);
  };

  const hasError = messages.at(-1)?.isError;

  return (
    <div className="flex h-full flex-col bg-white">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-2.5">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-400">
          AI Assistant
        </h2>
        {messages.length > 0 && (
          <button
            onClick={() => {
              setMessages([]);
              setChips(getChipsForKpi(selectedKpi));
            }}
            className="text-xs text-slate-400 hover:text-slate-600 transition-colors"
          >
            Clear
          </button>
        )}
      </div>

      {/* Context strip — shows what data is in scope */}
      <ContextStrip
        selectedKpi={selectedKpi}
        activeFilters={activeFilters}
        platform={platform}
      />

      {/* Message list */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {/* Empty state */}
        {messages.length === 0 && (
          <div className="flex flex-col gap-4 pt-2">
            <p className="text-sm text-slate-400 text-center">
              {selectedKpi
                ? `Ask about ${selectedKpi.replace(/_/g, " ")}, or choose a question below.`
                : "Ask anything about your GEO performance."}
            </p>
            <SuggestedChips suggestions={chips} onSelect={submit} disabled={loading} />
          </div>
        )}

        {/* Messages */}
        {messages.map(msg => (
          <ChatMessageComponent key={msg.id} message={msg} />
        ))}

        {/* Loading bubble */}
        {loading && (
          <div className="flex justify-start">
            <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white px-4 py-3">
              <span className="flex gap-1">
                {[0, 1, 2].map(i => (
                  <span
                    key={i}
                    className="inline-block h-1.5 w-1.5 animate-bounce rounded-full bg-slate-400"
                    style={{ animationDelay: `${i * 100}ms` }}
                  />
                ))}
              </span>
            </div>
          </div>
        )}

        {/* Follow-up chips after last message */}
        {messages.length > 0 && !loading && !hasError && (
          <div className="pt-2">
            <SuggestedChips suggestions={chips} onSelect={submit} disabled={loading} />
          </div>
        )}

        {/* Retry chip on error */}
        {hasError && !loading && (
          <div className="pt-2">
            <SuggestedChips
              suggestions={["Retry last question"]}
              onSelect={() => {
                const lastUser = [...messages].reverse().find(m => m.role === "user");
                if (lastUser) submit(lastUser.content);
              }}
              disabled={loading}
            />
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input form */}
      <form
        onSubmit={handleSubmit}
        className="flex gap-2 border-t border-slate-200 bg-white px-4 py-3"
      >
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Ask about KPIs, trends, competitors…"
          disabled={loading}
          className="flex-1 rounded-xl border border-slate-300 bg-slate-50 px-4 py-2 text-sm placeholder-slate-400 focus:border-blue-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Send
        </button>
      </form>
    </div>
  );
}
