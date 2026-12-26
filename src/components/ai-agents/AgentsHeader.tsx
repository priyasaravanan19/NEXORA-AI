"use client";

import React from "react";
import { Menu } from "lucide-react";

interface AgentsHeaderProps {
  onOpenMobileSidebar: () => void;
}

export function AgentsHeader({ onOpenMobileSidebar }: AgentsHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-[#1E3A5F]/85 bg-[#071426]/90 backdrop-blur-xl">
      <div className="px-5 sm:px-7 py-4 flex items-center justify-between gap-4">
        {/* Left: Mobile Trigger + Title & Subtitle */}
        <div className="flex items-center gap-3.5 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileSidebar}
            className="lg:hidden flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/60 transition-colors cursor-pointer"
            aria-label="Open navigation sidebar"
          >
            <Menu className="w-4 h-4" />
          </button>

          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#F8FAFC]">
                AI Agents
              </h1>
              <span className="rounded-md border border-[#1E3A5F] bg-[#102440] px-2 py-0.5 font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
                Simulated Demo Status
              </span>
            </div>
            <p className="mt-0.5 text-xs sm:text-sm text-[#A9BBD1] truncate">
              Monitor and manage the intelligent agents powering your workflows.
            </p>
          </div>
        </div>

        {/* Right: AI System Overview Indicator */}
        <div className="shrink-0">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#3B82F6]/45 bg-[#102440] px-3.5 py-1.5 shadow-[0_0_20px_rgba(59,130,246,0.14)]">
            <span className="h-2 w-2 rounded-full bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]" />
            <span className="font-mono text-[11px] font-medium text-[#93C5FD]">
              AI System Overview
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
