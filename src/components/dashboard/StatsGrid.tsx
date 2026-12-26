import React from "react";
import {
  Activity,
  CheckCircle2,
  Clock,
  Layers,
} from "lucide-react";

export interface LiveStatCardItem {
  id: string;
  label: string;
  value: string;
  supportingLabel: string;
  iconKey: "total" | "active" | "completed" | "approvals";
}

interface StatsGridProps {
  stats: LiveStatCardItem[];
}

const STAT_ICONS: Record<
  LiveStatCardItem["iconKey"],
  React.ComponentType<{ className?: string }>
> = {
  total: Layers,
  active: Activity,
  completed: CheckCircle2,
  approvals: Clock,
};

export function StatsGrid({ stats }: StatsGridProps) {
  return (
    <section aria-label="Operational Summary Metrics">
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {stats.map((stat) => {
          const Icon = STAT_ICONS[stat.iconKey];
          return (
            <div
              key={stat.id}
              className="group rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90 hover:shadow-[0_10px_30px_-10px_rgba(59,130,246,0.28)]"
            >
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-medium text-[#A9BBD1]">
                  {stat.label}
                </span>
                <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA] group-hover:border-[#3B82F6]/50 transition-colors">
                  <Icon className="w-4 h-4" />
                </span>
              </div>

              <div className="mt-3 text-2xl sm:text-[1.75rem] font-bold tracking-tight text-[#F8FAFC]">
                {stat.value}
              </div>

              <p className="mt-1.5 text-xs text-[#A9BBD1]/90">
                {stat.supportingLabel}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
