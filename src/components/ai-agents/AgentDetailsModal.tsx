"use client";

import React, { useEffect } from "react";
import { X, CheckCircle2, ArrowRight, Clock, Info } from "lucide-react";
import { AgentProfile } from "@/data/aiAgentsData";
import { AGENT_ICON_MAP, AGENT_STATUS_BADGE } from "./agentIcons";

interface AgentDetailsModalProps {
  agent: AgentProfile | null;
  onClose: () => void;
}

export function AgentDetailsModal({ agent, onClose }: AgentDetailsModalProps) {
  useEffect(() => {
    if (!agent) return;
    const handleEsc = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleEsc);
    return () => window.removeEventListener("keydown", handleEsc);
  }, [agent, onClose]);

  if (!agent) return null;

  const Icon = AGENT_ICON_MAP[agent.iconKey];
  const statusStyle = AGENT_STATUS_BADGE[agent.status];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/82 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="agent-detail-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 sm:p-7 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft space-y-6"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="flex items-start justify-between gap-4 pb-4 border-b border-[#1E3A5F]">
          <div className="flex items-start gap-3.5 min-w-0">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl border border-[#3B82F6]/50 bg-[#142B49] text-[#60A5FA]">
              <Icon className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2.5 flex-wrap">
                <h2
                  id="agent-detail-title"
                  className="text-xl font-bold text-[#F8FAFC]"
                >
                  {agent.name}
                </h2>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${statusStyle.badge}`}
                >
                  <span
                    className={`h-1.5 w-1.5 rounded-full ${statusStyle.dot}`}
                  />
                  {agent.status}
                </span>
              </div>
              <p className="mt-1.5 text-sm leading-relaxed text-[#A9BBD1]">
                {agent.description}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 transition-colors cursor-pointer"
            aria-label="Close agent details"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Metrics Summary */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
            <p className="font-mono text-[10px] uppercase tracking-wider text-[#A9BBD1]">
              Current Status (Demo)
            </p>
            <p className="mt-1 text-sm font-semibold text-[#F8FAFC]">
              {agent.status}
            </p>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
            <p className="font-mono text-[10px] uppercase tracking-wider text-[#A9BBD1]">
              Tasks Completed
            </p>
            <p className="mt-1 font-mono text-sm font-semibold text-[#F8FAFC]">
              {agent.tasksCompleted}
            </p>
          </div>
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5">
            <p className="font-mono text-[10px] uppercase tracking-wider text-[#A9BBD1]">
              Success Rate
            </p>
            <p className="mt-1 font-mono text-sm font-semibold text-[#60A5FA]">
              {agent.successRate}
            </p>
          </div>
        </div>

        {/* Main Responsibilities */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/85 p-4">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-3">
            Main Responsibilities
          </h3>
          <ul className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            {agent.responsibilities.map((item) => (
              <li
                key={item}
                className="flex items-center gap-2 rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] px-3 py-2 text-xs font-medium text-[#F8FAFC]"
              >
                <CheckCircle2 className="w-3.5 h-3.5 shrink-0 text-[#60A5FA]" />
                <span>{item}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* Input & Output Responsibilities */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-2.5">
              Input Responsibilities
            </h3>
            <ul className="space-y-2">
              {agent.inputResponsibilities.map((inp) => (
                <li
                  key={inp}
                  className="flex items-start gap-2 text-xs text-[#A9BBD1] leading-relaxed"
                >
                  <ArrowRight className="w-3.5 h-3.5 shrink-0 text-[#60A5FA] mt-0.5" />
                  <span>{inp}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#60A5FA] mb-2.5">
              Output Responsibilities
            </h3>
            <ul className="space-y-2">
              {agent.outputResponsibilities.map((out) => (
                <li
                  key={out}
                  className="flex items-start gap-2 text-xs text-[#A9BBD1] leading-relaxed"
                >
                  <ArrowRight className="w-3.5 h-3.5 shrink-0 text-[#60A5FA] mt-0.5" />
                  <span>{out}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        {/* Recent Activity */}
        <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-4">
          <div className="flex items-center gap-2 mb-3">
            <Clock className="w-4 h-4 text-[#60A5FA]" />
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[#F8FAFC]">
              Recent Activity (Simulated Demo)
            </h3>
          </div>
          <div className="space-y-2.5">
            {agent.recentActivity.map((event, idx) => (
              <div
                key={`${event.timestamp}-${idx}`}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] px-3.5 py-2.5"
              >
                <p className="text-xs text-[#F8FAFC] leading-relaxed">
                  {event.summary}
                </p>
                <span className="font-mono text-[10px] text-[#60A5FA] shrink-0">
                  {event.timestamp}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Simulated State Clarification + Close Button */}
        <div className="pt-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-[#A9BBD1]">
            <Info className="w-3.5 h-3.5 shrink-0 text-[#60A5FA]" />
            <span>
              Status and metrics represent simulated demo data without a live
              backend.
            </span>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="self-end sm:self-auto rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-5 py-2 text-xs sm:text-sm font-medium text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
