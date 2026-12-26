"use client";

import React from "react";
import Link from "next/link";
import { RotateCcw, ArrowRight } from "lucide-react";
import { ExecutionRecord } from "@/lib/types";

interface RecentCommandsSectionProps {
  records: ExecutionRecord[];
  loading: boolean;
  unavailableReason?: string | null;
  onLoadCommand: (commandText: string) => void;
}

export function RecentCommandsSection({
  records,
  loading,
  unavailableReason,
  onLoadCommand,
}: RecentCommandsSectionProps) {
  return (
    <section
      aria-label="Recent Executed Commands"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-4 border-b border-[#1E3A5F]">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Recent Audited Executions
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Live history loaded from GET /api/executions
          </p>
        </div>

        <Link
          href="/history"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD]"
        >
          <span>Inspect Verification & History</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {unavailableReason ? (
        <div className="p-5 text-xs text-[#A9BBD1]">{unavailableReason}</div>
      ) : loading ? (
        <div className="p-5 text-xs text-[#A9BBD1]">
          Loading recent commands...
        </div>
      ) : records.length === 0 ? (
        <div className="p-5 text-xs text-[#A9BBD1]">
          No persisted executions found yet. Submit a natural-language command
          above to run the multi-agent pipeline.
        </div>
      ) : (
        <div className="divide-y divide-[#1E3A5F]/65">
          {records.slice(0, 6).map((rec) => (
            <div
              key={rec.execution_id}
              className="px-5 py-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:bg-[#142B49]/45 transition-colors"
            >
              <div className="min-w-0 space-y-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-mono text-xs text-[#60A5FA]">
                    {rec.execution_id}
                  </span>
                  <span className="rounded-full border border-[#1E3A5F] bg-[#0B1B32] px-2 py-0.5 font-mono text-[10px] text-[#93C5FD]">
                    {rec.module || "General"} · {rec.status}
                  </span>
                  <span className="font-mono text-[10px] text-[#A9BBD1]">
                    {rec.executed_at
                      ? new Date(rec.executed_at).toLocaleString()
                      : ""}
                  </span>
                </div>
                <p className="text-xs text-[#F8FAFC] truncate">
                  {rec.command || rec.message || "—"}
                </p>
              </div>

              {rec.command && (
                <button
                  type="button"
                  onClick={() => onLoadCommand(rec.command!)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:border-[#3B82F6]/60 px-3 py-1.5 text-xs font-medium text-[#F8FAFC] shrink-0 cursor-pointer"
                >
                  <RotateCcw className="w-3.5 h-3.5 text-[#60A5FA]" />
                  <span>Load in Input</span>
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
