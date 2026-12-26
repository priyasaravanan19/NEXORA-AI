"use client";

import React, { useEffect } from "react";
import { AlertCircle, X } from "lucide-react";
import { WorkflowRecord } from "@/data/workflowsData";

interface DeleteConfirmModalProps {
  workflow: WorkflowRecord | null;
  onCancel: () => void;
  onConfirm: () => void;
}

export function DeleteConfirmModal({
  workflow,
  onCancel,
  onConfirm,
}: DeleteConfirmModalProps) {
  useEffect(() => {
    if (!workflow) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCancel();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [workflow, onCancel]);

  if (!workflow) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-wf-title"
      onClick={onCancel}
    >
      <div
        className="relative w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onCancel}
          className="absolute top-4 right-4 flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
          aria-label="Close confirmation"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#60A5FA]/50 bg-[#142B49] text-[#93C5FD]">
            <AlertCircle className="w-5 h-5" />
          </div>
          <div>
            <h2 id="delete-wf-title" className="text-lg font-bold text-[#F8FAFC]">
              Delete Workflow
            </h2>
            <p className="font-mono text-[11px] text-[#60A5FA]">
              {workflow.id}
            </p>
          </div>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-[#A9BBD1]">
          Are you sure you want to remove{" "}
          <span className="font-semibold text-[#F8FAFC]">{workflow.name}</span>{" "}
          from your workflow list? This updates local frontend state only.
        </p>

        <div className="mt-6 flex items-center justify-end gap-3">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-4 py-2 text-xs sm:text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="rounded-xl border border-[#60A5FA]/70 bg-[#1D4ED8]/45 hover:bg-[#2563EB]/65 px-4 py-2 text-xs sm:text-sm font-semibold text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Confirm Delete
          </button>
        </div>
      </div>
    </div>
  );
}
