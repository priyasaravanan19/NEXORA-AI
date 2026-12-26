"use client";

import React, { useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Cpu,
  FileText,
  HelpCircle,
  Lock,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { OrchestratorRunResponse } from "@/lib/types";

interface CommandPreviewPanelsProps {
  commandText: string;
  result: OrchestratorRunResponse;
  onResubmitClarified: (clarifiedCommand: string) => void;
  onReuseWithApproval: (approvalId: string) => void;
  loading?: boolean;
}

function getStatusMeta(status: string) {
  const s = status.toUpperCase();
  switch (s) {
    case "COMPLETED_VERIFIED":
    case "COMPLETED":
      return {
        label: "Completed & Independently Verified",
        badgeClass: "border-[#3B82F6]/65 bg-[#142B49] text-[#93C5FD]",
        bannerClass: "border-[#3B82F6]/55 bg-[#142B49]/95",
        icon: CheckCircle2,
        iconClass: "text-[#60A5FA]",
      };
    case "PENDING":
      return {
        label: "Pending Human Approval",
        badgeClass: "border-amber-400/55 bg-amber-950/35 text-amber-200",
        bannerClass: "border-amber-400/45 bg-amber-950/25",
        icon: Clock,
        iconClass: "text-amber-300",
      };
    case "NEEDS_CLARIFICATION":
      return {
        label: "Clarification Required",
        badgeClass: "border-sky-400/55 bg-sky-950/35 text-sky-200",
        bannerClass: "border-sky-400/45 bg-sky-950/25",
        icon: HelpCircle,
        iconClass: "text-sky-300",
      };
    case "NEEDS_REVIEW":
    case "COMPLETED_UNVERIFIED":
      return {
        label:
          s === "COMPLETED_UNVERIFIED"
            ? "Completed Unverified (Review Required)"
            : "Needs Human Review",
        badgeClass: "border-amber-400/55 bg-amber-950/35 text-amber-200",
        bannerClass: "border-amber-400/45 bg-amber-950/25",
        icon: AlertTriangle,
        iconClass: "text-amber-300",
      };
    case "BACK_TO_ORCHESTRATOR":
      return {
        label: "Returned for Revision",
        badgeClass: "border-[#3B82F6]/50 bg-[#102440] text-[#DBEAFE]",
        bannerClass: "border-[#3B82F6]/45 bg-[#102440]",
        icon: AlertTriangle,
        iconClass: "text-[#60A5FA]",
      };
    case "BLOCKED":
    case "REJECTED":
      return {
        label: s === "REJECTED" ? "Rejected by Approver" : "Blocked by Security Policy",
        badgeClass: "border-red-400/55 bg-red-950/40 text-red-200",
        bannerClass: "border-red-400/45 bg-red-950/30",
        icon: Lock,
        iconClass: "text-red-300",
      };
    default:
      return {
        label: `Failed (${s})`,
        badgeClass: "border-red-400/55 bg-red-950/40 text-red-200",
        bannerClass: "border-red-400/45 bg-red-950/30",
        icon: XCircle,
        iconClass: "text-red-300",
      };
  }
}

export function CommandPreviewPanels({
  commandText,
  result,
  onResubmitClarified,
  onReuseWithApproval,
  loading = false,
}: CommandPreviewPanelsProps) {
  const [clarifiedInput, setClarifiedInput] = useState(commandText);
  const statusUpper = String(result.workflow_status || "UNKNOWN").toUpperCase();
  const meta = getStatusMeta(statusUpper);
  const BannerIcon = meta.icon;

  const nlu = result.nlu_result ?? {};
  const cap = result.capability_result ?? {};
  const plan = result.planning_result ?? {};
  const risk = result.risk_result ?? {};
  const decision = result.decision_result ?? {};
  const approval = result.approval_result ?? {};
  const exec = result.execution_result ?? {};
  const ver = result.verification_result ?? {};
  const docIntel = result.document_intelligence_result;

  const clarificationPrompt =
    (nlu.clarification_question as string | undefined) ||
    (cap.assistant_reply as string | undefined) ||
    (typeof result.response === "string"
      ? result.response
      : (result.response as Record<string, unknown> | undefined)?.message as
          | string
          | undefined) ||
    result.error ||
    "Please clarify missing details so the orchestrator can execute safely.";

  const responsePayload =
    result.response && typeof result.response === "object"
      ? (result.response as Record<string, unknown>)
      : null;

  const summaryMessage =
    result.error ||
    (typeof result.response === "string"
      ? result.response
      : (responsePayload?.message as string | undefined)) ||
    exec.message ||
    approval.message ||
    decision.decision_reason ||
    ver.failure_reason ||
    `Workflow finished with status ${statusUpper}.`;

  const planSteps: string[] = Array.isArray(plan.steps)
    ? plan.steps.map(String)
    : Array.isArray(plan.execution_steps)
    ? plan.execution_steps.map((s) =>
        typeof s === "string"
          ? s
          : String((s as Record<string, unknown>).description || JSON.stringify(s))
      )
    : [];

  return (
    <section
      aria-label="Orchestrator Workflow Output"
      className="space-y-4"
    >
      {/* Status Banner (strictly honors non-success states) */}
      <div
        className={`rounded-2xl border p-5 space-y-3 ${meta.bannerClass}`}
        role="status"
      >
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-start gap-3 min-w-0">
            <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#071426]/80">
              <BannerIcon className={`w-5 h-5 ${meta.iconClass}`} />
            </span>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <span
                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-semibold ${meta.badgeClass}`}
                >
                  {statusUpper}
                </span>
                <span className="font-mono text-[11px] text-[#A9BBD1]">
                  {result.command_id}
                </span>
              </div>
              <h2 className="mt-1.5 text-base font-bold text-[#F8FAFC]">
                {meta.label}
              </h2>
              <p className="mt-1 text-xs sm:text-sm text-[#F8FAFC]/90 leading-relaxed">
                {String(summaryMessage)}
              </p>
            </div>
          </div>

          <div className="text-right font-mono text-[11px] text-[#A9BBD1] shrink-0">
            <div>Success Flag: {String(Boolean(result.success))}</div>
            {ver.verification_id && <div>Ver: {ver.verification_id}</div>}
          </div>
        </div>

        {/* NEEDS_CLARIFICATION Inline Resubmission */}
        {(statusUpper === "NEEDS_CLARIFICATION" ||
          statusUpper === "BACK_TO_ORCHESTRATOR") && (
          <div className="rounded-xl border border-[#1E3A5F] bg-[#071426]/85 p-4 space-y-3">
            <p className="text-xs text-[#DBEAFE] font-medium">
              {String(clarificationPrompt)}
            </p>
            {(() => {
              const missingParams =
                (Array.isArray(nlu.missing_parameters) &&
                nlu.missing_parameters.length > 0
                  ? nlu.missing_parameters
                  : Array.isArray(nlu.missing_information)
                  ? nlu.missing_information
                  : []) as string[];
              return (
                missingParams.length > 0 && (
                  <p className="font-mono text-[11px] text-[#A9BBD1]">
                    Missing parameters: {missingParams.join(", ")}
                  </p>
                )
              );
            })()}
            <div className="flex flex-col sm:flex-row gap-2.5">
              <input
                type="text"
                value={clarifiedInput}
                onChange={(e) => setClarifiedInput(e.target.value)}
                aria-label="Corrected or clarified command"
                className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2 text-xs text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
              />
              <button
                type="button"
                disabled={loading || !clarifiedInput.trim()}
                onClick={() => onResubmitClarified(clarifiedInput)}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] disabled:opacity-50 px-4 py-2 text-xs font-semibold text-[#F8FAFC] cursor-pointer shrink-0"
              >
                <span>Resubmit Command</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}

        {/* PENDING Approval Callout */}
        {statusUpper === "PENDING" && approval.approval_id && (
          <div className="rounded-xl border border-[#1E3A5F] bg-[#071426]/85 p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div>
              <span className="font-mono text-[#60A5FA]">
                Approval ID: {approval.approval_id}
              </span>
              <p className="text-[#A9BBD1] mt-0.5">
                Operation was NOT executed. Have an authorized second approver
                approve this request on the Approvals page, then attach it here
                or click Reuse Approved ID.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onReuseWithApproval(String(approval.approval_id))}
                className="rounded-xl border border-[#3B82F6]/50 bg-[#142B49] hover:bg-[#19355B] px-3 py-1.5 font-medium text-[#F8FAFC] cursor-pointer"
              >
                Attach Approval ID
              </button>
              <Link
                href="/approvals"
                className="inline-flex items-center gap-1 rounded-xl bg-[#2563EB] hover:bg-[#3B82F6] px-3 py-1.5 font-semibold text-[#F8FAFC]"
              >
                <span>Go to Approvals</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        )}
      </div>

      {/* Multi-Agent Telemetry Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {/* 1. NLU & Capability */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC] flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#60A5FA]" />
              <span>NLU & Planning Agents</span>
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              {nlu.module || "Unclassified"}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                Intent / Action
              </span>
              <p className="mt-0.5 font-semibold text-[#F8FAFC] truncate">
                {String(
                  nlu.action ||
                    (Array.isArray(nlu.requested_actions) &&
                    nlu.requested_actions.length > 0
                      ? nlu.requested_actions.join(", ")
                      : "") ||
                    nlu.intent ||
                    "—"
                )}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                Action Type
              </span>
              <p className="mt-0.5 font-semibold text-[#60A5FA]">
                {String(nlu.action_type || plan.action_type || "—")}
              </p>
            </div>
          </div>

          {(() => {
            const params =
              nlu.parameters && Object.keys(nlu.parameters).length > 0
                ? nlu.parameters
                : Array.isArray(nlu.entities) && nlu.entities.length > 0
                ? Object.fromEntries(
                    nlu.entities.map((ent, idx) => [
                      String(ent.name || `entity_${idx + 1}`),
                      ent.value,
                    ])
                  )
                : null;
            return (
              params && (
                <div className="rounded-xl border border-[#1E3A5F] bg-[#071426]/80 p-3">
                  <span className="font-mono text-[10px] text-[#60A5FA] uppercase">
                    Extracted Parameters
                  </span>
                  <pre className="mt-1.5 text-[11px] font-mono text-[#DBEAFE] overflow-x-auto">
                    {JSON.stringify(params, null, 2)}
                  </pre>
                </div>
              )
            );
          })()}

          {planSteps.length > 0 && (
            <div className="space-y-1.5">
              <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                Execution Plan Steps
              </span>
              <ol className="space-y-1 text-xs text-[#A9BBD1]">
                {planSteps.map((step, idx) => (
                  <li key={`${step}-${idx}`} className="flex gap-2">
                    <span className="font-mono text-[#60A5FA]">{idx + 1}.</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>

        {/* 2. Risk, Decision & Approval */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC] flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-[#60A5FA]" />
              <span>Risk, Decision & Human Approval</span>
            </h3>
            <span className="font-mono text-[10px] text-[#93C5FD]">
              {String(risk.risk_level || "LOW")} RISK
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 text-xs">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                Risk Level
              </span>
              <p className="mt-0.5 font-semibold text-[#F8FAFC]">
                {String(risk.risk_level || "—")}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                Decision
              </span>
              <p className="mt-0.5 font-semibold text-[#60A5FA] truncate">
                {String(decision.decision || "—")}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1] uppercase">
                Approval
              </span>
              <p className="mt-0.5 font-semibold text-[#F8FAFC] truncate">
                {String(
                  approval.approval_status ||
                    (decision.approval_required ? "REQUIRED" : "NOT REQUIRED")
                )}
              </p>
            </div>
          </div>

          {decision.decision_reason && (
            <p className="text-xs text-[#A9BBD1] rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32] p-3">
              {String(decision.decision_reason)}
            </p>
          )}

          {docIntel && (
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-3 text-xs space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-[#F8FAFC]">
                <FileText className="w-3.5 h-3.5 text-[#60A5FA]" />
                <span>Document Intelligence Attached</span>
              </div>
              <p className="text-[11px] text-[#A9BBD1]">
                Status: {String(docIntel.processing_status || docIntel.validation_status || "Included")}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* 3. Execution & Verification Panel */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3">
          <h3 className="text-sm font-semibold text-[#F8FAFC]">
            Execution Agent Output
          </h3>
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                EXECUTION ID
              </span>
              <p className="mt-0.5 font-mono text-[#60A5FA] truncate">
                {String(exec.execution_id || "—")}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                STATUS · AUDIT
              </span>
              <p className="mt-0.5 font-mono text-[#F8FAFC] truncate">
                {String(exec.status || "NOT RUN")} · {String(exec.audit_status || "—")}
              </p>
            </div>
          </div>

          {(exec.payload || exec.result || responsePayload) && (
            <div className="rounded-xl border border-[#1E3A5F] bg-[#071426]/85 p-3">
              <span className="font-mono text-[10px] text-[#60A5FA] uppercase">
                Structured Response Data
              </span>
              <pre className="mt-1.5 max-h-56 overflow-auto text-[11px] font-mono text-[#DBEAFE]">
                {JSON.stringify(
                  exec.payload ?? exec.result ?? responsePayload,
                  null,
                  2
                )}
              </pre>
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC] flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-[#60A5FA]" />
              <span>Independent Verification Agent</span>
            </h3>
            <span className="font-mono text-[11px] text-[#93C5FD]">
              {String(ver.verification_status || "NOT VERIFIED")}
            </span>
          </div>

          <div className="grid grid-cols-3 gap-2 text-xs">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                DB STATE
              </span>
              <p className="mt-0.5 font-semibold text-[#F8FAFC]">
                {ver.database_verified === undefined
                  ? "—"
                  : ver.database_verified
                  ? "VERIFIED"
                  : "FAILED"}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                AUDIT LOG
              </span>
              <p className="mt-0.5 font-semibold text-[#F8FAFC]">
                {ver.audit_verified === undefined
                  ? "—"
                  : ver.audit_verified
                  ? "VERIFIED"
                  : "FAILED"}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5">
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                APPROVAL
              </span>
              <p className="mt-0.5 font-semibold text-[#F8FAFC]">
                {ver.approval_verified === undefined
                  ? "—"
                  : ver.approval_verified
                  ? "VERIFIED"
                  : "N/A / FAIL"}
              </p>
            </div>
          </div>

          {Array.isArray(ver.discrepancies) && ver.discrepancies.length > 0 && (
            <div className="rounded-xl border border-red-400/40 bg-red-950/30 p-3 text-xs text-red-200 space-y-1">
              <div className="font-semibold">Discrepancies Detected:</div>
              <ul className="list-disc pl-4 space-y-0.5">
                {ver.discrepancies.map((d, i) => (
                  <li key={`${d}-${i}`}>{d}</li>
                ))}
              </ul>
            </div>
          )}

          {Array.isArray(ver.checks_performed) &&
            ver.checks_performed.length > 0 && (
              <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                {ver.checks_performed.map((chk, idx) => (
                  <div
                    key={`${chk.check_name}-${idx}`}
                    className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] px-3 py-2 text-[11px] flex items-start justify-between gap-2"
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
        </div>
      </div>
    </section>
  );
}
