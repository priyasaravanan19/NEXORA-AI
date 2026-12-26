"use client";

import React from "react";
import { Eye } from "lucide-react";
import { AgentProfile } from "@/data/aiAgentsData";
import { AGENT_ICON_MAP, AGENT_STATUS_BADGE } from "./agentIcons";

interface AgentCardsGridProps {
  agents: AgentProfile[];
  onViewDetails: (agent: AgentProfile) => void;
  onResetFilters: () => void;
}

export function AgentCardsGrid({
  agents,
  onViewDetails,
  onResetFilters,
}: AgentCardsGridProps) {
  if (agents.length === 0) {
    return (
      <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] px-6 py-14 text-center">
        <p className="text-sm font-semibold text-[#F8FAFC]">
          No AI agents match your search or status filter
        </p>
        <p className="mt-1.5 text-xs text-[#A9BBD1]">
          Adjust your query or reset filters to view all 8 specialized agents.
        </p>
        <button
          type="button"
          onClick={onResetFilters}
          className="mt-4 inline-flex items-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-4 py-2 text-xs font-medium text-[#60A5FA] transition-colors cursor-pointer"
        >
          Reset Filters
        </button>
      </div>
    );
  }

  return (
    <section aria-label="Specialized AI Agents">
      <div className="flex items-center justify-between gap-2 mb-3.5">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Specialized AI Agents
          </h2>
          <p className="text-xs text-[#A9BBD1]">
            Simulated operational telemetry across the 8 core NEXORA AI agents
          </p>
        </div>
        <span className="font-mono text-[11px] text-[#60A5FA]">
          Demo Fleet
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
        {agents.map((agent) => {
          const Icon = AGENT_ICON_MAP[agent.iconKey];
          const statusStyle = AGENT_STATUS_BADGE[agent.status];

          return (
            <article
              key={agent.id}
              className="group relative rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-5 transition-all duration-200 hover:-translate-y-0.5 hover:border-[#3B82F6]/70 hover:bg-[#142B49]/90 hover:shadow-[0_12px_36px_-12px_rgba(59,130,246,0.3)]"
            >
              <div>
                {/* Top: Icon + Simulated Status Pill */}
                <div className="flex items-start justify-between gap-3">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA] shadow-[0_0_18px_rgba(59,130,246,0.16)] group-hover:border-[#3B82F6]/60 group-hover:text-[#93C5FD] transition-colors">
                    <Icon className="w-5 h-5" />
                  </div>

                  <span
                    className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${statusStyle.badge}`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${statusStyle.dot}`}
                    />
                    {agent.status}
                  </span>
                </div>

                {/* Name & Short Description */}
                <h3 className="mt-4 text-base font-semibold text-[#F8FAFC] group-hover:text-[#93C5FD] transition-colors">
                  {agent.name}
                </h3>
                <p className="mt-1.5 text-xs sm:text-sm leading-relaxed text-[#A9BBD1]">
                  {agent.description}
                </p>
              </div>

              {/* Metrics + View Details Action */}
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-2.5 rounded-xl border border-[#1E3A5F]/85 bg-[#0B1B32]/80 p-3">
                  <div>
                    <p className="font-mono text-[10px] uppercase tracking-wide text-[#A9BBD1]">
                      Tasks Completed
                    </p>
                    <p className="mt-0.5 font-mono text-sm font-semibold text-[#F8FAFC]">
                      {agent.tasksCompleted}
                    </p>
                  </div>
                  <div className="border-l border-[#1E3A5F]/75 pl-3">
                    <p className="font-mono text-[10px] uppercase tracking-wide text-[#A9BBD1]">
                      Success Rate
                    </p>
                    <p className="mt-0.5 font-mono text-sm font-semibold text-[#60A5FA]">
                      {agent.successRate}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-2 pt-1">
                  <span className="font-mono text-[10px] text-[#A9BBD1]/85">
                    Simulated metric
                  </span>
                  <button
                    type="button"
                    onClick={() => onViewDetails(agent)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:bg-[#142B49] hover:border-[#3B82F6]/70 px-3.5 py-2 text-xs font-semibold text-[#60A5FA] hover:text-[#93C5FD] transition-colors cursor-pointer"
                  >
                    <Eye className="w-3.5 h-3.5" />
                    View Details
                  </button>
                </div>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
