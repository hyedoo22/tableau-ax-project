"use client";

import { useState, useRef, useEffect, FormEvent } from "react";
import { sendChatMessage, FilterInstruction, ChatResponse } from "@/lib/api";

// ── Types ──────────────────────────────────────────────────────────────────

interface Message {
  id: number;
  role: "user" | "assistant";
  content: string;
  /** Metadata shown under assistant messages (intent, filter applied) */
  meta?: {
    intent: string;
    filter_instruction?: FilterInstruction;
  };
}

interface ChatPanelProps {
  /** Called when the AI returns a filter instruction so the parent can update TableauPanel */
  onFilterChange?: (filter: FilterInstruction | undefined) => void;
}

// ── Suggested questions shown when chat is empty ───────────────────────────

const SUGGESTIONS = [
  "서부 지역 매출을 보여줘",
  "기술 카테고리만 필터링해줘",
  "시간별 추세를 보고 싶어",
  "전체 매출 합계는?",
];

// ── Component ──────────────────────────────────────────────────────────────

/**
 * Right panel: AI chat interface.
 *
 * Sends user questions to POST /api/chat and displays:
 * - The natural language answer
 * - The detected intent (debug metadata)
 * - The filter instruction applied (if any)
 *
 * Future: replace mock backend with real LLM (OpenAI / Anthropic).
 */
export default function ChatPanel({ onFilterChange }: ChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);

  // Auto-scroll to the latest message
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = async (e: FormEvent, overrideQuestion?: string) => {
    e.preventDefault();
    const question = (overrideQuestion ?? input).trim();
    if (!question || loading) return;

    // Append user message immediately
    const userMsg: Message = {
      id: Date.now(),
      role: "user",
      content: question,
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      const res: ChatResponse = await sendChatMessage({ question });

      // Append AI response
      const assistantMsg: Message = {
        id: Date.now() + 1,
        role: "assistant",
        content: res.answer,
        meta: {
          intent: res.intent,
          filter_instruction: res.filter_instruction,
        },
      };
      setMessages((prev) => [...prev, assistantMsg]);

      // Notify parent so Tableau panel can update its filter display
      onFilterChange?.(res.filter_instruction);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          content:
            "오류가 발생했습니다. 백엔드 서버가 실행 중인지 확인해주세요. (http://localhost:8000/health)",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex h-full flex-col">
      {/* Panel header */}
      <div className="border-b border-gray-200 bg-gray-50 px-4 py-2">
        <h2 className="text-xs font-semibold uppercase tracking-wide text-gray-500">
          AI Chat
        </h2>
      </div>

      {/* Message list */}
      <div className="flex-1 overflow-y-auto px-4 py-4 space-y-3">
        {/* Empty state with suggestion chips */}
        {messages.length === 0 && (
          <div className="flex flex-col items-center gap-4 pt-8 text-center">
            <div className="text-4xl">🤖</div>
            <p className="text-sm text-gray-500">
              대시보드에 대해 자연어로 질문하세요.
            </p>
            <div className="flex flex-col gap-2 w-full">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={(e) => handleSubmit(e as unknown as FormEvent, s)}
                  className="rounded-lg border border-gray-200 bg-white px-3 py-2 text-left text-sm text-gray-600 hover:border-blue-300 hover:bg-blue-50 transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Chat messages */}
        {messages.map((msg) => (
          <div
            key={msg.id}
            className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
          >
            <div
              className={`max-w-[88%] rounded-2xl px-4 py-2.5 text-sm shadow-sm ${
                msg.role === "user"
                  ? "rounded-tr-sm bg-blue-600 text-white"
                  : "rounded-tl-sm bg-white border border-gray-200 text-gray-800"
              }`}
            >
              <p className="leading-relaxed">{msg.content}</p>

              {/* Debug metadata — only on assistant messages */}
              {msg.meta && (
                <div className="mt-2 border-t border-gray-100 pt-2 text-xs text-gray-400 space-y-0.5">
                  <div>
                    <span className="font-medium text-gray-500">Intent:</span>{" "}
                    {msg.meta.intent}
                  </div>
                  {msg.meta.filter_instruction && (
                    <div>
                      <span className="font-medium text-gray-500">Filter:</span>{" "}
                      {msg.meta.filter_instruction.field} ={" "}
                      {String(msg.meta.filter_instruction.value)}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}

        {/* Loading indicator */}
        {loading && (
          <div className="flex justify-start">
            <div className="rounded-2xl rounded-tl-sm border border-gray-200 bg-white px-4 py-2.5 text-sm text-gray-400 shadow-sm">
              <span className="inline-flex gap-1">
                <span className="animate-bounce">●</span>
                <span className="animate-bounce [animation-delay:0.1s]">●</span>
                <span className="animate-bounce [animation-delay:0.2s]">●</span>
              </span>
            </div>
          </div>
        )}

        {/* Scroll anchor */}
        <div ref={bottomRef} />
      </div>

      {/* Input form */}
      <form
        onSubmit={handleSubmit}
        className="flex gap-2 border-t border-gray-200 bg-white px-4 py-3"
      >
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="질문을 입력하세요... (예: 서부 지역 매출)"
          disabled={loading}
          className="flex-1 rounded-xl border border-gray-300 bg-gray-50 px-4 py-2 text-sm focus:border-blue-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-40"
        >
          전송
        </button>
      </form>
    </div>
  );
}
