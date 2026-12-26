import React from "react";
import { CheckCircle2, Clock, Layers, XCircle } from "lucide-react";

interface ApprovalStatsGridProps {
  totalTracked: number;
  pendingCount: number;
  approvedCount: number;
  rejectedOrReturnedCount: number;
}

export function ApprovalStatsGrid({
  totalTracked,
  pendingCount,
  approvedCount,
  rejectedOrReturnedCount,
}: ApprovalStatsGridProps) {
  const cards = [
    {
      label: "Pending Requests",
      value: pendingCount,
      caption: "Active queue awaiting decision",
      icon: Clock,
    },
    {
      label: "History Events",
      value: totalTracked,
      caption: "Persisted audit history entries",
      icon: Layers,
    },
    {
      label: "Approved Events",
      value: approvedCount,
      caption: "Signed-off in approval history",
      icon: CheckCircle2,
    },
    {
      label: "Rejected / Returned",
      value: rejectedOrReturnedCount,
      caption: "Denied or sent back to orchestrator",
      icon: XCircle,
    },
  ];

  return (
    <section aria-label="Approval Statistics">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="group rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90"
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
