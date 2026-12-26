"use client";

import React from "react";
import { Eye, Pencil, Pause, Play, Trash2 } from "lucide-react";
import { WorkflowItemStatus, WorkflowRecord } from "@/data/workflowsData";

interface WorkflowTableProps {
  workflows: WorkflowRecord[];
  onViewDetails: (workflow: WorkflowRecord) => void;
  onEdit: (workflow: WorkflowRecord) => void;
  onTogglePauseResume: (workflow: WorkflowRecord) => void;
  onRequestDelete: (workflow: WorkflowRecord) => void;
  onResetFilters: () => void;
}

const STATUS_BADGE_MAP: Record<
  WorkflowItemStatus,
  { badge: string; dot: string }
> = {
  Running: {
    badge: "border-[#3B82F6]/60 bg-[#142B49] text-[#60A5FA]",
    dot: "bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]",
  },
  Completed: {
    badge: "border-[#1E3A5F] bg-[#0B1B32] text-[#93C5FD]",
    dot: "bg-[#3B82F6]",
  },
  Paused: {
    badge: "border-[#1E3A5F] bg-[#09182B] text-[#A9BBD1]",
    dot: "bg-[#A9BBD1]/60",
  },
  Failed: {
    badge: "border-[#60A5FA]/70 bg-[#1D4ED8]/25 text-[#DBEAFE]",
    dot: "bg-[#DBEAFE] ring-2 ring-[#3B82F6]/50",
  },
};

export function WorkflowTable({
  workflows,
  onViewDetails,
  onEdit,
  onTogglePauseResume,
  onRequestDelete,
  onResetFilters,
}: WorkflowTableProps) {
  return (
    <section
      aria-label="Workflow Management Table"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden glow-blue-soft"
    >
      <div className="px-5 py-4 border-b border-[#1E3A5F]/85 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Workflow Directory
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Click any workflow name or View Details to inspect execution steps
            and timeline.
          </p>
        </div>

        <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
          {workflows.length} {workflows.length === 1 ? "Workflow" : "Workflows"}
        </span>
      </div>

      {workflows.length === 0 ? (
        <div className="px-6 py-14 text-center">
          <p className="text-sm font-semibold text-[#F8FAFC]">
            No workflows match the current filters
          </p>
          <p className="mt-1.5 text-xs text-[#A9BBD1]">
            Try adjusting your search query, status, or category selection.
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
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/65">
                <th className="py-3.5 px-5 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                  Workflow Name
                </th>
                <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                  Category
                </th>
                <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                  Created Date
                </th>
                <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                  Last Executed
                </th>
                <th className="py-3.5 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                  Status
                </th>
                <th className="py-3.5 px-5 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65">
              {workflows.map((wf) => {
                const statusStyle = STATUS_BADGE_MAP[wf.status];
                const isRunning = wf.status === "Running";

                return (
                  <tr
                    key={wf.id}
                    className="group hover:bg-[#142B49]/75 transition-colors"
                  >
                    <td className="py-4 px-5">
                      <button
                        type="button"
                        onClick={() => onViewDetails(wf)}
                        className="text-left group/name cursor-pointer"
                      >
                        <p className="text-sm font-semibold text-[#F8FAFC] group-hover/name:text-[#60A5FA] transition-colors whitespace-nowrap">
                          {wf.name}
                        </p>
                        <p className="mt-0.5 font-mono text-[10px] text-[#A9BBD1]">
                          {wf.id} · {wf.steps.length} steps · {wf.agents.length}{" "}
                          agents
                        </p>
                      </button>
                    </td>

                    <td className="py-4 px-4">
                      <span className="inline-block rounded-lg border border-[#1E3A5F] bg-[#0B1B32]/85 px-2.5 py-1 text-xs text-[#A9BBD1] whitespace-nowrap">
                        {wf.category}
                      </span>
                    </td>

                    <td className="py-4 px-4">
                      <span className="font-mono text-xs text-[#A9BBD1] whitespace-nowrap">
                        {wf.createdDate}
                      </span>
                    </td>

                    <td className="py-4 px-4">
                      <span className="font-mono text-xs text-[#A9BBD1] whitespace-nowrap">
                        {wf.lastExecuted}
                      </span>
                    </td>

                    <td className="py-4 px-4">
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium whitespace-nowrap ${statusStyle.badge}`}
                      >
                        <span
                          className={`h-1.5 w-1.5 rounded-full ${statusStyle.dot}`}
                        />
                        {wf.status}
                      </span>
                    </td>

                    <td className="py-4 px-5">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          type="button"
                          onClick={() => onViewDetails(wf)}
                          title="View Details"
                          aria-label={`View details for ${wf.name}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-2.5 py-1.5 text-xs font-medium text-[#60A5FA] transition-colors cursor-pointer"
                        >
                          <Eye className="w-3.5 h-3.5" />
                          <span className="hidden xl:inline">Details</span>
                        </button>

                        <button
                          type="button"
                          onClick={() => onEdit(wf)}
                          title="Edit Workflow"
                          aria-label={`Edit ${wf.name}`}
                          className="inline-flex items-center justify-center h-8 w-8 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/65 text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>

                        <button
                          type="button"
                          onClick={() => onTogglePauseResume(wf)}
                          title={isRunning ? "Pause Workflow" : "Resume Workflow"}
                          aria-label={
                            isRunning
                              ? `Pause ${wf.name}`
                              : `Resume ${wf.name}`
                          }
                          className="inline-flex items-center justify-center h-8 w-8 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/65 text-[#A9BBD1] hover:text-[#60A5FA] transition-colors cursor-pointer"
                        >
                          {isRunning ? (
                            <Pause className="w-3.5 h-3.5" />
                          ) : (
                            <Play className="w-3.5 h-3.5" />
                          )}
                        </button>

                        <button
                          type="button"
                          onClick={() => onRequestDelete(wf)}
                          title="Delete Workflow"
                          aria-label={`Delete ${wf.name}`}
                          className="inline-flex items-center justify-center h-8 w-8 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#60A5FA]/70 text-[#A9BBD1] hover:text-[#DBEAFE] transition-colors cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
