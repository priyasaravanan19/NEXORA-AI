"use client";

import React from "react";
import { Search, SlidersHorizontal } from "lucide-react";
import { AgentSimStatus } from "@/data/aiAgentsData";

export type AgentStatusFilter = "All" | AgentSimStatus;

interface AgentFiltersBarProps {
  searchQuery: string;
  onSearchChange: (value: string) => void;
  statusFilter: AgentStatusFilter;
  onStatusChange: (value: AgentStatusFilter) => void;
  visibleCount: number;
  totalCount: number;
}

export function AgentFiltersBar({
  searchQuery,
  onSearchChange,
  statusFilter,
  onStatusChange,
  visibleCount,
  totalCount,
}: AgentFiltersBarProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
      {/* Search Agents by Name */}
      <div className="relative flex-1 min-w-0">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search agents by name or responsibility..."
          aria-label="Search agents by name"
          className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426]/90 pl-10 pr-4 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/60 focus:border-[#3B82F6] focus:outline-none transition-colors"
        />
      </div>

      <div className="flex items-center gap-3 shrink-0">
        <div className="relative flex items-center">
          <SlidersHorizontal className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
          <select
            value={statusFilter}
            onChange={(e) =>
              onStatusChange(e.target.value as AgentStatusFilter)
            }
            aria-label="Filter agents by status"
            className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-7 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
          >
            <option value="All">All Statuses</option>
            <option value="Active">Active</option>
            <option value="Idle">Idle</option>
            <option value="Attention Required">Attention Required</option>
          </select>
        </div>

        <span className="hidden md:inline-block font-mono text-[11px] text-[#A9BBD1] rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-2">
          Showing {visibleCount}/{totalCount}
        </span>
      </div>
    </div>
  );
}
