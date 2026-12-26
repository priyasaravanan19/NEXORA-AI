"use client";

import React, { useState } from "react";
import Link from "next/link";
import { Loader2, ShieldAlert, X } from "lucide-react";
import { approvalsApi, getApiErrorMessage } from "@/lib/apiClient";
import { PendingApprovalTarget } from "./shared";

interface ApprovalActionModalProps {
  target: PendingApprovalTarget | null;
  onClose: () => void;
  onCreatedNotice: (message: string) => void;
}

export function ApprovalActionModal({
  target,
  onClose,
  onCreatedNotice,
}: ApprovalActionModalProps) {
  const [approvalId, setApprovalId] = useState("");
  const [approvalCommand, setApprovalCommand] = useState(
    () => target?.defaultCommand ?? ""
  );
  const [busy, setBusy] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!target) return null;

  const handleRequestApproval = async () => {
    setRequesting(true);
    setErrorMsg(null);
    try {
      const cmd = approvalCommand.trim() || target.defaultCommand;
      const res = await approvalsApi.create({ command: cmd });
      const createdId = res.approval?.approval_id || "";
      setApprovalId(createdId);
      onCreatedNotice(
        `Created approval request ${createdId}. Another authorized approver must sign off on /approvals before execution.`
      );
    } catch (err) {
      setErrorMsg(
        getApiErrorMessage(err, "Failed creating approval request.")
      );
    } finally {
      setRequesting(false);
    }
  };

  const handleConfirm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!approvalId.trim()) {
      setErrorMsg("Enter an APPROVED X-Approval-Id to execute this action.");
      return;
    }
    setBusy(true);
    setErrorMsg(null);
    try {
      await target.onExecute(
        approvalId.trim(),
        approvalCommand.trim() || target.defaultCommand
      );
      onClose();
    } catch (err) {
      setErrorMsg(
        getApiErrorMessage(err, "Approved operation was rejected by backend.")
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      onClick={onClose}
    >
      <div
        className="w-full max-w-lg rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 space-y-4 shadow-[0_24px_80px_rgba(7,20,38,0.95)]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-3 border-b border-[#1E3A5F] pb-3">
          <div className="flex items-center gap-2.5">
            <ShieldAlert className="w-5 h-5 text-[#60A5FA]" />
            <div>
              <h2 className="text-base font-bold text-[#F8FAFC]">
                {target.title}
              </h2>
              <p className="text-xs text-[#A9BBD1] mt-0.5">
                {target.description}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-[#1E3A5F] bg-[#102440] p-1.5 text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {errorMsg && (
          <div
            role="alert"
            className="rounded-xl border border-red-400/40 bg-red-950/35 px-3.5 py-2.5 text-xs text-red-200"
          >
            {errorMsg}
          </div>
        )}

        <form onSubmit={handleConfirm} className="space-y-3 text-xs">
          <div>
            <label className="block font-mono text-[10px] uppercase text-[#60A5FA] mb-1">
              Bound Approval Command
            </label>
            <input
              type="text"
              value={approvalCommand}
              onChange={(e) => setApprovalCommand(e.target.value)}
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs text-[#F8FAFC]"
            />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#1E3A5F] bg-[#102440] p-3">
            <span className="text-[11px] text-[#A9BBD1]">
              Step 1: Request approval, then have a reviewer approve on{" "}
              <Link href="/approvals" className="text-[#60A5FA] underline">
                /approvals
              </Link>
              .
            </span>
            <button
              type="button"
              disabled={requesting}
              onClick={() => void handleRequestApproval()}
              className="rounded-lg border border-[#3B82F6]/50 bg-[#142B49] hover:bg-[#19355B] px-3 py-1.5 text-[11px] font-semibold text-[#F8FAFC] cursor-pointer"
            >
              {requesting ? "Requesting..." : "Create Approval Request"}
            </button>
          </div>

          <div>
            <label className="block font-mono text-[10px] uppercase text-[#60A5FA] mb-1">
              Step 2: Approved X-Approval-Id
            </label>
            <input
              type="text"
              value={approvalId}
              onChange={(e) => setApprovalId(e.target.value)}
              placeholder="Paste APPROVED APR-... ID"
              className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] px-3 py-2 text-xs text-[#F8FAFC]"
            />
          </div>

          <div className="flex items-center justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-[#1E3A5F] bg-[#102440] px-4 py-2 font-medium text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={busy || !approvalId.trim()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] disabled:opacity-45 px-4 py-2 font-semibold text-[#F8FAFC] cursor-pointer"
            >
              {busy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              <span>{target.confirmLabel}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
