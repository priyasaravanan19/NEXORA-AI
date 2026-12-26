import React from "react";
import { AlertCircle, CheckCircle2, Clock, FileText } from "lucide-react";

interface DocumentStatsGridProps {
  total: number;
  processed: number;
  needsReview: number;
  issuesOrFailed: number;
}

export function DocumentStatsGrid({
  total,
  processed,
  needsReview,
  issuesOrFailed,
}: DocumentStatsGridProps) {
  const cards = [
    {
      label: "Total Documents",
      value: total,
      caption: "Accessible records from /api/documents",
      icon: FileText,
    },
    {
      label: "Processed",
      value: processed,
      caption: "Extraction & classification completed",
      icon: CheckCircle2,
    },
    {
      label: "Needs Review",
      value: needsReview,
      caption: "Flagged for human verification",
      icon: Clock,
    },
    {
      label: "Invalid / Failed",
      value: issuesOrFailed,
      caption: "Validation failure or unreadable OCR",
      icon: AlertCircle,
    },
  ];

  return (
    <section aria-label="Document Summary">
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
