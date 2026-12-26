import React from "react";
import { Layers, Activity, CheckCircle2, AlertCircle } from "lucide-react";

interface WorkflowStatsGridProps {
  total: number;
  active: number;
  completed: number;
  failed: number;
}

export function WorkflowStatsGrid({
  total,
  active,
  completed,
  failed,
}: WorkflowStatsGridProps) {
  const cards = [
    {
      label: "Total Workflows",
      value: total,
      caption: "Illustrative demo count",
      icon: Layers,
    },
    {
      label: "Active Workflows",
      value: active,
      caption: "Currently running (demo)",
      icon: Activity,
    },
    {
      label: "Completed Workflows",
      value: completed,
      caption: "Finished cleanly (demo)",
      icon: CheckCircle2,
    },
    {
      label: "Failed Workflows",
      value: failed,
      caption: "Requires attention (demo)",
      icon: AlertCircle,
    },
  ];

  return (
    <section aria-label="Workflow Statistics">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="group rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90 hover:shadow-[0_10px_30px_-10px_rgba(59,130,246,0.28)]"
            >
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-medium text-[#A9BBD1]">
                  {card.label}
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA] group-hover:border-[#3B82F6]/50 transition-colors">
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
