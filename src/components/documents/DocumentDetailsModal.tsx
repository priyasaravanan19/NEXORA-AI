"use client";

import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  ShieldAlert,
  Trash2,
  X,
} from "lucide-react";
import {
  DocumentExtractionRecord,
  DocumentRecord,
  DocumentValidationRecord,
} from "@/lib/types";

interface DocumentDetailsModalProps {
  document: DocumentRecord | null;
  extraction: DocumentExtractionRecord | null;
  validation: DocumentValidationRecord | null;
  loadingDetails: boolean;
  canDelete: boolean;
  onClose: () => void;
  onProcess: (doc: DocumentRecord) => Promise<void>;
  onDelete: (
    doc: DocumentRecord,
    approvalId: string,
    approvalCommand: string
  ) => Promise<void>;
  onRequestDeleteApproval: (doc: DocumentRecord) => Promise<void>;
}

export function DocumentDetailsModal({
  document,
  extraction,
  validation,
  loadingDetails,
  canDelete,
  onClose,
  onProcess,
  onDelete,
  onRequestDeleteApproval,
}: DocumentDetailsModalProps) {
  const [approvalId, setApprovalId] = useState("");
  const [approvalCmd, setApprovalCmd] = useState(() =>
    document ? `Delete document ${document.document_id}` : ""
  );
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!document) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [document, onClose]);

  if (!document) return null;

  const extractedFields = extraction?.extracted_fields || {};
  const missingFields =
    validation?.missing_required_fields ||
    extraction?.missing_fields ||
    document.missing_fields ||
    [];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="doc-detail-modal-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 space-y-5 shadow-[0_24px_80px_rgba(7,20,38,0.95)]"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 pb-3 border-b border-[#1E3A5F]">
          <div className="min-w-0">
            <span className="font-mono text-xs text-[#60A5FA]">
              {document.document_id} · {document.file_hash?.slice(0, 16)}...
            </span>
            <h2
              id="doc-detail-modal-title"
              className="mt-1 text-lg font-bold text-[#F8FAFC] truncate"
            >
              {document.original_name ||
                document.original_filename ||
                document.file_name ||
                document.document_id}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
            aria-label="Close document details"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {loadingDetails && (
          <div className="flex items-center gap-2 text-xs text-[#93C5FD]">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Loading extraction & validation telemetry...</span>
          </div>
        )}

        {(document.human_review_required ||
          validation?.human_review_required) && (
          <div className="rounded-xl border border-amber-400/45 bg-amber-950/30 p-3.5 text-xs text-amber-200 flex items-start gap-2.5">
            <ShieldAlert className="w-4 h-4 shrink-0 text-amber-300 mt-0.5" />
            <span>
              <strong>Human Review Required:</strong> Missing required fields,
              low confidence, or validation conflict detected. No database
              record will be mutated automatically without approval.
            </span>
          </div>
        )}

        {(extraction?.prompt_injection_detected ||
          (extraction?.injection_signals_detected?.length || 0) > 0) && (
          <div className="rounded-xl border border-red-400/45 bg-red-950/35 p-3.5 text-xs text-red-200 flex items-start gap-2.5">
            <AlertTriangle className="w-4 h-4 shrink-0 text-red-300 mt-0.5" />
            <span>
              <strong>Prompt-Injection Indicators Quarantined:</strong>{" "}
              Embedded directive strings inside this file were ignored safely.
            </span>
          </div>
        )}

        {/* Classification & Processing Metadata */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3">
            <span className="font-mono text-[10px] text-[#A9BBD1]">
              CLASSIFICATION
            </span>
            <p className="mt-1 font-semibold text-[#F8FAFC]">
              {extraction?.classification?.category ||
                extraction?.document_category ||
                document.classified_category ||
                document.document_category ||
                "UNCLASSIFIED"}
            </p>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3">
            <span className="font-mono text-[10px] text-[#A9BBD1]">
              PROCESSING
            </span>
            <p className="mt-1 font-semibold text-[#60A5FA]">
              {document.processing_status || "UPLOADED"}
            </p>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3">
            <span className="font-mono text-[10px] text-[#A9BBD1]">
              VALIDATION
            </span>
            <p className="mt-1 font-semibold text-[#F8FAFC]">
              {validation?.validation_status ||
                document.validation_status ||
                "PENDING"}
            </p>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3">
            <span className="font-mono text-[10px] text-[#A9BBD1]">
              OCR / AI
            </span>
            <p className="mt-1 font-mono text-[#F8FAFC]">
              {extraction?.ocr_used || document.ocr_used ? "OCR ON" : "TEXT"}{" "}
              {extraction?.ai_status ? `· ${extraction.ai_status}` : ""}
            </p>
          </div>
        </div>

        {/* Extracted Fields Table */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider font-mono text-[#60A5FA]">
              Extracted Information (with Confidence & Source Page)
            </h3>
            <button
              type="button"
              onClick={async () => {
                setBusy(true);
                await onProcess(document);
                setBusy(false);
              }}
              disabled={busy}
              className="rounded-lg border border-[#3B82F6]/50 bg-[#142B49] hover:bg-[#19355B] px-2.5 py-1 text-[11px] font-medium text-[#F8FAFC] cursor-pointer"
            >
              Re-Run Processing
            </button>
          </div>

          {Object.keys(extractedFields).length === 0 ? (
            <p className="text-xs text-[#A9BBD1]">
              No structured fields extracted yet. Run Document Processing to
              extract fields.
            </p>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
              {Object.entries(extractedFields).map(([key, info]) => {
                const val =
                  info && typeof info === "object" && "value" in info
                    ? info.value
                    : info;
                const conf =
                  info && typeof info === "object" && "confidence" in info
                    ? info.confidence
                    : undefined;
                const page =
                  info && typeof info === "object" && "source_page" in info
                    ? info.source_page
                    : undefined;
                return (
                  <div
                    key={key}
                    className="rounded-lg border border-[#1E3A5F] bg-[#071426] p-2.5"
                  >
                    <div className="flex items-center justify-between text-[10px] font-mono text-[#A9BBD1]">
                      <span>{key}</span>
                      <span>
                        {conf !== undefined
                          ? `${Math.round(Number(conf) * 100)}% conf`
                          : ""}
                        {page ? ` · p.${page}` : ""}
                      </span>
                    </div>
                    <p className="mt-1 font-medium text-[#F8FAFC] break-words">
                      {String(val ?? "—")}
                    </p>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Missing Fields & Validation Issues */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-2">
            <h3 className="font-mono text-[10px] uppercase text-[#60A5FA]">
              Missing Required Fields
            </h3>
            {missingFields.length === 0 ? (
              <div className="flex items-center gap-1.5 text-[#A9BBD1]">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#60A5FA]" />
                <span>All expected fields present.</span>
              </div>
            ) : (
              <ul className="list-disc pl-4 text-amber-200 space-y-0.5">
                {missingFields.map((f) => (
                  <li key={f}>{f}</li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-4 space-y-2">
            <h3 className="font-mono text-[10px] uppercase text-[#60A5FA]">
              Validation Issues & Warnings
            </h3>
            {(validation?.issues?.length || 0) === 0 &&
            (validation?.warnings?.length || 0) === 0 &&
            (validation?.inconsistencies?.length || 0) === 0 ? (
              <p className="text-[#A9BBD1]">No validation conflicts raised.</p>
            ) : (
              <ul className="list-disc pl-4 text-red-200 space-y-0.5">
                {[
                  ...(validation?.issues ?? []),
                  ...(validation?.warnings ?? []),
                  ...(validation?.inconsistencies ?? []),
                ].map((item, i) => {
                  const msg =
                    typeof item === "string"
                      ? item
                      : `[${item.severity || "ISSUE"}${
                          item.code ? `/${item.code}` : ""
                        }] ${item.message || JSON.stringify(item)}`;
                  return <li key={`${msg}-${i}`}>{msg}</li>;
                })}
              </ul>
            )}
          </div>
        </div>

        {/* Approval-Gated Document Delete */}
        {canDelete && (
          <div className="rounded-xl border border-red-400/35 bg-red-950/20 p-4 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-red-200">
                Approval-Gated Deletion (DELETE /api/documents/
                {document.document_id})
              </span>
              <button
                type="button"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  await onRequestDeleteApproval(document);
                  setBusy(false);
                }}
                className="rounded-lg border border-[#3B82F6]/50 bg-[#142B49] hover:bg-[#19355B] px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
              >
                Create Approval Request
              </button>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              <input
                type="text"
                value={approvalId}
                onChange={(e) => setApprovalId(e.target.value)}
                placeholder="Approved X-Approval-Id (e.g. APR-...)"
                className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#F8FAFC]"
              />
              <input
                type="text"
                value={approvalCmd}
                onChange={(e) => setApprovalCmd(e.target.value)}
                placeholder="Exact bound approval command"
                className="rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#F8FAFC]"
              />
            </div>
            <button
              type="button"
              disabled={busy || !approvalId.trim()}
              onClick={async () => {
                setBusy(true);
                await onDelete(document, approvalId.trim(), approvalCmd.trim());
                setBusy(false);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-red-400/50 bg-red-950/45 hover:bg-red-950/75 disabled:opacity-45 px-3.5 py-2 font-semibold text-red-200 cursor-pointer"
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Delete Document with Approval</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
