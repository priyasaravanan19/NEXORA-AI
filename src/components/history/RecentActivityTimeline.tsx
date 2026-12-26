"use client";

import React from "react";
import {
  GitBranch,
  Play,
  Cpu,
  CheckCircle2,
  FileText,
  ShieldAlert,
  BrainCircuit,
  UserCheck,
  XCircle,
  AlertCircle,
  ArrowUpRight,
} from "lucide-react";
import {
  ActivityTimelineEntry,
  ActivityTypeLabel,
} from "@/data/historyData";

interface RecentActivityTimelineProps {
  entries: ActivityTimelineEntry[];
  onInspectExecution: (executionId: string) => void;
  onResetFilters: () => void;
}

const TYPE_ICON_MAP: Record<
  ActivityTypeLabel,
  React.ComponentType<{ className?: string }>
> = {
  "Workflow Created": GitBranch,
  "Workflow Executed": Play,
  "Agent Started": Cpu,
  "Agent Completed": CheckCircle2,
  "Document Processed": FileText,
  "Risk Detected": ShieldAlert,
  "Decision Generated": BrainCircuit,
  "Approval Granted": UserCheck,
  "Approval Rejected": XCircle,
  "Execution Failed": AlertCircle,
};

const STATUS_BADGE: Record<ActivityTimelineEntry["status"], string> = {
  Completed: "border-[#3B82F6]/45 bg-[#142B49] text-[#93C5FD]",
  Active: "border-[#60A5FA]/60 bg-[#133058] text-[#60A5FA]",
  Attention: "border-[#60A5FA]/75 bg-[#1D4ED8]/30 text-[#DBEAFE]",
  Declined: "border-[#1E3A5F] bg-[#09182B] text-[#A9BBD1]",
};

export function RecentActivityTimeline({
  entries,
  onInspectExecution,
  onResetFilters,
}: RecentActivityTimelineProps) {
  return (
    <section
      aria-label="Recent Activity Timeline"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 sm:p-6"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#1E3A5F]/80">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Recent Activity Timeline
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Chronological stream of workflow, agent, document, risk, and
            approval events (latest first).
          </p>
        </div>

        <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
          {entries.length} {entries.length === 1 ? "Event" : "Events"}
        </span>
      </div>

      {entries.length === 0 ? (
        <div className="py-10 text-center">
          <p className="text-sm font-semibold text-[#F8FAFC]">
            No activity events match the active filters
          </p>
          <p className="mt-1 text-xs text-[#A9BBD1]">
            Adjust your search, category tab, or date range.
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
        <div className="relative mt-5 pl-6 space-y-4">
          {/* Vertical Timeline Spine */}
          <div
            aria-hidden="true"
            className="absolute left-[13px] top-3 bottom-3 w-px bg-[#1E3A5F]"
          />

          {entries.map((entry) => {
            const Icon = TYPE_ICON_MAP[entry.type];
            return (
              <div key={entry.id} className="relative group">
                {/* Timeline Node Icon */}
                <span className="absolute -left-6 top-3 flex h-7 w-7 items-center justify-center rounded-lg border border-[#3B82F6]/50 bg-[#0B1B32] text-[#60A5FA] shadow-[0_0_12px_rgba(59,130,246,0.2)]">
                  <Icon className="w-3.5 h-3.5" />
                </span>

                <div className="rounded-xl border border-[#1E3A5F]/85 bg-[#0B1B32]/80 p-4 hover:border-[#3B82F6]/60 hover:bg-[#142B49]/65 transition-all">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <span className="font-mono text-[11px] text-[#60A5FA]">
                        {entry.id}
                      </span>
                      <h3 className="text-sm font-semibold text-[#F8FAFC]">
                        {entry.title}
                      </h3>
                      <span
                        className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-medium ${STATUS_BADGE[entry.status]}`}
                      >
                        {entry.status}
                      </span>
                    </div>

                    <span className="font-mono text-[11px] text-[#A9BBD1] shrink-0">
                      {entry.timestamp}
                    </span>
                  </div>

                  <p className="mt-1.5 text-xs sm:text-sm text-[#A9BBD1] leading-relaxed">
                    {entry.description}
                  </p>

                  <div className="mt-3 pt-2.5 border-t border-[#1E3A5F]/65 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                    <div className="flex flex-wrap items-center gap-3 text-[#A9BBD1]">
                      <span>
                        Workflow:{" "}
                        <span className="font-medium text-[#F8FAFC]">
                          {entry.workflow}
                        </span>
                      </span>
                      <span>
                        Responsible:{" "}
                        <span className="font-medium text-[#60A5FA]">
                          {entry.responsible}
                        </span>
                      </span>
                    </div>

                    {entry.linkedExecutionId && (
                      <button
                        type="button"
                        onClick={() =>
                          onInspectExecution(entry.linkedExecutionId!)
                        }
                        className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#60A5FA] hover:text-[#93C5FD] transition-colors cursor-pointer"
                      >
                        Inspect {entry.linkedExecutionId}
                        <ArrowUpRight className="w-3 h-3" />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
