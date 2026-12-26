"use client";

import React, { useEffect } from "react";
import {
  X,
  BrainCircuit,
  CheckCircle2,
  ShieldCheck,
  Scale,
  ArrowRight,
  Info,
} from "lucide-react";
import {
  DecisionRecommendationRecord,
  DecisionStatus,
} from "@/data/riskDecisionsData";

interface DecisionDetailsModalProps {
  decision: DecisionRecommendationRecord | null;
  onClose: () => void;
  onAcceptRecommendation: (id: string) => void;
  onSendForFurtherReview: (id: string) => void;
}

const STATUS_BADGE: Record<DecisionStatus, string> = {
  "Pending Review": "border-[#3B82F6]/50 bg-[#133058] text-[#93C5FD]",
  "Recommendation Accepted":
    "border-[#60A5FA]/70 bg-[#142B49] text-[#F8FAFC]",
  "Sent for Further Review":
    "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]",
};

export function DecisionDetailsModal({
  decision,
  onClose,
  onAcceptRecommendation,
  onSendForFurtherReview,
}: DecisionDetailsModalProps) {
  useEffect(() => {
    if (!decision) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [decision, onClose]);

  if (!decision) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="decision-detail-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 sm:p-7 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft space-y-5"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-[#1E3A5F]">
          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="font-mono text-xs font-semibold text-[#60A5FA]">
                {decision.id}
              </span>
              <span
                className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${STATUS_BADGE[decision.status]}`}
              >
                {decision.status}
              </span>
              <span className="font-mono text-xs text-[#A9BBD1]">
                Confidence: {decision.confidenceScore}%
              </span>
            </div>

            <h2
              id="decision-detail-title"
              className="mt-2 text-lg sm:text-xl font-bold text-[#F8FAFC]"
            >
              {decision.recommendation} — {decision.relatedWorkflow}
            </h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 transition-colors cursor-pointer"
            aria-label="Close decision details"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Decision Summary & Problem Identified */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
            <div className="flex items-center gap-2 mb-2">
              <BrainCircuit className="w-4 h-4 text-[#60A5FA]" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA]">
                Decision Summary
              </h3>
            </div>
            <p className="text-xs sm:text-sm text-[#F8FAFC] leading-relaxed">
              {decision.summary}
            </p>
          </div>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-2">
              Problem Identified
            </h3>
            <p className="text-xs sm:text-sm text-[#A9BBD1] leading-relaxed">
              {decision.identifiedIssue}
            </p>
            <p className="mt-2.5 font-mono text-[11px] text-[#93C5FD]">
              {decision.riskAssessmentSummary}
            </p>
          </div>
        </div>

        {/* Evidence Considered & Relevant Business Rules */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-2.5">
              Evidence Considered
            </h3>
            <ul className="space-y-2">
              {decision.evidenceConsidered.map((ev) => (
                <li
                  key={ev}
                  className="flex items-start gap-2 text-xs text-[#A9BBD1] leading-relaxed"
                >
                  <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-[#60A5FA] mt-0.5" />
                  <span>{ev}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
            <div className="flex items-center gap-2 mb-2.5">
              <Scale className="w-4 h-4 text-[#60A5FA]" />
              <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA]">
                Relevant Business Rules
              </h3>
            </div>
            <ul className="space-y-2">
              {decision.businessRules.map((rule) => (
                <li
                  key={rule}
                  className="flex items-start gap-2 text-xs text-[#A9BBD1] leading-relaxed"
                >
                  <ArrowRight className="w-3.5 h-3.5 shrink-0 text-[#60A5FA] mt-0.5" />
                  <span>{rule}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Recommended Next Action & Explanation */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4 space-y-3">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA]">
              Recommended Next Action
            </h3>
            <p className="mt-1 text-xs sm:text-sm font-medium text-[#F8FAFC] leading-relaxed">
              {decision.recommendedNextAction}
            </p>
          </div>

          <div className="pt-3 border-t border-[#1E3A5F]/75">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA]">
              Explanation of the Recommendation
            </h3>
            <p className="mt-1 text-xs sm:text-sm text-[#A9BBD1] leading-relaxed">
              {decision.detailedExplanation}
            </p>
          </div>
        </div>

        {/* Mandatory Human Governance Safeguard */}
        <div className="rounded-xl border border-[#3B82F6]/45 bg-[#142B49]/80 p-4 flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 shrink-0 text-[#60A5FA] mt-0.5" />
          <div className="text-xs leading-relaxed text-[#A9BBD1]">
            <p className="font-semibold text-[#F8FAFC]">
              Human Authorization Remains Mandatory
            </p>
            <p className="mt-0.5">
              Accepting an AI recommendation records your review preference in
              frontend state only and does not automatically approve a
              scholarship, financial transaction, or other consequential action.
              Final sign-off remains with the authorized human reviewer.
            </p>
          </div>
        </div>

        {/* Actions */}
        <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-[#A9BBD1]">
            <Info className="w-3.5 h-3.5 shrink-0 text-[#60A5FA]" />
            <span>Updates frontend decision state; no backend connected.</span>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => onSendForFurtherReview(decision.id)}
              className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-4 py-2.5 text-xs font-semibold text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
            >
              Send for Further Review
            </button>
            <button
              type="button"
              onClick={() => onAcceptRecommendation(decision.id)}
              className="rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-4 py-2.5 text-xs font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
            >
              Accept Recommendation
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
