"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Loader2,
  MessageSquareWarning,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { ApprovalRequestRecord } from "@/lib/types";

interface ApprovalDetailsPanelProps {
  request: ApprovalRequestRecord | null;
  currentUserId: string;
  currentUserRole: string;
  canApprove: boolean;
  submitting: boolean;
  onApprove: (approval: ApprovalRequestRecord, comments: string) => void;
  onReject: (approval: ApprovalRequestRecord, comments: string) => void;
  onRequestChanges: (
    approval: ApprovalRequestRecord,
    comments: string
  ) => void;
}

export function ApprovalDetailsPanel({
  request,
  currentUserId,
  currentUserRole,
  canApprove,
  submitting,
  onApprove,
  onReject,
  onRequestChanges,
}: ApprovalDetailsPanelProps) {
  const [comments, setComments] = useState("");
  const [localValidation, setLocalValidation] = useState<string | null>(null);
  const [nowMs, setNowMs] = useState<number | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setNowMs(Date.now());
    }, 0);
    return () => window.clearTimeout(timer);
  }, [request?.approval_id, request?.expiry_time]);

  if (!request) {
    return (
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-6 text-center text-xs text-[#A9BBD1]">
        Select a pending approval request from the table to inspect requester
        context and issue an audited decision.
      </div>
    );
  }

  const isSelfRequested = request.user_id === currentUserId;
  const isAlreadyDecided = request.status !== "PENDING";
  const isExpired =
    nowMs !== null &&
    Boolean(request.expiry_time) &&
    nowMs > new Date(request.expiry_time!).getTime();

  const handleAction = (kind: "approve" | "reject" | "changes") => {
    setLocalValidation(null);
    if (kind === "changes" && !comments.trim()) {
      setLocalValidation("Provide comments explaining the requested changes.");
      return;
    }
    if (kind === "approve") onApprove(request, comments.trim());
    if (kind === "reject") onReject(request, comments.trim());
    if (kind === "changes") onRequestChanges(request, comments.trim());
  };

  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-4">
      <div className="flex items-start justify-between gap-2 pb-3 border-b border-[#1E3A5F]">
        <div>
          <span className="font-mono text-xs text-[#60A5FA]">
            {request.approval_id}
          </span>
          <h3 className="mt-1 text-base font-bold text-[#F8FAFC]">
            {request.module} · {request.action_type}
          </h3>
        </div>
        <span className="rounded-full border border-[#3B82F6]/50 bg-[#0B1B32] px-2.5 py-0.5 font-mono text-[10px] text-[#93C5FD]">
          {request.status}
        </span>
      </div>

      <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-3.5 text-xs space-y-2">
        <div className="font-mono text-[10px] uppercase text-[#60A5FA]">
          Bound Command
        </div>
        <p className="text-[#F8FAFC] leading-relaxed">
          {request.command || request.requested_action || request.reason_for_approval || "—"}
        </p>
      </div>

      <div className="grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
            Requester
          </span>
          <p className="mt-0.5 font-mono text-[#F8FAFC]">
            {request.user_id} ({request.user_role})
          </p>
        </div>
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
            Approving As
          </span>
          <p className="mt-0.5 font-mono text-[#60A5FA]">
            {currentUserId} ({currentUserRole})
          </p>
        </div>
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
            Risk Level
          </span>
          <p className="mt-0.5 font-semibold text-[#F8FAFC]">
            {request.risk_level}
          </p>
        </div>
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
            Expires At
          </span>
          <p className="mt-0.5 font-mono text-[11px] text-[#A9BBD1]">
            {request.expiry_time
              ? new Date(request.expiry_time).toLocaleString()
              : "—"}
          </p>
        </div>
      </div>

      {isSelfRequested && (
        <div className="rounded-xl border border-amber-400/45 bg-amber-950/30 p-3 text-xs text-amber-200 flex items-start gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0 text-amber-300 mt-0.5" />
          <span>
            <strong>Separation of Duties:</strong> You created this approval
            request (<code className="font-mono">{request.user_id}</code>).
            Self-approval is strictly blocked. Sign in as a different authorized
            approver (e.g., Registrar, Dean, or Admin) to approve.
          </span>
        </div>
      )}

      {!canApprove && (
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-3 text-xs text-[#A9BBD1]">
          Your backend role ({currentUserRole}) lacks{" "}
          <code className="font-mono text-[#93C5FD]">approval:grant</code>{" "}
          permission to finalize approval decisions.
        </div>
      )}

      {isExpired && (
        <div className="rounded-xl border border-red-400/45 bg-red-950/30 p-3 text-xs text-red-200">
          This approval request has passed its expiry timestamp and will be
          rejected by the backend with HTTP 410.
        </div>
      )}

      <div className="space-y-1.5">
        <label
          htmlFor="approval-reviewer-comments"
          className="block text-xs font-medium text-[#A9BBD1]"
        >
          Reviewer Comments (required for Request Changes)
        </label>
        <textarea
          id="approval-reviewer-comments"
          rows={3}
          value={comments}
          onChange={(e) => {
            setComments(e.target.value);
            setLocalValidation(null);
          }}
          placeholder="Document your verification basis, condition, or rejection reason..."
          className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs text-[#F8FAFC] placeholder:text-[#A9BBD1]/50 focus:border-[#3B82F6] focus:outline-none"
        />
        {localValidation && (
          <p className="text-xs text-red-300">{localValidation}</p>
        )}
      </div>

      <div className="flex flex-wrap gap-2.5">
        <button
          type="button"
          disabled={
            submitting || isSelfRequested || !canApprove || isAlreadyDecided
          }
          onClick={() => handleAction("approve")}
          className="flex-1 min-w-[110px] inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] disabled:opacity-45 disabled:cursor-not-allowed px-3 py-2 text-xs font-semibold text-[#F8FAFC] cursor-pointer"
        >
          {submitting ? (
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
          ) : (
            <CheckCircle2 className="w-3.5 h-3.5" />
          )}
          <span>Approve</span>
        </button>

        <button
          type="button"
          disabled={submitting || !canApprove || isAlreadyDecided}
          onClick={() => handleAction("reject")}
          className="flex-1 min-w-[100px] inline-flex items-center justify-center gap-1.5 rounded-xl border border-red-400/50 bg-red-950/35 hover:bg-red-950/60 disabled:opacity-45 disabled:cursor-not-allowed px-3 py-2 text-xs font-semibold text-red-200 cursor-pointer"
        >
          <XCircle className="w-3.5 h-3.5" />
          <span>Reject</span>
        </button>

        <button
          type="button"
          disabled={submitting || !canApprove || isAlreadyDecided}
          onClick={() => handleAction("changes")}
          className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:border-[#3B82F6]/60 disabled:opacity-45 disabled:cursor-not-allowed px-3 py-2 text-xs font-medium text-[#F8FAFC] cursor-pointer"
        >
          <MessageSquareWarning className="w-3.5 h-3.5 text-[#60A5FA]" />
          <span>Request Changes (Return to Orchestrator)</span>
        </button>
      </div>
    </div>
  );
}
