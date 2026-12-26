import React from "react";
import { ShieldAlert, AlertTriangle, Clock, CheckCircle2 } from "lucide-react";
import { RISK_OVERVIEW_BASELINE } from "@/data/riskDecisionsData";

interface RiskStatsGridProps {
  pendingOffset: number;
}

export function RiskStatsGrid({ pendingOffset }: RiskStatsGridProps) {
  const pendingValue = Math.max(
    0,
    RISK_OVERVIEW_BASELINE.decisionsPending + pendingOffset
  );

  const cards = [
    {
      label: "Total Risk Assessments",
      value: RISK_OVERVIEW_BASELINE.totalAssessments,
      description: "Evaluated across active workflows",
      indicatorPct: 100,
      icon: ShieldAlert,
    },
    {
      label: "High Priority Risks",
      value: RISK_OVERVIEW_BASELINE.highPriorityRisks,
      description: "Requiring operator investigation",
      indicatorPct: 38,
      icon: AlertTriangle,
    },
    {
      label: "Decisions Pending",
      value: pendingValue,
      description: "Awaiting recommendation review",
      indicatorPct: 48,
      icon: Clock,
    },
    {
      label: "Resolved Risks",
      value: RISK_OVERVIEW_BASELINE.resolvedRisks,
      description: "Mitigated or cleared with evidence",
      indicatorPct: 67,
      icon: CheckCircle2,
    },
  ];

  return (
    <section aria-label="Risk Overview">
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

              <p className="mt-3 text-2xl sm:text-[1.85rem] font-bold tracking-tight text-[#F8FAFC]">
                {card.value}
              </p>

              <p className="mt-1 text-xs text-[#A9BBD1]/90">{card.description}</p>

              {/* Subtle Blue Visual Indicator */}
              <div className="mt-3.5 h-1 w-full rounded-full bg-[#0B1B32] overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA]"
                  style={{ width: `${card.indicatorPct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
