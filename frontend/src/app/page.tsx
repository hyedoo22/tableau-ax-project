"use client";

import { useState } from "react";
import Header from "@/components/Header";
import TableauPanel from "@/components/TableauPanel";
import ChatPanel from "@/components/ChatPanel";
import { FilterInstruction } from "@/lib/api";

/**
 * Main page layout:
 *
 *  ┌─────────────────────────────────────────────┐
 *  │              Header (full width)             │
 *  ├──────────────────────────┬──────────────────┤
 *  │                          │                  │
 *  │   Tableau Dashboard      │   AI Chat Panel  │
 *  │   (left, 2/3 width)      │   (right, 1/3)   │
 *  │                          │                  │
 *  └──────────────────────────┴──────────────────┘
 *
 * State flows: ChatPanel → filterInstruction → TableauPanel
 * Future: TableauPanel will call Tableau Embedding API to apply the filter.
 */
export default function HomePage() {
  // Shared state: filter instruction from AI chat → applied to Tableau panel
  const [activeFilter, setActiveFilter] = useState<FilterInstruction | undefined>(undefined);

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-white">
      {/* Top bar */}
      <Header />

      {/* Main content area — fills remaining height */}
      <main className="flex flex-1 overflow-hidden">
        {/* Left: Tableau dashboard (flex-[2] = 66% width) */}
        <section className="flex-[2] overflow-hidden">
          <TableauPanel filterInstruction={activeFilter} />
        </section>

        {/* Right: AI chat panel (flex-[1] = 33% width) */}
        <section className="flex-[1] overflow-hidden border-l border-gray-200">
          <ChatPanel onFilterChange={setActiveFilter} />
        </section>
      </main>
    </div>
  );
}
