"use client";

import React from "react";
import { ShieldAlert, UserCheck } from "lucide-react";
import { ApprovalRequestRecord } from "@/lib/types";

interface PendingApprovalsTableProps {
  approvals: ApprovalRequestRecord[];
  selectedId: string | null;
  currentUserId: string;
  loading?: boolean;
  onSelect: (req: ApprovalRequestRecord) => void;
}

export function PendingApprovalsTable({
  approvals,
  selectedId,
  currentUserId,
  loading = false,
  onSelect,
}: PendingApprovalsTableProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
      <div className="px-5 py-4 border-b border-[#1E3A5F] flex items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Pending Approval Queue
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Select a bound request to inspect risk details and authorize or deny
          </p>
        </div>
        <span className="rounded-full border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-0.5 font-mono text-[11px] text-[#60A5FA]">
          {approvals.length} pending
        </span>
      </div>

      {loading ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          Loading pending approvals from /api/approvals/pending...
        </div>
      ) : approvals.length === 0 ? (
        <div className="p-6 text-xs text-[#A9BBD1] flex items-center gap-2">
          <UserCheck className="w-4 h-4 text-[#60A5FA]" />
          <span>No matching pending approvals found in queue.</span>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/85 text-[11px] font-mono uppercase tracking-wider text-[#A9BBD1]">
                <th className="py-3 px-4 font-medium">Approval ID</th>
                <th className="py-3 px-4 font-medium">Module & Command</th>
                <th className="py-3 px-4 font-medium">Requester</th>
                <th className="py-3 px-4 font-medium">Risk</th>
                <th className="py-3 px-4 font-medium text-right">Expiry</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65 text-xs">
              {approvals.map((req) => {
                const isSelected = req.approval_id === selectedId;
                const isSelf = req.user_id === currentUserId;
                return (
                  <tr
                    key={req.approval_id}
                    onClick={() => onSelect(req)}
                    className={`cursor-pointer transition-colors ${
                      isSelected
                        ? "bg-[#142B49]"
                        : "hover:bg-[#142B49]/55"
                    }`}
                  >
                    <td className="py-3.5 px-4 font-mono text-[#60A5FA] whitespace-nowrap">
                      <div>{req.approval_id}</div>
                      {req.command_id && (
                        <div className="text-[10px] text-[#A9BBD1]">
                          {req.command_id}
                        </div>
                      )}
                    </td>
                    <td className="py-3.5 px-4 max-w-[260px]">
                      <div className="font-semibold text-[#F8FAFC] truncate">
                        {req.module} · {req.action_type}
                      </div>
                      <div className="text-[11px] text-[#A9BBD1] truncate">
                        {req.command || req.requested_action || "—"}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <div className="font-mono text-[#F8FAFC]">
                        {req.user_id}
                      </div>
                      <div className="flex items-center gap-1.5 text-[10px] text-[#A9BBD1]">
                        <span>{req.user_role}</span>
                        {isSelf && (
                          <span className="inline-flex items-center gap-0.5 rounded border border-amber-400/50 bg-amber-950/40 px-1.5 py-0.2 text-amber-200">
                            <ShieldAlert className="w-2.5 h-2.5" />
                            Self
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span className="rounded-full border border-[#3B82F6]/50 bg-[#0B1B32] px-2.5 py-0.5 font-mono text-[10px] text-[#93C5FD]">
                        {req.risk_level}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 text-right font-mono text-[11px] text-[#A9BBD1] whitespace-nowrap">
                      {req.expiry_time
                        ? new Date(req.expiry_time).toLocaleString()
                        : "—"}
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
