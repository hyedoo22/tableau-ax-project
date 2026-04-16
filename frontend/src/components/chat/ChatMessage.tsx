"use client";

import type { ChatMessage as ChatMessageType } from "@/types";

interface Props {
  message: ChatMessageType;
}

/**
 * Renders a single chat bubble.
 * User messages: right-aligned blue.
 * Assistant messages: left-aligned white with grounding metadata.
 *
 * Markdown-lite: **bold** is handled via a simple regex replace.
 */
export default function ChatMessage({ message }: Props) {
  const isUser = message.role === "user";

  // Minimal **bold** rendering without a markdown library
  const rendered = message.content.replace(
    /\*\*(.+?)\*\*/g,
    "<strong>$1</strong>"
  );

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={[
          "max-w-[88%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed shadow-sm",
          isUser
            ? "rounded-tr-sm bg-blue-600 text-white"
            : "rounded-tl-sm border border-slate-200 bg-white text-slate-800",
        ].join(" ")}
      >
        {/* Message body */}
        <p
          className="whitespace-pre-line"
          dangerouslySetInnerHTML={{ __html: rendered }}
        />

        {/* Grounding metadata — assistant only */}
        {!isUser && message.groundedOn && message.groundedOn.length > 0 && (
          <div className="mt-2 flex flex-wrap gap-1 border-t border-slate-100 pt-2">
            {message.groundedOn.map(field => (
              <span
                key={field}
                className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-500"
              >
                {field}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
