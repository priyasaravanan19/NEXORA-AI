import React from "react";
import Link from "next/link";
import { ArrowRight } from "lucide-react";
import { ExecutionRecord, VerificationRecord } from "@/lib/types";

interface WorkflowActivityTableProps {
  executions: ExecutionRecord[];
  verificationsByExecId: Record<string, VerificationRecord>;
  unavailableReason?: string | null;
  loading?: boolean;
}

function formatTs(iso?: string): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getStatusBadgeClass(status: string): string {
  const s = status.toUpperCase();
  if (s === "VERIFIED" || s === "COMPLETED") {
    return "border-[#3B82F6]/60 bg-[#142B49] text-[#93C5FD]";
  }
  if (s === "PENDING" || s === "PENDING_APPROVAL" || s === "NEEDS_REVIEW") {
    return "border-[#60A5FA]/55 bg-[#102440] text-[#DBEAFE]";
  }
  if (s === "FAILED" || s === "BLOCKED" || s === "REJECTED") {
    return "border-red-400/45 bg-red-950/35 text-red-200";
  }
  return "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]";
}

export function WorkflowActivityTable({
  executions,
  verificationsByExecId,
  unavailableReason,
  loading = false,
}: WorkflowActivityTableProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden flex flex-col">
      <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-4 border-b border-[#1E3A5F]">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Recent Executions & Verification Results
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Live records from /api/executions and /api/verifications
          </p>
        </div>
        <Link
          href="/history"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD] transition-colors"
        >
          <span>Full Audit Log</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {unavailableReason ? (
        <div className="p-6 text-xs text-[#A9BBD1]">{unavailableReason}</div>
      ) : loading ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          Loading recent execution and verification records...
        </div>
      ) : executions.length === 0 ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          No execution records persisted yet for your account. Run a command in
          the Command Center to create a live audited trace.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/85 text-[11px] font-mono uppercase tracking-wider text-[#A9BBD1]">
                <th className="py-3 px-5 font-medium">Execution ID</th>
                <th className="py-3 px-4 font-medium">Module & Command</th>
                <th className="py-3 px-4 font-medium">Execution</th>
                <th className="py-3 px-4 font-medium">Verification</th>
                <th className="py-3 px-5 font-medium text-right">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65 text-xs">
              {executions.slice(0, 6).map((exec) => {
                const ver = verificationsByExecId[exec.execution_id];
                const verLabel = ver?.verification_status || "UNVERIFIED";
                return (
                  <tr
                    key={exec.execution_id}
                    className="hover:bg-[#142B49]/55 transition-colors"
                  >
                    <td className="py-3.5 px-5 font-mono text-[#60A5FA] whitespace-nowrap">
                      {exec.execution_id}
                    </td>
                    <td className="py-3.5 px-4 max-w-[260px]">
                      <div className="font-medium text-[#F8FAFC] truncate">
                        {exec.module || "General"} ·{" "}
                        {exec.action_type || exec.requested_action || "OP"}
                      </div>
                      <div className="text-[11px] text-[#A9BBD1] truncate">
                        {exec.command || exec.message || "—"}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${getStatusBadgeClass(
                          exec.status
                        )}`}
                      >
                        {exec.status}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${getStatusBadgeClass(
                          verLabel
                        )}`}
                      >
                        {verLabel}
                      </span>
                    </td>
                    <td className="py-3.5 px-5 text-right font-mono text-[11px] text-[#A9BBD1] whitespace-nowrap">
                      {formatTs(exec.executed_at || exec.created_at)}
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
