"use client";

import React, { useEffect, useState } from "react";
import { X, Cpu, Info } from "lucide-react";
import { AgentPerformanceRow } from "@/data/analyticsData";

interface AgentPerformanceSectionProps {
  agents: AgentPerformanceRow[];
  totalAgentTasks: number;
}

export function AgentPerformanceSection({
  agents,
  totalAgentTasks,
}: AgentPerformanceSectionProps) {
  const [selectedAgent, setSelectedAgent] =
    useState<AgentPerformanceRow | null>(null);

  useEffect(() => {
    if (!selectedAgent) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelectedAgent(null);
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [selectedAgent]);

  const maxTasks = Math.max(1, ...agents.map((a) => a.tasksHandled));

  return (
    <>
      <section aria-label="Agent Performance" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-lg font-semibold text-[#F8FAFC]">
              Agent Performance
            </h2>
            <p className="text-xs text-[#A9BBD1] mt-0.5">
              Workload share, success rate, and latency across the 8 specialized
              agents. Click any agent to inspect details.
            </p>
          </div>
          <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#102440] px-2.5 py-1">
            {totalAgentTasks.toLocaleString("en-US")} Total Agent Tasks
          </span>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Left: Clean Workload Comparison Chart */}
          <div className="xl:col-span-5 rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3.5">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-[#F8FAFC]">
                Workload Distribution
              </h3>
              <span className="font-mono text-[10px] text-[#A9BBD1]">
                % of Agent Tasks
              </span>
            </div>

            <div className="space-y-2.5">
              {agents.map((agent) => {
                const barWidth = Math.round(
                  (agent.tasksHandled / maxTasks) * 100
                );
                const sharePct =
                  totalAgentTasks > 0
                    ? ((agent.tasksHandled / totalAgentTasks) * 100).toFixed(1)
                    : "0.0";

                return (
                  <button
                    key={agent.id}
                    type="button"
                    onClick={() => setSelectedAgent(agent)}
                    className="w-full text-left group space-y-1 cursor-pointer"
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="text-[#F8FAFC] group-hover:text-[#60A5FA] transition-colors truncate">
                        {agent.agentName}
                      </span>
                      <span className="font-mono text-[11px] text-[#93C5FD] shrink-0">
                        {sharePct}%
                      </span>
                    </div>
                    <div className="h-2 w-full rounded-full bg-[#0B1B32] overflow-hidden">
                      <div
                        className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA] group-hover:from-[#3B82F6] group-hover:to-[#93C5FD] transition-all"
                        style={{ width: `${barWidth}%` }}
                      />
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right: Compact 8-Agent Comparison Table */}
          <div className="xl:col-span-7 rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/65">
                    <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                      Agent
                    </th>
                    <th className="py-3 px-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                      Handled
                    </th>
                    <th className="py-3 px-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                      Success Rate
                    </th>
                    <th className="py-3 px-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                      Avg Time
                    </th>
                    <th className="py-3 px-3 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                      Failed
                    </th>
                    <th className="py-3 px-4 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                      Share
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1E3A5F]/60">
                  {agents.map((agent) => {
                    const successRate =
                      agent.tasksHandled > 0
                        ? (
                            ((agent.tasksHandled - agent.failedTasks) /
                              agent.tasksHandled) *
                            100
                          ).toFixed(1)
                        : "0.0";
                    const sharePct =
                      totalAgentTasks > 0
                        ? ((agent.tasksHandled / totalAgentTasks) * 100).toFixed(
                            1
                          )
                        : "0.0";

                    return (
                      <tr
                        key={agent.id}
                        onClick={() => setSelectedAgent(agent)}
                        className="hover:bg-[#142B49]/75 transition-colors cursor-pointer"
                      >
                        <td className="py-2.5 px-4">
                          <span className="text-xs sm:text-sm font-medium text-[#F8FAFC] whitespace-nowrap">
                            {agent.agentName}
                          </span>
                        </td>
                        <td className="py-2.5 px-3 text-right font-mono text-xs text-[#F8FAFC]">
                          {agent.tasksHandled.toLocaleString("en-US")}
                        </td>
                        <td className="py-2.5 px-3 text-right font-mono text-xs text-[#60A5FA]">
                          {successRate}%
                        </td>
                        <td className="py-2.5 px-3 text-right font-mono text-xs text-[#A9BBD1]">
                          {agent.avgProcessingSeconds.toFixed(1)}s
                        </td>
                        <td className="py-2.5 px-3 text-right font-mono text-xs text-[#93C5FD]">
                          {agent.failedTasks}
                        </td>
                        <td className="py-2.5 px-4 text-right font-mono text-xs text-[#A9BBD1]">
                          {sharePct}%
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      {/* Agent Performance Detail Modal */}
      {selectedAgent && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
          role="dialog"
          aria-modal="true"
          aria-labelledby="analytics-agent-title"
          onClick={() => setSelectedAgent(null)}
        >
          <div
            className="relative w-full max-w-lg rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft space-y-4"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              onClick={() => setSelectedAgent(null)}
              className="absolute top-4 right-4 flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
              aria-label="Close agent performance modal"
            >
              <X className="w-4 h-4" />
            </button>

            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#3B82F6]/50 bg-[#142B49] text-[#60A5FA]">
                <Cpu className="w-5 h-5" />
              </div>
              <div>
                <h3
                  id="analytics-agent-title"
                  className="text-lg font-bold text-[#F8FAFC]"
                >
                  {selectedAgent.agentName}
                </h3>
                <p className="text-xs text-[#A9BBD1]">
                  {selectedAgent.primaryRole}
                </p>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
                <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                  Tasks Handled
                </p>
                <p className="mt-1 font-mono text-base font-bold text-[#F8FAFC]">
                  {selectedAgent.tasksHandled.toLocaleString("en-US")}
                </p>
              </div>
              <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
                <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                  Successful Task Rate
                </p>
                <p className="mt-1 font-mono text-base font-bold text-[#60A5FA]">
                  {(
                    ((selectedAgent.tasksHandled - selectedAgent.failedTasks) /
                      selectedAgent.tasksHandled) *
                    100
                  ).toFixed(1)}
                  %
                </p>
              </div>
              <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
                <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                  Avg Processing Time
                </p>
                <p className="mt-1 font-mono text-base font-bold text-[#F8FAFC]">
                  {selectedAgent.avgProcessingSeconds.toFixed(1)}s
                </p>
              </div>
              <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
                <p className="font-mono text-[10px] uppercase text-[#A9BBD1]">
                  Failed Tasks
                </p>
                <p className="mt-1 font-mono text-base font-bold text-[#93C5FD]">
                  {selectedAgent.failedTasks}
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between pt-2">
              <span className="inline-flex items-center gap-1.5 text-xs text-[#A9BBD1]">
                <Info className="w-3.5 h-3.5 text-[#60A5FA]" />
                Derived from selected period dataset
              </span>
              <button
                type="button"
                onClick={() => setSelectedAgent(null)}
                className="rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-4 py-2 text-xs font-medium text-[#F8FAFC] cursor-pointer"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
