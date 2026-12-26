import React from "react";
import {
  RISK_OVERVIEW_BASELINE,
  RISK_TREND_TIMELINE,
  TOP_RISK_CATEGORIES_TREND,
} from "@/data/riskDecisionsData";

export function RiskTrendsSection() {
  const total = RISK_OVERVIEW_BASELINE.totalAssessments;
  const resolved = RISK_OVERVIEW_BASELINE.resolvedRisks;
  const unresolved = total - resolved;
  const resolvedPct = Math.round((resolved / total) * 100);
  const unresolvedPct = 100 - resolvedPct;

  // SVG Donut calculation (r=44 -> circumference = 2 * Math.PI * 44 ≈ 276.46)
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const resolvedStroke = (resolvedPct / 100) * circumference;

  const maxWeeklyTotal = Math.max(
    ...RISK_TREND_TIMELINE.map((w) => w.highCritical + w.mediumLow)
  );

  return (
    <section aria-label="Risk Trends" className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-[#F8FAFC]">Risk Trends</h2>
        <p className="text-xs text-[#A9BBD1] mt-0.5">
          Historical distribution of risk severity, recurring categories, and
          resolution status.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Card 1: Risk Levels Over Time */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Risk Levels Over Time
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              4-Week Window
            </span>
          </div>

          <div className="grid grid-cols-4 gap-3 items-end h-40 pt-4 px-2 rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32]/75 pb-3">
            {RISK_TREND_TIMELINE.map((item) => {
              const totalWeek = item.highCritical + item.mediumLow;
              const highHeightPct = Math.round(
                (item.highCritical / maxWeeklyTotal) * 100
              );
              const medLowHeightPct = Math.round(
                (item.mediumLow / maxWeeklyTotal) * 100
              );

              return (
                <div
                  key={item.period}
                  className="flex flex-col items-center justify-end h-full gap-1.5"
                >
                  <span className="font-mono text-[10px] text-[#A9BBD1]">
                    {totalWeek}
                  </span>
                  <div className="w-7 flex flex-col justify-end h-24 rounded-md overflow-hidden bg-[#102440] border border-[#1E3A5F]/60">
                    <div
                      className="w-full bg-[#93C5FD]"
                      style={{ height: `${highHeightPct}%` }}
                      title={`Critical/High: ${item.highCritical}`}
                    />
                    <div
                      className="w-full bg-[#3B82F6]"
                      style={{ height: `${medLowHeightPct}%` }}
                      title={`Medium/Low: ${item.mediumLow}`}
                    />
                  </div>
                  <span className="font-mono text-[10px] text-[#A9BBD1]">
                    {item.period}
                  </span>
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-between text-[11px] text-[#A9BBD1]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#93C5FD]" />
              Critical &amp; High
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#3B82F6]" />
              Medium &amp; Low
            </span>
          </div>
        </div>

        {/* Card 2: Frequently Detected Risk Categories */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Frequently Detected Categories
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              6 Categories
            </span>
          </div>

          <div className="space-y-2.5">
            {TOP_RISK_CATEGORIES_TREND.map((item) => (
              <div key={item.category} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="text-[#A9BBD1] truncate">
                    {item.category}
                  </span>
                  <span className="font-mono text-[11px] font-semibold text-[#F8FAFC]">
                    {item.count}
                  </span>
                </div>
                <div className="h-1.5 w-full rounded-full bg-[#0B1B32] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA]"
                    style={{ width: `${item.widthPct}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Card 3: Resolved vs Unresolved Risks */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Resolved vs Unresolved Risks
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              {total} Total
            </span>
          </div>

          <div className="flex items-center justify-center py-2">
            <div className="relative h-32 w-32">
              <svg
                viewBox="0 0 112 112"
                className="h-full w-full -rotate-90"
                role="img"
                aria-label={`Resolved ${resolvedPct} percent, Unresolved ${unresolvedPct} percent`}
              >
                <circle
                  cx="56"
                  cy="56"
                  r={radius}
                  fill="none"
                  stroke="#142B49"
                  strokeWidth="12"
                />
                <circle
                  cx="56"
                  cy="56"
                  r={radius}
                  fill="none"
                  stroke="#3B82F6"
                  strokeWidth="12"
                  strokeLinecap="round"
                  strokeDasharray={`${resolvedStroke} ${circumference}`}
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="font-mono text-lg font-bold text-[#F8FAFC]">
                  {resolvedPct}%
                </span>
                <span className="text-[10px] text-[#A9BBD1]">Resolved</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32]/85 p-3">
              <div className="flex items-center gap-1.5 text-[11px] text-[#A9BBD1]">
                <span className="h-2 w-2 rounded-full bg-[#3B82F6]" />
                Resolved
              </div>
              <p className="mt-1 font-mono text-sm font-bold text-[#F8FAFC]">
                {resolved} ({resolvedPct}%)
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32]/85 p-3">
              <div className="flex items-center gap-1.5 text-[11px] text-[#A9BBD1]">
                <span className="h-2 w-2 rounded-full bg-[#142B49] border border-[#60A5FA]" />
                Unresolved
              </div>
              <p className="mt-1 font-mono text-sm font-bold text-[#93C5FD]">
                {unresolved} ({unresolvedPct}%)
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
