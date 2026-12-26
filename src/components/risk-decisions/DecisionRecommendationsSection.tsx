"use client";

import React from "react";
import { BrainCircuit, ArrowRight, ShieldCheck } from "lucide-react";
import {
  DecisionRecommendationRecord,
  DecisionStatus,
} from "@/data/riskDecisionsData";

interface DecisionRecommendationsSectionProps {
  decisions: DecisionRecommendationRecord[];
  onSelectDecision: (decision: DecisionRecommendationRecord) => void;
}

const DECISION_STATUS_STYLES: Record<DecisionStatus, string> = {
  "Pending Review": "border-[#3B82F6]/50 bg-[#133058] text-[#93C5FD]",
  "Recommendation Accepted":
    "border-[#60A5FA]/70 bg-[#142B49] text-[#F8FAFC]",
  "Sent for Further Review":
    "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]",
};

export function DecisionRecommendationsSection({
  decisions,
  onSelectDecision,
}: DecisionRecommendationsSectionProps) {
  return (
    <section aria-label="AI Decision Recommendations" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-[#F8FAFC]">
            AI Decision Recommendations
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Evidence-based next-step recommendations. Recommendations require
            human authorization before consequential execution.
          </p>
        </div>

        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#1E3A5F] bg-[#102440] px-3 py-1 font-mono text-[10px] text-[#60A5FA] uppercase">
          <ShieldCheck className="w-3.5 h-3.5" />
          Advisory Only · Human Sign-Off Required
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {decisions.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => onSelectDecision(item)}
            className="group rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 text-left flex flex-col justify-between gap-4 transition-all duration-200 hover:-translate-y-0.5 hover:border-[#3B82F6]/70 hover:bg-[#142B49]/90 hover:shadow-[0_12px_36px_-12px_rgba(59,130,246,0.28)] cursor-pointer"
          >
            <div className="space-y-3">
              {/* Top Row: ID + Status */}
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-semibold text-[#60A5FA]">
                  {item.id}
                </span>
                <span
                  className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[10px] font-medium ${DECISION_STATUS_STYLES[item.status]}`}
                >
                  {item.status}
                </span>
              </div>

              {/* Related Workflow & Recommendation Badge */}
              <div>
                <p className="text-[11px] font-medium text-[#A9BBD1]">
                  {item.relatedWorkflow}
                </p>
                <div className="mt-1.5 inline-flex items-center gap-1.5 rounded-lg border border-[#3B82F6]/45 bg-[#0B1B32] px-2.5 py-1 text-xs font-semibold text-[#93C5FD]">
                  <BrainCircuit className="w-3.5 h-3.5 text-[#60A5FA]" />
                  {item.recommendation}
                </div>
              </div>

              {/* Identified Issue & Supporting Evidence */}
              <p className="text-xs font-medium text-[#F8FAFC] leading-relaxed">
                {item.identifiedIssue}
              </p>

              <div className="rounded-xl border border-[#1E3A5F]/85 bg-[#0B1B32]/80 p-3 space-y-1.5">
                <p className="font-mono text-[10px] uppercase text-[#60A5FA]">
                  Supporting Evidence &amp; Rationale
                </p>
                <p className="text-[11px] text-[#A9BBD1] leading-relaxed">
                  {item.supportingEvidenceSummary}
                </p>
                <p className="text-[11px] text-[#A9BBD1]/90 leading-relaxed">
                  {item.shortExplanation}
                </p>
              </div>
            </div>

            {/* Confidence Score & Inspect CTA */}
            <div className="pt-3 border-t border-[#1E3A5F]/75 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2">
                <span className="text-[11px] text-[#A9BBD1]">Confidence</span>
                <span className="font-mono text-xs font-semibold text-[#60A5FA]">
                  {item.confidenceScore}%
                </span>
              </div>

              <span className="inline-flex items-center gap-1 text-xs font-semibold text-[#60A5FA] group-hover:text-[#93C5FD] transition-colors">
                Review Decision
                <ArrowRight className="w-3.5 h-3.5 transition-transform duration-150 group-hover:translate-x-0.5" />
              </span>
            </div>
          </button>
        ))}
      </div>
    </section>
  );
}
