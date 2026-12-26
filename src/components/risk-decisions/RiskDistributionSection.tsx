import React from "react";
import { RISK_DISTRIBUTION_BANDS } from "@/data/riskDecisionsData";

export function RiskDistributionSection() {
  return (
    <section
      aria-label="Risk Distribution"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 sm:p-6 space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#1E3A5F]/80">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Risk Distribution
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Breakdown of assessed workflow events across the 0–100 risk score
            scale.
          </p>
        </div>

        <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
          Scale: 0 – 100
        </span>
      </div>

      {/* Horizontal Bar Chart */}
      <div className="space-y-3.5">
        {RISK_DISTRIBUTION_BANDS.map((band) => (
          <div key={band.tier} className="space-y-1.5">
            <div className="flex items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-2.5">
                <span
                  className={`inline-flex items-center rounded-md border px-2 py-0.5 text-[11px] font-medium ${band.badgeClass}`}
                >
                  {band.tier}
                </span>
                <span className="font-mono text-[11px] text-[#A9BBD1]">
                  Score {band.range}
                </span>
              </div>

              <span className="font-mono text-xs font-semibold text-[#F8FAFC]">
                {band.count} records
              </span>
            </div>

            <div className="h-2.5 w-full rounded-full bg-[#0B1B32] border border-[#1E3A5F]/75 overflow-hidden">
              <div
                className={`h-full rounded-full ${band.barColor} transition-all duration-300`}
                style={{ width: `${band.percentage}%` }}
              />
            </div>
          </div>
        ))}
      </div>

      {/* 0 to 100 Risk Score Scale Legend */}
      <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32]/80 p-3.5 space-y-2">
        <div className="flex items-center justify-between text-[11px] font-mono text-[#A9BBD1]">
          <span>0 (Minimal)</span>
          <span>25 (Low)</span>
          <span>50 (Medium)</span>
          <span>75 (High)</span>
          <span>100 (Critical)</span>
        </div>

        <div className="grid grid-cols-4 h-2 rounded-full overflow-hidden border border-[#1E3A5F]">
          <div className="bg-[#1E3A5F]" title="Low Risk: 0–24" />
          <div className="bg-[#2563EB]" title="Medium Risk: 25–49" />
          <div className="bg-[#3B82F6]" title="High Risk: 50–74" />
          <div className="bg-[#93C5FD]" title="Critical Risk: 75–100" />
        </div>
      </div>
    </section>
  );
}
