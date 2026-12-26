"use client";

import React from "react";
import { Eye } from "lucide-react";
import { ExecutionRecord, VerificationRecord } from "@/lib/types";

interface ExecutionHistoryTableProps {
  executions: ExecutionRecord[];
  verificationsByExecId: Record<string, VerificationRecord>;
  selectedExecutionId: string | null;
  loading?: boolean;
  onSelect: (exec: ExecutionRecord) => void;
}

export function getVerificationBadgeStyle(status?: string): string {
  const s = String(status || "").toUpperCase();
  if (s === "VERIFIED") {
    return "border-[#3B82F6]/65 bg-[#142B49] text-[#93C5FD]";
  }
  if (s === "PARTIALLY_VERIFIED" || s === "NEEDS_REVIEW") {
    return "border-amber-400/55 bg-amber-950/35 text-amber-200";
  }
  if (s === "FAILED") {
    return "border-red-400/55 bg-red-950/35 text-red-200";
  }
  return "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]";
}

export function ExecutionHistoryTable({
  executions,
  verificationsByExecId,
  selectedExecutionId,
  loading = false,
  onSelect,
}: ExecutionHistoryTableProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
      <div className="px-5 py-4 border-b border-[#1E3A5F] flex items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Execution & Verification Log
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Click any row to query live execution & verification details
          </p>
        </div>
        <span className="font-mono text-[11px] text-[#60A5FA]">
          {executions.length} matching records
        </span>
      </div>

      {loading ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          Loading executions and verifications from backend...
        </div>
      ) : executions.length === 0 ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          No execution records match the current filters.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/85 text-[11px] font-mono uppercase tracking-wider text-[#A9BBD1]">
                <th className="py-3 px-4 font-medium">Execution</th>
                <th className="py-3 px-4 font-medium">Module & Action</th>
                <th className="py-3 px-4 font-medium">Exec / Audit</th>
                <th className="py-3 px-4 font-medium">Verification</th>
                <th className="py-3 px-4 font-medium text-right">Inspect</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65 text-xs">
              {executions.map((exec) => {
                const ver = verificationsByExecId[exec.execution_id];
                const verStatus = ver?.verification_status || "UNVERIFIED";
                const isSelected = exec.execution_id === selectedExecutionId;

                return (
                  <tr
                    key={exec.execution_id}
                    onClick={() => onSelect(exec)}
                    className={`cursor-pointer transition-colors ${
                      isSelected ? "bg-[#142B49]" : "hover:bg-[#142B49]/55"
                    }`}
                  >
                    <td className="py-3.5 px-4 font-mono whitespace-nowrap">
                      <div className="text-[#60A5FA]">{exec.execution_id}</div>
                      <div className="text-[10px] text-[#A9BBD1]">
                        {exec.executed_at
                          ? new Date(exec.executed_at).toLocaleString()
                          : "—"}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 max-w-[230px]">
                      <div className="font-semibold text-[#F8FAFC] truncate">
                        {exec.module || "—"} · {exec.action_type || "—"}
                      </div>
                      <div className="text-[11px] text-[#A9BBD1] truncate">
                        {exec.command || exec.message || "—"}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap font-mono text-[11px]">
                      <div className="text-[#F8FAFC]">{exec.status}</div>
                      <div className="text-[10px] text-[#A9BBD1]">
                        audit: {exec.audit_status || "—"}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${getVerificationBadgeStyle(
                          verStatus
                        )}`}
                      >
                        {verStatus}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelect(exec);
                        }}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:border-[#3B82F6]/60 px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        <Eye className="w-3 h-3 text-[#60A5FA]" />
                        <span>Inspect</span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
