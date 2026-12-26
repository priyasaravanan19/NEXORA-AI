"use client";

import React from "react";
import { Eye, Play, ShieldAlert } from "lucide-react";
import { DocumentRecord } from "@/lib/types";

interface DocumentsTableProps {
  documents: DocumentRecord[];
  loading?: boolean;
  processingId: string | null;
  onInspect: (doc: DocumentRecord) => void;
  onProcess: (doc: DocumentRecord) => void;
}

export function DocumentsTable({
  documents,
  loading = false,
  processingId,
  onInspect,
  onProcess,
}: DocumentsTableProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
      <div className="px-5 py-4 border-b border-[#1E3A5F] flex items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Uploaded Documents
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Live records persisted in MongoDB Atlas (RBAC-filtered)
          </p>
        </div>
        <span className="font-mono text-[11px] text-[#60A5FA]">
          {documents.length} documents
        </span>
      </div>

      {loading ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          Loading documents from /api/documents...
        </div>
      ) : documents.length === 0 ? (
        <div className="p-6 text-xs text-[#A9BBD1]">
          No accessible documents match your filters. Upload a file above to
          start processing.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/85 text-[11px] font-mono uppercase tracking-wider text-[#A9BBD1]">
                <th className="py-3 px-4 font-medium">Document</th>
                <th className="py-3 px-4 font-medium">Owner / Type</th>
                <th className="py-3 px-4 font-medium">Category</th>
                <th className="py-3 px-4 font-medium">Processing</th>
                <th className="py-3 px-4 font-medium">Validation</th>
                <th className="py-3 px-4 font-medium text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65 text-xs">
              {documents.map((doc) => {
                const name =
                  doc.original_name ||
                  doc.original_filename ||
                  doc.file_name ||
                  doc.document_id;
                const sizeBytes = doc.file_size ?? doc.file_size_bytes;
                const category =
                  doc.classified_category ||
                  doc.document_category ||
                  doc.classification?.category ||
                  doc.document_type ||
                  "PENDING";
                const isProcessing = processingId === doc.document_id;

                return (
                  <tr
                    key={doc.document_id}
                    className="hover:bg-[#142B49]/50 transition-colors"
                  >
                    <td className="py-3.5 px-4 max-w-[240px]">
                      <div className="font-semibold text-[#F8FAFC] truncate">
                        {name}
                      </div>
                      <div className="font-mono text-[10px] text-[#60A5FA]">
                        {doc.document_id}
                        {sizeBytes
                          ? ` · ${(sizeBytes / 1024).toFixed(1)} KB`
                          : ""}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap font-mono text-[11px]">
                      <div className="text-[#F8FAFC]">{doc.owner_id || "—"}</div>
                      <div className="text-[10px] text-[#A9BBD1]">
                        {doc.owner_type || "—"}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <span className="rounded-lg border border-[#1E3A5F] bg-[#0B1B32] px-2 py-0.5 text-[11px] text-[#93C5FD]">
                        {category}
                      </span>
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap font-mono text-[11px]">
                      <span className="text-[#F8FAFC]">
                        {doc.processing_status || "UPLOADED"}
                      </span>
                      {doc.ocr_used && (
                        <span className="ml-1.5 rounded bg-[#142B49] px-1.5 py-0.5 text-[10px] text-[#60A5FA]">
                          OCR
                        </span>
                      )}
                    </td>
                    <td className="py-3.5 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        <span className="rounded-full border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-0.5 font-mono text-[10px] text-[#DBEAFE]">
                          {doc.validation_status || "PENDING"}
                        </span>
                        {(doc.human_review_required ||
                          doc.prompt_injection_detected ||
                          String(doc.status || "").toUpperCase() === "NEEDS_REVIEW") && (
                          <span
                            title="Human review recommended"
                            className="text-amber-300"
                          >
                            <ShieldAlert className="w-3.5 h-3.5" />
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-3.5 px-4 text-right whitespace-nowrap space-x-2">
                      <button
                        type="button"
                        disabled={isProcessing}
                        onClick={() => onProcess(doc)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] hover:border-[#3B82F6]/60 disabled:opacity-50 px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
                      >
                        <Play className="w-3 h-3 text-[#60A5FA]" />
                        <span>{isProcessing ? "Running..." : "Process"}</span>
                      </button>

                      <button
                        type="button"
                        onClick={() => onInspect(doc)}
                        className="inline-flex items-center gap-1 rounded-lg border border-[#3B82F6]/50 bg-[#142B49] hover:bg-[#19355B] px-2.5 py-1 text-[11px] font-medium text-[#F8FAFC] cursor-pointer"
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
