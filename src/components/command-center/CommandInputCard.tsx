"use client";

import React, { useState } from "react";
import {
  Play,
  RotateCcw,
  Sparkles,
  Loader2,
  SlidersHorizontal,
} from "lucide-react";
import { MAX_COMMAND_LENGTH } from "@/data/commandCenterData";

interface CommandInputCardProps {
  value: string;
  onChange: (nextValue: string) => void;
  documentId: string;
  onDocumentIdChange: (nextValue: string) => void;
  approvalId: string;
  onApprovalIdChange: (nextValue: string) => void;
  onClear: () => void;
  onSubmit: () => void;
  loading?: boolean;
  textareaRef: React.RefObject<HTMLTextAreaElement | null>;
}

export function CommandInputCard({
  value,
  onChange,
  documentId,
  onDocumentIdChange,
  approvalId,
  onApprovalIdChange,
  onClear,
  onSubmit,
  loading = false,
  textareaRef,
}: CommandInputCardProps) {
  const [showContext, setShowContext] = useState(
    Boolean(documentId || approvalId)
  );
  const charCount = value.length;
  const isOverLimit = charCount > MAX_COMMAND_LENGTH;
  const isEmpty = value.trim().length === 0;

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if ((e.metaKey || e.ctrlKey) && e.key === "Enter" && !isEmpty && !loading) {
      e.preventDefault();
      onSubmit();
    }
  };

  return (
    <section
      aria-label="Command Input"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 sm:p-6 shadow-[0_20px_50px_rgba(7,20,38,0.6)] glow-blue-soft"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
        <div className="flex items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-lg border border-[#3B82F6]/45 bg-[#142B49] text-[#60A5FA]">
            <Sparkles className="w-3.5 h-3.5" />
          </span>
          <label
            htmlFor="nexora-command-input"
            className="text-sm font-semibold text-[#F8FAFC]"
          >
            Enter Administration Command
          </label>
        </div>

        <span
          className={`font-mono text-[11px] ${
            isOverLimit ? "text-red-300 font-semibold" : "text-[#A9BBD1]"
          }`}
        >
          {charCount} / {MAX_COMMAND_LENGTH} chars · Ctrl+Enter to execute
        </span>
      </div>

      <textarea
        ref={textareaRef}
        id="nexora-command-input"
        rows={4}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={handleKeyDown}
        maxLength={MAX_COMMAND_LENGTH + 200}
        placeholder="Example: Show students whose attendance is below 75 percent, Register a new student named Arun in CSE, Find faculty members in CSE..."
        className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426]/90 px-4 py-3 text-sm leading-relaxed text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none focus:ring-2 focus:ring-[#3B82F6]/25 transition-all resize-y"
      />

      {showContext && (
        <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32] p-3.5">
          <div>
            <label
              htmlFor="cmd-document-id"
              className="block font-mono text-[10px] uppercase tracking-wider text-[#60A5FA] mb-1"
            >
              Optional Document ID
            </label>
            <input
              id="cmd-document-id"
              type="text"
              value={documentId}
              onChange={(e) => onDocumentIdChange(e.target.value)}
              placeholder="e.g. DOC-AB12CD34"
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#F8FAFC] placeholder:text-[#A9BBD1]/50 focus:border-[#3B82F6] focus:outline-none"
            />
          </div>
          <div>
            <label
              htmlFor="cmd-approval-id"
              className="block font-mono text-[10px] uppercase tracking-wider text-[#60A5FA] mb-1"
            >
              Optional Approved ID (Replay Approved Request)
            </label>
            <input
              id="cmd-approval-id"
              type="text"
              value={approvalId}
              onChange={(e) => onApprovalIdChange(e.target.value)}
              placeholder="e.g. APR-1234ABCD"
              className="w-full rounded-lg border border-[#1E3A5F] bg-[#071426] px-3 py-1.5 text-xs text-[#F8FAFC] placeholder:text-[#A9BBD1]/50 focus:border-[#3B82F6] focus:outline-none"
            />
          </div>
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={onSubmit}
            disabled={isEmpty || isOverLimit || loading}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] disabled:opacity-50 disabled:cursor-not-allowed px-5 py-2.5 text-sm font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
          >
            {loading ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Executing Pipeline...</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                <span>Run Orchestrator</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={onClear}
            disabled={isEmpty && !documentId && !approvalId}
            className="inline-flex items-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/60 disabled:opacity-40 disabled:cursor-not-allowed px-4 py-2.5 text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Clear</span>
          </button>
        </div>

        <button
          type="button"
          onClick={() => setShowContext((p) => !p)}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:border-[#3B82F6]/60 px-3 py-2 text-xs text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
        >
          <SlidersHorizontal className="w-3.5 h-3.5 text-[#60A5FA]" />
          <span>{showContext ? "Hide Context IDs" : "Attach Doc / Approval ID"}</span>
        </button>
      </div>
    </section>
  );
}
