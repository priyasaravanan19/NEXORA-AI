"use client";

import React from "react";
import {
  Search,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import {
  WorkflowAnalyticsRow,
  formatDuration,
} from "@/data/analyticsData";

export type AnalyticsSortKey =
  | "executions-desc"
  | "executions-asc"
  | "success-desc"
  | "duration-desc"
  | "failures-desc";

interface WorkflowAnalyticsTableProps {
  workflows: WorkflowAnalyticsRow[];
  allWorkflowNames: string[];
  totalFilteredCount: number;
  currentPage: number;
  totalPages: number;
  pageSize: number;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  workflowFilter: string;
  onWorkflowFilterChange: (val: string) => void;
  sortKey: AnalyticsSortKey;
  onSortChange: (val: AnalyticsSortKey) => void;
  onPageChange: (page: number) => void;
  onResetFilters: () => void;
}

export function WorkflowAnalyticsTable({
  workflows,
  allWorkflowNames,
  totalFilteredCount,
  currentPage,
  totalPages,
  pageSize,
  searchQuery,
  onSearchChange,
  workflowFilter,
  onWorkflowFilterChange,
  sortKey,
  onSortChange,
  onPageChange,
  onResetFilters,
}: WorkflowAnalyticsTableProps) {
  const startItem =
    totalFilteredCount === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const endItem = Math.min(currentPage * pageSize, totalFilteredCount);

  return (
    <section
      aria-label="Workflow Analytics"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden glow-blue-soft"
    >
      {/* Header & Controls */}
      <div className="p-5 border-b border-[#1E3A5F]/85 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[#F8FAFC]">
              Workflow Analytics
            </h2>
            <p className="text-xs text-[#A9BBD1] mt-0.5">
              Detailed breakdown of execution volume, success rate, latency,
              failures, and human reviews.
            </p>
          </div>
          <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
            {totalFilteredCount}{" "}
            {totalFilteredCount === 1 ? "Workflow" : "Workflows"}
          </span>
        </div>

        <div className="flex flex-col lg:flex-row lg:items-center gap-2.5">
          <div className="relative flex-1 min-w-0">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search workflow analytics..."
              aria-label="Search workflow analytics"
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426]/90 pl-10 pr-4 py-2 text-xs sm:text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/60 focus:border-[#3B82F6] focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <select
              value={workflowFilter}
              onChange={(e) => onWorkflowFilterChange(e.target.value)}
              aria-label="Filter by workflow name"
              className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3 py-2 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
            >
              <option value="All">All Workflows</option>
              {allWorkflowNames.map((name) => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>

            <div className="relative flex items-center">
              <ArrowUpDown className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
              <select
                value={sortKey}
                onChange={(e) =>
                  onSortChange(e.target.value as AnalyticsSortKey)
                }
                aria-label="Sort workflow analytics"
                className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-6 py-2 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
              >
                <option value="executions-desc">Most Executions</option>
                <option value="executions-asc">Least Executions</option>
                <option value="success-desc">Highest Success Rate</option>
                <option value="duration-desc">Longest Duration</option>
                <option value="failures-desc">Most Failures</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Table */}
      {workflows.length === 0 ? (
        <div className="px-6 py-12 text-center">
          <p className="text-sm font-semibold text-[#F8FAFC]">
            No workflow records match your filter
          </p>
          <button
            type="button"
            onClick={onResetFilters}
            className="mt-4 inline-flex items-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] px-4 py-2 text-xs font-medium text-[#60A5FA] cursor-pointer"
          >
            Reset Filters
          </button>
        </div>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/65">
                  <th className="py-3.5 px-5 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Workflow Name
                  </th>
                  <th className="py-3.5 px-4 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Total Executions
                  </th>
                  <th className="py-3.5 px-4 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Success Rate
                  </th>
                  <th className="py-3.5 px-4 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Average Duration
                  </th>
                  <th className="py-3.5 px-4 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Failure Count
                  </th>
                  <th className="py-3.5 px-4 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Human Review Count
                  </th>
                  <th className="py-3.5 px-5 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Last Executed
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E3A5F]/65">
                {workflows.map((wf) => {
                  const successRate =
                    wf.totalExecutions > 0
                      ? ((wf.successCount / wf.totalExecutions) * 100).toFixed(
                          1
                        )
                      : "0.0";

                  return (
                    <tr
                      key={wf.id}
                      className="hover:bg-[#142B49]/70 transition-colors"
                    >
                      <td className="py-3.5 px-5">
                        <span className="text-xs sm:text-sm font-semibold text-[#F8FAFC] whitespace-nowrap">
                          {wf.workflowName}
                        </span>
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono text-xs text-[#F8FAFC]">
                        {wf.totalExecutions.toLocaleString("en-US")}
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono text-xs text-[#60A5FA]">
                        {successRate}%
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono text-xs text-[#A9BBD1]">
                        {formatDuration(wf.avgDurationSeconds)}
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono text-xs text-[#93C5FD]">
                        {wf.failureCount}
                      </td>
                      <td className="py-3.5 px-4 text-right font-mono text-xs text-[#A9BBD1]">
                        {wf.humanReviewCount}
                      </td>
                      <td className="py-3.5 px-5 text-right font-mono text-xs text-[#A9BBD1] whitespace-nowrap">
                        {wf.lastExecuted}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div className="px-5 py-3.5 border-t border-[#1E3A5F]/80 bg-[#0B1B32]/55 flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-[#A9BBD1]">
              Showing{" "}
              <span className="font-mono text-[#F8FAFC]">
                {startItem}–{endItem}
              </span>{" "}
              of{" "}
              <span className="font-mono text-[#F8FAFC]">
                {totalFilteredCount}
              </span>{" "}
              workflows
            </p>

            <div className="flex items-center gap-1.5">
              <button
                type="button"
                onClick={() => onPageChange(currentPage - 1)}
                disabled={currentPage <= 1}
                className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-2.5 py-1.5 text-xs font-medium text-[#A9BBD1] hover:text-[#F8FAFC] disabled:opacity-40 disabled:pointer-events-none transition-colors cursor-pointer"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                Prev
              </button>

              {Array.from({ length: totalPages }, (_, i) => i + 1).map(
                (num) => (
                  <button
                    key={num}
                    type="button"
                    onClick={() => onPageChange(num)}
                    className={`h-8 min-w-8 rounded-lg border px-2 font-mono text-xs font-medium transition-colors cursor-pointer ${
                      num === currentPage
                        ? "border-[#3B82F6] bg-[#142B49] text-[#F8FAFC]"
                        : "border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:bg-[#142B49]"
                    }`}
                  >
                    {num}
                  </button>
                )
              )}

              <button
                type="button"
                onClick={() => onPageChange(currentPage + 1)}
                disabled={currentPage >= totalPages}
                className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-2.5 py-1.5 text-xs font-medium text-[#A9BBD1] hover:text-[#F8FAFC] disabled:opacity-40 disabled:pointer-events-none transition-colors cursor-pointer"
              >
                Next
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
