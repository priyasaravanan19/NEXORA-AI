import React from "react";
import {
  Activity,
  CheckCircle2,
  Clock,
  Zap,
  UserCheck,
} from "lucide-react";

interface AnalyticsStatsGridProps {
  totalExecutions: number;
  successRateText: string;
  avgDurationText: string;
  tasksAutomated: number;
  humanInterventionText: string;
  comparisons: {
    executionsDelta: string;
    successRateDelta: string;
    durationDelta: string;
    automatedDelta: string;
    interventionDelta: string;
  };
}

export function AnalyticsStatsGrid({
  totalExecutions,
  successRateText,
  avgDurationText,
  tasksAutomated,
  humanInterventionText,
  comparisons,
}: AnalyticsStatsGridProps) {
  const cards = [
    {
      label: "Total Workflow Executions",
      value: totalExecutions.toLocaleString("en-US"),
      delta: comparisons.executionsDelta,
      explanation: "Total orchestrated runs across all workflows",
      indicatorPct: 100,
      icon: Activity,
    },
    {
      label: "Workflow Success Rate",
      value: successRateText,
      delta: comparisons.successRateDelta,
      explanation: "Runs completed without unrecovered failures",
      indicatorPct: 94,
      icon: CheckCircle2,
    },
    {
      label: "Average Execution Time",
      value: avgDurationText,
      delta: comparisons.durationDelta,
      explanation: "Weighted duration from intake to completion",
      indicatorPct: 62,
      icon: Clock,
    },
    {
      label: "Tasks Automated",
      value: tasksAutomated.toLocaleString("en-US"),
      delta: comparisons.automatedDelta,
      explanation: "Steps executed autonomously by AI agents",
      indicatorPct: 87,
      icon: Zap,
    },
    {
      label: "Human Intervention Rate",
      value: humanInterventionText,
      delta: comparisons.interventionDelta,
      explanation: "Share of total tasks routed to human review",
      indicatorPct: 25,
      icon: UserCheck,
    },
  ];

  return (
    <section aria-label="Performance Summary">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="group rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4.5 flex flex-col justify-between transition-all duration-200 hover:-translate-y-0.5 hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90 hover:shadow-[0_10px_30px_-10px_rgba(59,130,246,0.28)]"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-[#A9BBD1] leading-snug">
                    {card.label}
                  </span>
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA] group-hover:border-[#3B82F6]/50 transition-colors">
                    <Icon className="w-4 h-4" />
                  </span>
                </div>

                <p className="mt-2.5 text-2xl font-bold tracking-tight text-[#F8FAFC]">
                  {card.value}
                </p>

                <p className="mt-1 font-mono text-[11px] text-[#60A5FA]">
                  {card.delta}
                </p>
              </div>

              <div className="mt-3 space-y-2">
                <p className="text-[11px] text-[#A9BBD1]/90 leading-snug">
                  {card.explanation}
                </p>
                <div className="h-1 w-full rounded-full bg-[#0B1B32] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA]"
                    style={{ width: `${card.indicatorPct}%` }}
                  />
                </div>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
