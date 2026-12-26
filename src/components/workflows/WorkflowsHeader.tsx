"use client";

import React from "react";
import { Menu, Plus } from "lucide-react";

interface WorkflowsHeaderProps {
  onOpenMobileSidebar: () => void;
  onOpenCreateModal: () => void;
}

export function WorkflowsHeader({
  onOpenMobileSidebar,
  onOpenCreateModal,
}: WorkflowsHeaderProps) {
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
                Workflows
              </h1>
              <span className="rounded-md border border-[#1E3A5F] bg-[#102440] px-2 py-0.5 font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
                Illustrative Demo Data
              </span>
            </div>
            <p className="mt-0.5 text-xs sm:text-sm text-[#A9BBD1] truncate">
              Create, manage and monitor your automated workflows.
            </p>
          </div>
        </div>

        {/* Right: Primary Create Workflow Button */}
        <div className="shrink-0">
          <button
            type="button"
            onClick={onOpenCreateModal}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-4 py-2.5 text-xs sm:text-sm font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Create Workflow</span>
          </button>
        </div>
      </div>
    </header>
  );
}
