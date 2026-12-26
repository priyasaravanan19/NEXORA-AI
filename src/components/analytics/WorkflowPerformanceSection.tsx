import React from "react";
import {
  ExecutionTimePoint,
  WorkflowAnalyticsRow,
  formatDuration,
} from "@/data/analyticsData";

interface WorkflowPerformanceSectionProps {
  timeline: ExecutionTimePoint[];
  workflows: WorkflowAnalyticsRow[];
  rangeLabel: string;
}

export function WorkflowPerformanceSection({
  timeline,
  workflows,
  rangeLabel,
}: WorkflowPerformanceSectionProps) {
  const maxPeriodTotal = Math.max(
    1,
    ...timeline.map((p) => p.successful + p.failed)
  );
  const maxWorkflowExecs = Math.max(
    1,
    ...workflows.map((w) => w.totalExecutions)
  );
  const maxDuration = Math.max(
    1,
    ...workflows.map((w) => w.avgDurationSeconds)
  );

  // Build SVG polyline points for total executions trend
  const svgPoints = timeline
    .map((pt, idx) => {
      const x =
        timeline.length <= 1
          ? 160
          : 24 + (idx / (timeline.length - 1)) * 272;
      const total = pt.successful + pt.failed;
      const y = 94 - (total / maxPeriodTotal) * 72;
      return { x, y, total, label: pt.label };
    });

  const polylineStr = svgPoints.map((p) => `${p.x},${p.y}`).join(" ");

  return (
    <section aria-label="Workflow Performance" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-lg font-semibold text-[#F8FAFC]">
            Workflow Performance
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Execution volume, success vs. failure split, and average duration
            for {rangeLabel.toLowerCase()}.
          </p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {/* 1. Total Executions Over Time (Line Chart) */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Total Executions Over Time
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              {rangeLabel}
            </span>
          </div>

          <div className="rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32]/80 p-3">
            <svg
              viewBox="0 0 320 120"
              className="w-full h-36 overflow-visible"
              role="img"
              aria-label="Total workflow executions line chart"
            >
              {/* Horizontal reference lines */}
              {[22, 58, 94].map((yPos) => (
                <line
                  key={yPos}
                  x1="16"
                  y1={yPos}
                  x2="304"
                  y2={yPos}
                  stroke="#1E3A5F"
                  strokeDasharray="3 4"
                  strokeWidth="1"
                />
              ))}

              <polyline
                fill="none"
                stroke="#3B82F6"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={polylineStr}
              />

              {svgPoints.map((pt) => (
                <g key={pt.label}>
                  <circle
                    cx={pt.x}
                    cy={pt.y}
                    r="4"
                    fill="#60A5FA"
                    stroke="#071426"
                    strokeWidth="1.5"
                  />
                  <text
                    x={pt.x}
                    y={pt.y - 9}
                    textAnchor="middle"
                    fill="#F8FAFC"
                    fontSize="9.5"
                    fontFamily="monospace"
                  >
                    {pt.total}
                  </text>
                  <text
                    x={pt.x}
                    y="112"
                    textAnchor="middle"
                    fill="#A9BBD1"
                    fontSize="9.5"
                    fontFamily="monospace"
                  >
                    {pt.label}
                  </text>
                </g>
              ))}
            </svg>
          </div>

          <p className="text-[11px] text-[#A9BBD1]">
            Tracks combined successful and failed workflow runs across periods.
          </p>
        </div>

        {/* 2. Successful vs Failed Executions (Stacked Bar Chart) */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Successful vs Failed Executions
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              Outcome Split
            </span>
          </div>

          <div
            className="grid gap-3 items-end h-36 px-3 pt-4 pb-2 rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32]/80"
            style={{
              gridTemplateColumns: `repeat(${timeline.length}, minmax(0, 1fr))`,
            }}
          >
            {timeline.map((pt) => {
              const succPct = Math.round(
                (pt.successful / maxPeriodTotal) * 100
              );
              const failPct = Math.max(
                pt.failed > 0 ? 6 : 0,
                Math.round((pt.failed / maxPeriodTotal) * 100)
              );

              return (
                <div
                  key={pt.label}
                  className="flex flex-col items-center justify-end h-full gap-1.5"
                >
                  <div className="w-6 flex flex-col justify-end h-22 rounded-md overflow-hidden bg-[#102440] border border-[#1E3A5F]/65">
                    <div
                      className="w-full bg-[#DBEAFE]"
                      style={{ height: `${failPct}%` }}
                      title={`Failed: ${pt.failed}`}
                    />
                    <div
                      className="w-full bg-[#3B82F6]"
                      style={{ height: `${succPct}%` }}
                      title={`Successful: ${pt.successful}`}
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
              <span className="h-2.5 w-2.5 rounded-sm bg-[#3B82F6]" />
              Successful
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-sm bg-[#DBEAFE]" />
              Failed
            </span>
          </div>
        </div>

        {/* 3. Frequently Executed Workflows & Average Duration */}
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F8FAFC]">
              Frequency &amp; Avg Duration
            </h3>
            <span className="font-mono text-[10px] text-[#60A5FA]">
              5 Categories
            </span>
          </div>

          <div className="space-y-2.5">
            {workflows.map((wf) => {
              const widthPct = Math.round(
                (wf.totalExecutions / maxWorkflowExecs) * 100
              );
              const durPct = Math.round(
                (wf.avgDurationSeconds / maxDuration) * 100
              );
              return (
                <div key={wf.id} className="space-y-1">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="text-[#F8FAFC] font-medium truncate">
                      {wf.workflowName}
                    </span>
                    <span className="font-mono text-[11px] text-[#60A5FA] shrink-0">
                      {wf.totalExecutions} ·{" "}
                      {formatDuration(wf.avgDurationSeconds)}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    <div
                      className="h-1.5 rounded-full bg-[#0B1B32] overflow-hidden"
                      title={`Executions: ${wf.totalExecutions}`}
                    >
                      <div
                        className="h-full rounded-full bg-[#3B82F6]"
                        style={{ width: `${widthPct}%` }}
                      />
                    </div>
                    <div
                      className="h-1.5 rounded-full bg-[#0B1B32] overflow-hidden"
                      title={`Avg Duration: ${formatDuration(wf.avgDurationSeconds)}`}
                    >
                      <div
                        className="h-full rounded-full bg-[#93C5FD]"
                        style={{ width: `${durPct}%` }}
                      />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-between text-[11px] text-[#A9BBD1]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#3B82F6]" />
              Execution Volume
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-[#93C5FD]" />
              Avg Duration
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
