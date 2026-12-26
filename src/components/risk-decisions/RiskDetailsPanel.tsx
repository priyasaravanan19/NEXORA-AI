"use client";

import React, { useEffect } from "react";
import { X, ShieldAlert, Cpu, FileSearch, Info } from "lucide-react";
import { RiskAssessmentRecord, RiskPriority } from "@/data/riskDecisionsData";

interface RiskDetailsPanelProps {
  record: RiskAssessmentRecord | null;
  onClose: () => void;
}

const PRIORITY_BADGE: Record<RiskPriority, string> = {
  Critical: "border-[#93C5FD]/75 bg-[#1D4ED8]/35 text-[#F8FAFC]",
  High: "border-[#60A5FA]/60 bg-[#142B49] text-[#93C5FD]",
  Medium: "border-[#3B82F6]/45 bg-[#133058] text-[#60A5FA]",
  Low: "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]",
};

export function RiskDetailsPanel({ record, onClose }: RiskDetailsPanelProps) {
  useEffect(() => {
    if (!record) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [record, onClose]);

  if (!record) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-[#071426]/80 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="risk-details-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-2xl h-full overflow-y-auto border-l border-[#1E3A5F] bg-[#0B1B32] p-6 sm:p-7 shadow-[-24px_0_80px_rgba(7,20,38,0.95)] space-y-5"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-[#1E3A5F]">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="font-mono text-xs font-semibold text-[#60A5FA]">
                {record.id}
              </span>
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${PRIORITY_BADGE[record.priority]}`}
              >
                {record.priority} Priority
              </span>
            </div>
            <h2
              id="risk-details-title"
              className="mt-2 text-lg sm:text-xl font-bold text-[#F8FAFC]"
            >
              {record.workflow}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 transition-colors cursor-pointer"
            aria-label="Close risk details"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Risk Information */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4 space-y-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA]">
            Risk Information
          </h3>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
            <div className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] p-3">
              <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                Risk ID
              </p>
              <p className="mt-1 font-mono font-semibold text-[#F8FAFC]">
                {record.id}
              </p>
            </div>
            <div className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] p-3">
              <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                Risk Category
              </p>
              <p className="mt-1 font-semibold text-[#F8FAFC]">
                {record.category}
              </p>
            </div>
            <div className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] p-3">
              <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                Detection Date
              </p>
              <p className="mt-1 font-mono font-semibold text-[#F8FAFC]">
                {record.date}
              </p>
            </div>
          </div>

          {/* Score 0-100 Meter */}
          <div className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] p-3.5">
            <div className="flex items-center justify-between text-xs mb-2">
              <span className="text-[#A9BBD1]">Risk Score (0–100)</span>
              <span className="font-mono font-bold text-[#60A5FA]">
                {record.score} / 100
              </span>
            </div>
            <div className="h-2 w-full rounded-full bg-[#102440] overflow-hidden">
              <div
                className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#93C5FD]"
                style={{ width: `${record.score}%` }}
              />
            </div>
          </div>
        </div>

        {/* Detected Issue */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
          <div className="flex items-center gap-2 mb-2">
            <ShieldAlert className="w-4 h-4 text-[#60A5FA]" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F8FAFC]">
              Detected Issue
            </h3>
          </div>
          <p className="text-sm text-[#F8FAFC] leading-relaxed">
            {record.detectedIssue}
          </p>
        </div>

        {/* Supporting Evidence */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4 space-y-3">
          <div className="flex items-center gap-2">
            <FileSearch className="w-4 h-4 text-[#60A5FA]" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F8FAFC]">
              Supporting Evidence
            </h3>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {record.supportingEvidence.map((item) => (
              <div
                key={item.label}
                className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] px-3.5 py-2.5"
              >
                <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                  {item.label}
                </p>
                <p className="mt-1 text-xs font-medium text-[#F8FAFC]">
                  {item.value}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Risk Explanation */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-2">
            Risk Explanation
          </h3>
          <p className="text-xs sm:text-sm text-[#A9BBD1] leading-relaxed">
            {record.riskExplanation}
          </p>
        </div>

        {/* Recommended Action & Related Agent */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="rounded-xl border border-[#3B82F6]/45 bg-[#142B49]/75 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-1.5">
              Recommended Action
            </h3>
            <p className="text-xs text-[#F8FAFC] leading-relaxed">
              {record.recommendedAction}
            </p>
          </div>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4 flex flex-col justify-between">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-[#60A5FA]" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA]">
                Related Agent
              </h3>
            </div>
            <p className="mt-2 text-sm font-semibold text-[#F8FAFC]">
              {record.relatedAgent}
            </p>
            <p className="mt-1 text-[11px] text-[#A9BBD1]">
              Flagged during pre-approval screening
            </p>
          </div>
        </div>

        {/* Footer */}
        <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-[#A9BBD1]">
            <Info className="w-3.5 h-3.5 shrink-0 text-[#60A5FA]" />
            <span>
              Prepared for future Risk Assessment Agent &amp; Approvals backend
              integration.
            </span>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="self-end sm:self-auto rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-5 py-2 text-xs sm:text-sm font-medium text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
