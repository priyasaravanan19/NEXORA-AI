"use client";

import React from "react";
import {
  Search,
  SlidersHorizontal,
  ArrowUpDown,
  Eye,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import {
  RISK_CATEGORIES,
  RiskAssessmentRecord,
  RiskCategory,
  RiskPriority,
} from "@/data/riskDecisionsData";

export type RiskPriorityFilter = "All" | RiskPriority;
export type RiskCategoryFilter = "All" | RiskCategory;
export type RiskSortOption =
  | "score-desc"
  | "score-asc"
  | "date-desc"
  | "date-asc";

interface RiskAssessmentsTableProps {
  records: RiskAssessmentRecord[];
  totalFilteredCount: number;
  currentPage: number;
  totalPages: number;
  pageSize: number;
  searchQuery: string;
  onSearchChange: (val: string) => void;
  priorityFilter: RiskPriorityFilter;
  onPriorityChange: (val: RiskPriorityFilter) => void;
  categoryFilter: RiskCategoryFilter;
  onCategoryChange: (val: RiskCategoryFilter) => void;
  sortOption: RiskSortOption;
  onSortChange: (val: RiskSortOption) => void;
  onPageChange: (page: number) => void;
  onViewDetails: (record: RiskAssessmentRecord) => void;
  onResetFilters: () => void;
}

const PRIORITY_STYLES: Record<RiskPriority, { badge: string; dot: string }> = {
  Critical: {
    badge: "border-[#93C5FD]/75 bg-[#1D4ED8]/35 text-[#F8FAFC]",
    dot: "bg-[#DBEAFE] ring-2 ring-[#60A5FA]/50",
  },
  High: {
    badge: "border-[#60A5FA]/60 bg-[#142B49] text-[#93C5FD]",
    dot: "bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]",
  },
  Medium: {
    badge: "border-[#3B82F6]/45 bg-[#133058] text-[#60A5FA]",
    dot: "bg-[#3B82F6]",
  },
  Low: {
    badge: "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]",
    dot: "bg-[#A9BBD1]/60",
  },
};

export function RiskAssessmentsTable({
  records,
  totalFilteredCount,
  currentPage,
  totalPages,
  pageSize,
  searchQuery,
  onSearchChange,
  priorityFilter,
  onPriorityChange,
  categoryFilter,
  onCategoryChange,
  sortOption,
  onSortChange,
  onPageChange,
  onViewDetails,
  onResetFilters,
}: RiskAssessmentsTableProps) {
  const startItem =
    totalFilteredCount === 0 ? 0 : (currentPage - 1) * pageSize + 1;
  const endItem = Math.min(currentPage * pageSize, totalFilteredCount);

  return (
    <section
      aria-label="Recent Risk Assessments"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden glow-blue-soft"
    >
      {/* Header + Filter Controls */}
      <div className="p-5 border-b border-[#1E3A5F]/85 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[#F8FAFC]">
              Recent Risk Assessments
            </h2>
            <p className="text-xs text-[#A9BBD1] mt-0.5">
              Inspect evidence-backed risk flags detected across automated
              workflows.
            </p>
          </div>
          <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
            {totalFilteredCount}{" "}
            {totalFilteredCount === 1 ? "Record" : "Records"}
          </span>
        </div>

        <div className="flex flex-col lg:flex-row lg:items-center gap-2.5">
          <div className="relative flex-1 min-w-0">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search by Risk ID, workflow, or detected issue..."
              aria-label="Search risk assessments"
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426]/90 pl-10 pr-4 py-2 text-xs sm:text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/60 focus:border-[#3B82F6] focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <div className="relative flex items-center">
              <SlidersHorizontal className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
              <select
                value={priorityFilter}
                onChange={(e) =>
                  onPriorityChange(e.target.value as RiskPriorityFilter)
                }
                aria-label="Filter by priority"
                className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-6 py-2 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
              >
                <option value="All">All Priorities</option>
                <option value="Critical">Critical</option>
                <option value="High">High</option>
                <option value="Medium">Medium</option>
                <option value="Low">Low</option>
              </select>
            </div>

            <select
              value={categoryFilter}
              onChange={(e) =>
                onCategoryChange(e.target.value as RiskCategoryFilter)
              }
              aria-label="Filter by risk category"
              className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3 py-2 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
            >
              <option value="All">All Categories</option>
              {RISK_CATEGORIES.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>

            <div className="relative flex items-center">
              <ArrowUpDown className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
              <select
                value={sortOption}
                onChange={(e) =>
                  onSortChange(e.target.value as RiskSortOption)
                }
                aria-label="Sort risk assessments"
                className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-6 py-2 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
              >
                <option value="date-desc">Newest Date</option>
                <option value="date-asc">Oldest Date</option>
                <option value="score-desc">Highest Score</option>
                <option value="score-asc">Lowest Score</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      {/* Table */}
      {records.length === 0 ? (
        <div className="px-6 py-14 text-center">
          <p className="text-sm font-semibold text-[#F8FAFC]">
            No risk assessments match the selected filters
          </p>
          <p className="mt-1.5 text-xs text-[#A9BBD1]">
            Try clearing search keywords or switching priority, category, or
            date range.
          </p>
          <button
            type="button"
            onClick={onResetFilters}
            className="mt-4 inline-flex items-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-4 py-2 text-xs font-medium text-[#60A5FA] transition-colors cursor-pointer"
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
                    Risk ID
                  </th>
                  <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Workflow
                  </th>
                  <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Risk Category
                  </th>
                  <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Risk Score
                  </th>
                  <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Priority
                  </th>
                  <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Detected Issue
                  </th>
                  <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Date
                  </th>
                  <th className="py-3.5 px-5 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                    Action
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#1E3A5F]/65">
                {records.map((rec) => {
                  const pStyle = PRIORITY_STYLES[rec.priority];
                  return (
                    <tr
                      key={rec.id}
                      onClick={() => onViewDetails(rec)}
                      className="group hover:bg-[#142B49]/75 transition-colors cursor-pointer"
                    >
                      <td className="py-3.5 px-5">
                        <span className="font-mono text-xs font-semibold text-[#60A5FA] whitespace-nowrap">
                          {rec.id}
                        </span>
                      </td>

                      <td className="py-3.5 px-4">
                        <span className="text-xs sm:text-sm font-medium text-[#F8FAFC] whitespace-nowrap">
                          {rec.workflow}
                        </span>
                      </td>

                      <td className="py-3.5 px-4">
                        <span className="inline-block rounded-lg border border-[#1E3A5F] bg-[#0B1B32]/85 px-2.5 py-1 text-xs text-[#A9BBD1] whitespace-nowrap">
                          {rec.category}
                        </span>
                      </td>

                      <td className="py-3.5 px-4">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-[#F8FAFC]">
                            {rec.score}
                          </span>
                          <div className="w-14 h-1.5 rounded-full bg-[#0B1B32] overflow-hidden">
                            <div
                              className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#93C5FD]"
                              style={{ width: `${rec.score}%` }}
                            />
                          </div>
                        </div>
                      </td>

                      <td className="py-3.5 px-4">
                        <span
                          className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium whitespace-nowrap ${pStyle.badge}`}
                        >
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${pStyle.dot}`}
                          />
                          {rec.priority}
                        </span>
                      </td>

                      <td className="py-3.5 px-4 max-w-xs">
                        <p className="text-xs text-[#A9BBD1] line-clamp-2">
                          {rec.detectedIssue}
                        </p>
                      </td>

                      <td className="py-3.5 px-4">
                        <span className="font-mono text-xs text-[#A9BBD1] whitespace-nowrap">
                          {rec.date}
                        </span>
                      </td>

                      <td
                        className="py-3.5 px-5 text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          type="button"
                          onClick={() => onViewDetails(rec)}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-3 py-1.5 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD] transition-colors whitespace-nowrap cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          View Details
                        </button>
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
              assessments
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
