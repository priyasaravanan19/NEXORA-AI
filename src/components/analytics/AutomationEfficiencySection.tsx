import React from "react";
import { ExecutionTimePoint } from "@/data/analyticsData";

interface AutomationEfficiencySectionProps {
  tasksAutomated: number;
  manualTasks: number;
  totalTasks: number;
  humanInterventionPct: number;
  hoursSaved: number;
  timeline: ExecutionTimePoint[];
}

export function AutomationEfficiencySection({
  tasksAutomated,
  manualTasks,
  totalTasks,
  humanInterventionPct,
  hoursSaved,
  timeline,
}: AutomationEfficiencySectionProps) {
  const automatedPct = Number((100 - humanInterventionPct).toFixed(1));
  const radius = 44;
  const circumference = 2 * Math.PI * radius;
  const autoStroke = (automatedPct / 100) * circumference;

  return (
    <section aria-label="Automation Efficiency" className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-[#F8FAFC]">
          Automation Efficiency
        </h2>
        <p className="text-xs text-[#A9BBD1] mt-0.5">
          Autonomous task throughput, human review ratio, and estimated
          operator time saved.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* Card 1: Automated vs Manual Task Distribution */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Automated vs Manual Distribution
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              {totalTasks.toLocaleString("en-US")} Tasks
            </span>
          </div>

          <div className="flex items-center justify-center py-1">
            <div className="relative h-32 w-32">
              <svg
                viewBox="0 0 112 112"
                className="h-full w-full -rotate-90"
                role="img"
                aria-label={`Automated ${automatedPct} percent, Human intervention ${humanInterventionPct} percent`}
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
                  strokeDasharray={`${autoStroke} ${circumference}`}
                />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
                <span className="font-mono text-lg font-bold text-[#F8FAFC]">
                  {automatedPct}%
                </span>
                <span className="text-[10px] text-[#A9BBD1]">Automated</span>
              </div>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32]/85 p-3">
              <p className="text-[#A9BBD1] text-[11px]">Automated Tasks</p>
              <p className="mt-1 font-mono font-bold text-[#F8FAFC]">
                {tasksAutomated.toLocaleString("en-US")}
              </p>
            </div>
            <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32]/85 p-3">
              <p className="text-[#A9BBD1] text-[11px]">Human Review</p>
              <p className="mt-1 font-mono font-bold text-[#93C5FD]">
                {manualTasks.toLocaleString("en-US")}
              </p>
            </div>
          </div>
        </div>

        {/* Card 2: Time Saved & Intervention Summary */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Operator Time Saved
            </h3>
            <p className="text-xs text-[#A9BBD1] mt-1">
              Calculated at 2.1 minutes saved per autonomously completed task.
            </p>
          </div>

          <div className="rounded-xl border border-[#3B82F6]/45 bg-[#142B49]/75 p-5 text-center">
            <p className="font-mono text-[11px] uppercase tracking-wider text-[#60A5FA]">
              Estimated Time Saved
            </p>
            <p className="mt-2 text-3xl font-bold text-[#F8FAFC]">
              {hoursSaved.toLocaleString("en-US")} hrs
            </p>
            <p className="mt-1 text-xs text-[#A9BBD1]">
              Across {tasksAutomated.toLocaleString("en-US")} automated steps
            </p>
          </div>

          <div className="space-y-1.5 text-xs">
            <div className="flex items-center justify-between text-[#A9BBD1]">
              <span>Human Intervention Rate</span>
              <span className="font-mono font-semibold text-[#60A5FA]">
                {humanInterventionPct}%
              </span>
            </div>
            <div className="h-1.5 w-full rounded-full bg-[#0B1B32] overflow-hidden">
              <div
                className="h-full rounded-full bg-[#93C5FD]"
                style={{ width: `${humanInterventionPct}%` }}
              />
            </div>
          </div>
        </div>

        {/* Card 3: Workflow Completion Rate Trend */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Workflow Completion Trends
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              Completion %
            </span>
          </div>

          <div className="space-y-3">
            {timeline.map((pt) => {
              const total = pt.successful + pt.failed;
              const rate = total > 0 ? (pt.successful / total) * 100 : 0;
              return (
                <div key={pt.label} className="space-y-1">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-mono text-[#A9BBD1]">{pt.label}</span>
                    <span className="font-mono font-semibold text-[#F8FAFC]">
                      {rate.toFixed(1)}% ({pt.successful}/{total})
                    </span>
                  </div>
                  <div className="h-2 w-full rounded-full bg-[#0B1B32] overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA]"
                      style={{ width: `${rate}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <p className="text-[11px] text-[#A9BBD1]">
            Consistent completion stability across all tracked intervals.
          </p>
        </div>
      </div>
    </section>
  );
}
