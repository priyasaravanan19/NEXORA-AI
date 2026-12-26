import React from "react";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  XCircle,
} from "lucide-react";

interface HistoryStatsGridProps {
  totalExecutions: number;
  verifiedCount: number;
  needsReviewOrPartialCount: number;
  failedCount: number;
}

export function HistoryStatsGrid({
  totalExecutions,
  verifiedCount,
  needsReviewOrPartialCount,
  failedCount,
}: HistoryStatsGridProps) {
  const cards = [
    {
      label: "Total Executions",
      value: totalExecutions,
      caption: "Persisted records from /api/executions",
      icon: Activity,
    },
    {
      label: "VERIFIED",
      value: verifiedCount,
      caption: "DB readback & audit verified",
      icon: CheckCircle2,
    },
    {
      label: "NEEDS_REVIEW / PARTIAL",
      value: needsReviewOrPartialCount,
      caption: "Requires human inspection",
      icon: AlertTriangle,
    },
    {
      label: "FAILED",
      value: failedCount,
      caption: "Verification or execution failures",
      icon: XCircle,
    },
  ];

  return (
    <section aria-label="Execution and Verification Summary">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 transition-all hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90"
            >
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-medium text-[#A9BBD1]">
                  {card.label}
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA]">
                  <Icon className="w-4 h-4" />
                </span>
              </div>
              <p className="mt-3 text-2xl sm:text-[1.75rem] font-bold tracking-tight text-[#F8FAFC]">
                {card.value}
              </p>
              <p className="mt-1.5 text-xs text-[#A9BBD1]/90">{card.caption}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
