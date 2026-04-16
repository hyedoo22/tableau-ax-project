"use client";

interface Props {
  suggestions: string[];
  onSelect:    (text: string) => void;
  disabled?:   boolean;
}

/**
 * Clickable prompt suggestion chips.
 * Shown in the empty state and after each AI response.
 */
export default function SuggestedChips({ suggestions, onSelect, disabled }: Props) {
  if (!suggestions.length) return null;
  return (
    <div className="flex flex-wrap gap-2">
      {suggestions.map(s => (
        <button
          key={s}
          onClick={() => onSelect(s)}
          disabled={disabled}
          className={[
            "rounded-full border px-3 py-1.5 text-xs text-left transition-colors",
            disabled
              ? "border-slate-200 text-slate-300 cursor-not-allowed"
              : "border-slate-300 text-slate-600 hover:border-blue-400 hover:bg-blue-50 hover:text-blue-700",
          ].join(" ")}
        >
          {s}
        </button>
      ))}
    </div>
  );
}
