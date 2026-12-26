"use client";

import React from "react";
import { Loader2, ShieldCheck, AlertTriangle } from "lucide-react";
import { ExecutionRecord, VerificationRecord } from "@/lib/types";
import { getVerificationBadgeStyle } from "./ExecutionHistoryTable";

interface ExecutionDetailsPanelProps {
  execution: ExecutionRecord | null;
  verification: VerificationRecord | null;
  detailLoading?: boolean;
  detailError?: string | null;
}

export function ExecutionDetailsPanel({
  execution,
  verification,
  detailLoading = false,
  detailError = null,
}: ExecutionDetailsPanelProps) {
  if (!execution) {
    return (
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-6 text-center text-xs text-[#A9BBD1]">
        Select any execution record from the table to inspect full audit
        metadata, expected vs. actual MongoDB state, and verification checks.
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-4">
      <div className="flex items-start justify-between gap-3 pb-3 border-b border-[#1E3A5F]">
        <div>
          <span className="font-mono text-xs text-[#60A5FA]">
            {execution.execution_id}
          </span>
          <h3 className="mt-1 text-base font-bold text-[#F8FAFC]">
            {execution.module || "General"} · {execution.action_type || "OP"}
          </h3>
          {execution.command && (
            <p className="mt-1 text-xs text-[#A9BBD1]">{execution.command}</p>
          )}
        </div>
        {detailLoading && (
          <Loader2 className="w-4 h-4 text-[#60A5FA] animate-spin shrink-0" />
        )}
      </div>

      {/* Execution Metadata */}
      <div className="grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1]">
            EXECUTION STATUS
          </span>
          <p className="mt-0.5 font-semibold text-[#F8FAFC]">
            {execution.status}
          </p>
        </div>
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1]">
            AUDIT STATUS
          </span>
          <p className="mt-0.5 font-semibold text-[#60A5FA]">
            {execution.audit_status || "—"}
          </p>
        </div>
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1]">
            PRINCIPAL
          </span>
          <p className="mt-0.5 font-mono text-[#F8FAFC] truncate">
            {execution.user_id || "—"} ({execution.user_role || "—"})
          </p>
        </div>
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
          <span className="font-mono text-[10px] text-[#A9BBD1]">
            APPROVAL REF
          </span>
          <p className="mt-0.5 font-mono text-[#F8FAFC] truncate">
            {execution.approval_id || "None required"}
          </p>
        </div>
      </div>

      {detailError && (
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-3 text-xs text-[#A9BBD1] flex items-start gap-2">
          <AlertTriangle className="w-4 h-4 text-[#60A5FA] shrink-0 mt-0.5" />
          <span>{detailError}</span>
        </div>
      )}

      {/* Independent Verification Section */}
      {verification ? (
        <div className="space-y-3 border-t border-[#1E3A5F] pt-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[#F8FAFC]">
              <ShieldCheck className="w-4 h-4 text-[#60A5FA]" />
              <span>Verification: {verification.verification_id}</span>
            </div>
            <span
              className={`rounded-full border px-2.5 py-0.5 font-mono text-[10px] font-semibold ${getVerificationBadgeStyle(
                verification.verification_status
              )}`}
            >
              {verification.verification_status}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 text-[11px]">
            <div className="rounded-lg border border-[#1E3A5F] bg-[#0B1B32] p-2">
              <span className="font-mono text-[10px] text-[#A9BBD1]">DB</span>
              <div className="font-semibold text-[#F8FAFC]">
                {verification.database_verified ? "VERIFIED" : "FAILED"}
              </div>
            </div>
            <div className="rounded-lg border border-[#1E3A5F] bg-[#0B1B32] p-2">
              <span className="font-mono text-[10px] text-[#A9BBD1]">AUDIT</span>
              <div className="font-semibold text-[#F8FAFC]">
                {verification.audit_verified ? "VERIFIED" : "FAILED"}
              </div>
            </div>
            <div className="rounded-lg border border-[#1E3A5F] bg-[#0B1B32] p-2">
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                APPROVAL
              </span>
              <div className="font-semibold text-[#F8FAFC]">
                {verification.approval_verified ? "VERIFIED" : "N/A / FAIL"}
              </div>
            </div>
          </div>

          {verification.failure_reason && (
            <div className="rounded-xl border border-red-400/40 bg-red-950/30 p-3 text-xs text-red-200">
              <strong>Failure Reason:</strong> {verification.failure_reason}
            </div>
          )}

          {Array.isArray(verification.discrepancies) &&
            verification.discrepancies.length > 0 && (
              <div className="rounded-xl border border-amber-400/40 bg-amber-950/30 p-3 text-xs text-amber-200 space-y-1">
                <div className="font-semibold">Discrepancies:</div>
                <ul className="list-disc pl-4 space-y-0.5">
                  {verification.discrepancies.map((d, i) => (
                    <li key={`${d}-${i}`}>{d}</li>
                  ))}
                </ul>
              </div>
            )}

          {Array.isArray(verification.checks_performed) &&
            verification.checks_performed.length > 0 && (
              <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
                <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                  Independent Checks ({verification.checks_performed.length})
                </span>
                {verification.checks_performed.map((chk, idx) => (
                  <div
                    key={`${chk.check_name}-${idx}`}
                    className="rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-3 py-2 text-[11px] flex items-start justify-between gap-2"
                  >
                    <div>
                      <span className="font-mono text-[#F8FAFC]">
                        {chk.check_name}
                      </span>
                      {chk.details && (
                        <p className="text-[#A9BBD1] mt-0.5">{chk.details}</p>
                      )}
                    </div>
                    <span
                      className={`font-mono shrink-0 ${
                        chk.passed ? "text-[#60A5FA]" : "text-red-300"
                      }`}
                    >
                      {chk.passed ? "PASS" : "FAIL"}
                    </span>
                  </div>
                ))}
              </div>
            )}

          <div className="grid grid-cols-1 gap-2">
            {verification.expected_result && (
              <div className="rounded-xl border border-[#1E3A5F] bg-[#071426]/85 p-3">
                <span className="font-mono text-[10px] text-[#60A5FA] uppercase">
                  Expected Result
                </span>
                <pre className="mt-1 max-h-36 overflow-auto font-mono text-[10px] text-[#DBEAFE]">
                  {JSON.stringify(verification.expected_result, null, 2)}
                </pre>
              </div>
            )}
            {verification.actual_result && (
              <div className="rounded-xl border border-[#1E3A5F] bg-[#071426]/85 p-3">
                <span className="font-mono text-[10px] text-[#60A5FA] uppercase">
                  Actual Database & Audit State
                </span>
                <pre className="mt-1 max-h-40 overflow-auto font-mono text-[10px] text-[#DBEAFE]">
                  {JSON.stringify(verification.actual_result, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      ) : (
        !detailLoading && (
          <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-3 text-xs text-[#A9BBD1]">
            No Verification Agent record persisted yet for this execution.
          </div>
        )
      )}
    </div>
  );
}
