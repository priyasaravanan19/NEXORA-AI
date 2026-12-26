"use client";

import React from "react";
import { Search, SlidersHorizontal, ArrowUpDown } from "lucide-react";
import { WorkflowItemStatus } from "@/data/workflowsData";

export type StatusFilterValue = "All" | WorkflowItemStatus;
export type SortOrderValue = "latest" | "oldest";

interface WorkflowFiltersBarProps {
  searchQuery: string;
  onSearchChange: (val: string) => void;
  statusFilter: StatusFilterValue;
  onStatusChange: (val: StatusFilterValue) => void;
  categoryFilter: string;
  onCategoryChange: (val: string) => void;
  categories: string[];
  sortOrder: SortOrderValue;
  onSortChange: (val: SortOrderValue) => void;
}

export function WorkflowFiltersBar({
  searchQuery,
  onSearchChange,
  statusFilter,
  onStatusChange,
  categoryFilter,
  onCategoryChange,
  categories,
  sortOrder,
  onSortChange,
}: WorkflowFiltersBarProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-col lg:flex-row lg:items-center gap-3">
      {/* Search Workflow Input */}
      <div className="relative flex-1 min-w-0">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search workflows by name or category..."
          aria-label="Search workflows"
          className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426]/90 pl-10 pr-4 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/60 focus:border-[#3B82F6] focus:outline-none transition-colors"
        />
      </div>

      {/* Filters & Sort Controls */}
      <div className="flex flex-wrap items-center gap-2.5 shrink-0">
        <div className="relative flex items-center">
          <SlidersHorizontal className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
          <select
            value={statusFilter}
            onChange={(e) =>
              onStatusChange(e.target.value as StatusFilterValue)
            }
            aria-label="Filter by status"
            className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-7 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
          >
            <option value="All">All Statuses</option>
            <option value="Running">Running</option>
            <option value="Completed">Completed</option>
            <option value="Paused">Paused</option>
            <option value="Failed">Failed</option>
          </select>
        </div>

        <select
          value={categoryFilter}
          onChange={(e) => onCategoryChange(e.target.value)}
          aria-label="Filter by category"
          className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
        >
          <option value="All">All Categories</option>
          {categories.map((cat) => (
            <option key={cat} value={cat}>
              {cat}
            </option>
          ))}
        </select>

        <div className="relative flex items-center">
          <ArrowUpDown className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
          <select
            value={sortOrder}
            onChange={(e) => onSortChange(e.target.value as SortOrderValue)}
            aria-label="Sort workflows"
            className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-7 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
          >
            <option value="latest">Latest First</option>
            <option value="oldest">Oldest First</option>
          </select>
        </div>
      </div>
    </div>
  );
}
