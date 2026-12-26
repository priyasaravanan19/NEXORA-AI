"use client";

import React, { useEffect } from "react";
import { X, Cpu, ListOrdered, Clock, Info } from "lucide-react";
import { WorkflowItemStatus, WorkflowRecord } from "@/data/workflowsData";

interface WorkflowDetailsModalProps {
  workflow: WorkflowRecord | null;
  onClose: () => void;
}

const STATUS_BADGE: Record<WorkflowItemStatus, string> = {
  Running: "border-[#3B82F6]/60 bg-[#142B49] text-[#60A5FA]",
  Completed: "border-[#1E3A5F] bg-[#0B1B32] text-[#93C5FD]",
  Paused: "border-[#1E3A5F] bg-[#09182B] text-[#A9BBD1]",
  Failed: "border-[#60A5FA]/70 bg-[#1D4ED8]/25 text-[#DBEAFE]",
};

export function WorkflowDetailsModal({
  workflow,
  onClose,
}: WorkflowDetailsModalProps) {
  useEffect(() => {
    if (!workflow) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [workflow, onClose]);

  if (!workflow) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="workflow-detail-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 sm:p-7 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft space-y-6"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-[#1E3A5F]">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="font-mono text-xs text-[#60A5FA]">
                {workflow.id}
              </span>
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${STATUS_BADGE[workflow.status]}`}
              >
                {workflow.status}
              </span>
              <span className="rounded-md border border-[#1E3A5F] bg-[#102440] px-2 py-0.5 text-[11px] text-[#A9BBD1]">
                {workflow.category}
              </span>
            </div>

            <h2
              id="workflow-detail-title"
              className="mt-2 text-xl font-bold text-[#F8FAFC]"
            >
              {workflow.name}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 transition-colors cursor-pointer"
            aria-label="Close details"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Workflow Information */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4 space-y-3">
          <p className="text-sm leading-relaxed text-[#A9BBD1]">
            {workflow.description}
          </p>
          <div className="pt-2 border-t border-[#1E3A5F]/75 grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div>
              <span className="font-mono text-[10px] uppercase text-[#60A5FA]">
                Created Date
              </span>
              <p className="mt-0.5 text-[#F8FAFC]">{workflow.createdDate}</p>
            </div>
            <div>
              <span className="font-mono text-[10px] uppercase text-[#60A5FA]">
                Last Executed
              </span>
              <p className="mt-0.5 text-[#F8FAFC]">{workflow.lastExecuted}</p>
            </div>
          </div>
        </div>

        {/* Agents Involved */}
        <div>
          <div className="flex items-center gap-2 mb-2.5">
            <Cpu className="w-4 h-4 text-[#60A5FA]" />
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Agents Involved ({workflow.agents.length})
            </h3>
          </div>
          <div className="flex flex-wrap gap-2">
            {workflow.agents.map((agent) => (
              <span
                key={agent}
                className="rounded-lg border border-[#1E3A5F] bg-[#102440] px-3 py-1.5 text-xs font-medium text-[#F8FAFC]"
              >
                {agent}
              </span>
            ))}
          </div>
        </div>

        {/* Execution Steps + Timeline Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          {/* Execution Steps */}
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-4">
            <div className="flex items-center gap-2 mb-3">
              <ListOrdered className="w-4 h-4 text-[#60A5FA]" />
              <h3 className="text-sm font-semibold text-[#F8FAFC]">
                Execution Steps
              </h3>
            </div>
            <ol className="space-y-2">
              {workflow.steps.map((step, i) => (
                <li
                  key={`${step}-${i}`}
                  className="flex items-start gap-2.5 rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32]/80 px-3 py-2 text-xs text-[#F8FAFC]"
                >
                  <span className="font-mono text-[11px] font-semibold text-[#60A5FA] shrink-0">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <span className="leading-relaxed text-[#A9BBD1]">{step}</span>
                </li>
              ))}
            </ol>
          </div>

          {/* Clean Vertical Execution Timeline */}
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-4">
            <div className="flex items-center gap-2 mb-3">
              <Clock className="w-4 h-4 text-[#60A5FA]" />
              <h3 className="text-sm font-semibold text-[#F8FAFC]">
                Execution Timeline (Demo)
              </h3>
            </div>

            <div className="relative pl-5 space-y-4">
              <div
                aria-hidden="true"
                className="absolute left-[7px] top-2 bottom-2 w-px bg-[#1E3A5F]"
              />

              {workflow.timeline.map((entry, idx) => {
                const dotColor =
                  entry.state === "active"
                    ? "bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]"
                    : entry.state === "completed"
                      ? "bg-[#3B82F6]"
                      : entry.state === "halted"
                        ? "bg-[#DBEAFE] ring-2 ring-[#3B82F6]/50"
                        : "bg-[#1E3A5F]";

                return (
                  <div key={`${entry.step}-${idx}`} className="relative">
                    <span
                      className={`absolute -left-5 top-1.5 h-3.5 w-3.5 rounded-full border-2 border-[#0B1B32] ${dotColor}`}
                    />
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-semibold text-[#F8FAFC]">
                        {entry.step}
                      </p>
                      <span className="font-mono text-[10px] text-[#60A5FA] shrink-0">
                        {entry.time}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-[#A9BBD1] leading-relaxed">
                      {entry.detail}
                    </p>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Last Execution Details */}
        <div className="rounded-xl border border-[#3B82F6]/40 bg-[#142B49]/75 p-4">
          <div className="flex items-center gap-2 mb-2">
            <Info className="w-4 h-4 text-[#60A5FA]" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F8FAFC]">
              Last Execution Details (Demo State)
            </h3>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs mb-2">
            <div>
              <span className="text-[#A9BBD1]">Trigger Source: </span>
              <span className="font-medium text-[#F8FAFC]">
                {workflow.lastExecutionDetails.triggerSource}
              </span>
            </div>
            <div>
              <span className="text-[#A9BBD1]">Duration: </span>
              <span className="font-mono text-[#60A5FA]">
                {workflow.lastExecutionDetails.duration}
              </span>
            </div>
          </div>
          <p className="text-xs text-[#A9BBD1] leading-relaxed">
            {workflow.lastExecutionDetails.outcomeNote}
          </p>
        </div>

        <div className="flex justify-end">
          <button
            type="button"
            onClick={onClose}
            className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-5 py-2 text-xs sm:text-sm font-medium text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
