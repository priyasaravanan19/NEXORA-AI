import React from "react";
import { RiskAnalyticsSnapshot } from "@/data/analyticsData";

interface RiskDecisionInsightsSectionProps {
  riskSnapshot: RiskAnalyticsSnapshot;
}

export function RiskDecisionInsightsSection({
  riskSnapshot,
}: RiskDecisionInsightsSectionProps) {
  const maxCategoryCount = Math.max(
    1,
    ...riskSnapshot.categories.map((c) => c.count)
  );
  const maxTrend = Math.max(
    1,
    ...riskSnapshot.trendPoints.map((p) => p.detected)
  );

  const summaryItems = [
    { label: "Total Risks Detected", value: riskSnapshot.totalRisksDetected },
    { label: "High-Priority Risks", value: riskSnapshot.highPriorityRisks },
    { label: "Resolved Risks", value: riskSnapshot.resolvedRisks },
    { label: "Decisions Generated", value: riskSnapshot.decisionsGenerated },
    {
      label: "Sent for Human Review",
      value: riskSnapshot.decisionsSentForHumanReview,
    },
  ];

  return (
    <section aria-label="Risk and Decision Insights" className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-[#F8FAFC]">
          Risk &amp; Decision Insights
        </h2>
        <p className="text-xs text-[#A9BBD1] mt-0.5">
          Risk detection volume, resolution throughput, and decision escalation
          metrics.
        </p>
      </div>

      {/* 5 Compact Risk/Decision Counters */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3.5">
        {summaryItems.map((item) => (
          <div
            key={item.label}
            className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-4"
          >
            <p className="text-[11px] text-[#A9BBD1]">{item.label}</p>
            <p className="mt-1.5 font-mono text-xl font-bold text-[#F8FAFC]">
              {item.value}
            </p>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* Risk Category Distribution */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3.5">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Most Common Risk Categories
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              {riskSnapshot.totalRisksDetected} Total
            </span>
          </div>

          <div className="space-y-2.5">
            {riskSnapshot.categories.map((cat) => {
              const pct = Math.round((cat.count / maxCategoryCount) * 100);
              return (
                <div key={cat.category} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-[#A9BBD1]">{cat.category}</span>
                    <span className="font-mono font-semibold text-[#F8FAFC]">
                      {cat.count}
                    </span>
                  </div>
                  <div className="h-1.5 w-full rounded-full bg-[#0B1B32] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA]"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Detected vs Resolved Risks Over Time */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Detected vs Resolved Risks Over Time
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              Period Trend
            </span>
          </div>

          <div
            className="grid gap-4 items-end h-40 px-4 pt-4 pb-3 rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32]/80"
            style={{
              gridTemplateColumns: `repeat(${riskSnapshot.trendPoints.length}, minmax(0, 1fr))`,
            }}
          >
            {riskSnapshot.trendPoints.map((pt) => {
              const detPct = Math.round((pt.detected / maxTrend) * 100);
              const resPct = Math.round((pt.resolved / maxTrend) * 100);
              return (
                <div
                  key={pt.label}
                  className="flex flex-col items-center justify-end h-full gap-1.5"
                >
                  <div className="flex items-end gap-1.5 h-24">
                    <div
                      className="w-4 rounded-t bg-[#93C5FD]"
                      style={{ height: `${detPct}%` }}
                      title={`Detected: ${pt.detected}`}
                    />
                    <div
                      className="w-4 rounded-t bg-[#3B82F6]"
                      style={{ height: `${resPct}%` }}
                      title={`Resolved: ${pt.resolved}`}
                    />
                  </div>
                  <span className="font-mono text-[10px] text-[#A9BBD1]">
                    {pt.label}
                  </span>
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-between text-[11px] text-[#A9BBD1]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#93C5FD]" />
              Detected Risks
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#3B82F6]" />
              Resolved Risks
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
