import React from "react";
import Link from "next/link";
import { Cpu, ArrowRight } from "lucide-react";

interface AgentStatusPanelProps {
  coreAgents: string[];
  domainAgents: string[];
  unavailableReason?: string | null;
}

export function AgentStatusPanel({
  coreAgents,
  domainAgents,
  unavailableReason,
}: AgentStatusPanelProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Registered Multi-Agent Architecture
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Live registry from /api/agents ({coreAgents.length} core ·{" "}
            {domainAgents.length} domain)
          </p>
        </div>
        <Link
          href="/ai-agents"
          className="inline-flex items-center gap-1 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD]"
        >
          <span>Inspect</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </Link>
      </div>

      {unavailableReason ? (
        <div className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] p-3 text-xs text-[#A9BBD1]">
          {unavailableReason}
        </div>
      ) : (
        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
          {coreAgents.map((agent) => (
            <div
              key={agent}
              className="flex items-center justify-between gap-3 rounded-xl border border-[#1E3A5F]/80 bg-[#0B1B32] px-3 py-2"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#60A5FA]">
                  <Cpu className="w-3.5 h-3.5" />
                </span>
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-[#F8FAFC] truncate">
                    {agent}
                  </p>
                  <p className="text-[10px] font-mono text-[#A9BBD1]">
                    CORE AGENT
                  </p>
                </div>
              </div>
              <span className="rounded-full border border-[#3B82F6]/50 bg-[#142B49] px-2 py-0.5 font-mono text-[10px] text-[#93C5FD]">
                REGISTERED
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
