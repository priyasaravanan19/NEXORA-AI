"use client";

import React from "react";
import Link from "next/link";
import { ArrowRight, Clock, ShieldCheck } from "lucide-react";
import { ApprovalRequestRecord } from "@/lib/types";

interface PendingApprovalsCardProps {
  pendingCount: number | null;
  recentApprovals: ApprovalRequestRecord[];
  unavailableReason?: string | null;
}

export function PendingApprovalsCard({
  pendingCount,
  recentApprovals,
  unavailableReason,
}: PendingApprovalsCardProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-[#F8FAFC]">
              Pending Approvals
            </h2>
            <p className="text-xs text-[#A9BBD1] mt-0.5">
              Live queue from /api/approvals/pending
            </p>
          </div>
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#3B82F6]/45 bg-[#142B49] text-[#60A5FA]">
            <Clock className="w-4 h-4" />
          </span>
        </div>

        <div className="flex items-baseline gap-2.5">
          <span className="text-3xl font-bold text-[#F8FAFC]">
            {unavailableReason
              ? "Restricted"
              : pendingCount === null
              ? "—"
              : pendingCount}
          </span>
          {!unavailableReason && pendingCount !== null && (
            <span className="text-xs text-[#A9BBD1]">
              {pendingCount === 1
                ? "item awaits human decision"
                : "items await human decision"}
            </span>
          )}
        </div>

        {unavailableReason ? (
          <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2.5 text-xs text-[#A9BBD1]">
            {unavailableReason}
          </div>
        ) : recentApprovals.length === 0 ? (
          <div className="rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32] px-3.5 py-2.5 flex items-center gap-2 text-xs text-[#A9BBD1]">
            <ShieldCheck className="w-4 h-4 text-[#60A5FA] shrink-0" />
            <span>No pending approvals waiting in the queue.</span>
          </div>
        ) : (
          <div className="space-y-2">
            {recentApprovals.slice(0, 3).map((apr) => (
              <div
                key={apr.approval_id}
                className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3 py-2 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <p className="text-xs font-medium text-[#F8FAFC] truncate">
                    {apr.command}
                  </p>
                  <p className="font-mono text-[10px] text-[#A9BBD1]">
                    {apr.approval_id} · {apr.module} · {apr.risk_level}
                  </p>
                </div>
                <span className="rounded-full border border-[#3B82F6]/45 bg-[#142B49] px-2 py-0.5 font-mono text-[10px] text-[#93C5FD] shrink-0">
                  {apr.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>

      <Link
        href="/approvals"
        className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-[#3B82F6]/50 bg-[#142B49] hover:bg-[#19355B] hover:border-[#60A5FA] px-4 py-2.5 text-xs font-semibold text-[#F8FAFC] transition-all"
      >
        <span>Open Approvals Workspace</span>
        <ArrowRight className="w-3.5 h-3.5 text-[#60A5FA]" />
      </Link>
    </div>
  );
}
