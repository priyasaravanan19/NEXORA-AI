"use client";

import React, { useEffect, useState } from "react";
import {
  BrainCircuit,
  FileSearch,
  ShieldAlert,
  Scale,
  UserCheck,
  Zap,
  Activity,
  RefreshCw,
  GitBranch,
  MessageSquareText,
} from "lucide-react";
import { HERO_AGENT_NODES, AgentNodeData } from "@/data/nexoraData";

const AGENT_ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  nlu: MessageSquareText,
  planner: GitBranch,
  doc: FileSearch,
  verify: BrainCircuit,
  risk: ShieldAlert,
  decision: Scale,
  approval: UserCheck,
  execution: Zap,
  monitoring: Activity,
  healing: RefreshCw,
};

const CX = 360;
const CY = 285;
const RX = 232;
const RY = 198;

function getNodePosition(angleDeg: number) {
  const rad = (angleDeg * Math.PI) / 180;
  return {
    x: CX + RX * Math.cos(rad),
    y: CY + RY * Math.sin(rad),
  };
}

function buildCurvedPath(x1: number, y1: number, x2: number, y2: number) {
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  const dx = x2 - x1;
  const dy = y2 - y1;
  // Subtle perpendicular curve offset for organic neural routing
  const cx = mx - dy * 0.12;
  const cy = my + dx * 0.12;
  return `M ${x1.toFixed(1)} ${y1.toFixed(1)} Q ${cx.toFixed(1)} ${cy.toFixed(1)} ${x2.toFixed(1)} ${y2.toFixed(1)}`;
}

export function HeroWorkflowVisual() {
  const [activeIndex, setActiveIndex] = useState(0);
  const [isPaused, setIsPaused] = useState(false);

  useEffect(() => {
    if (isPaused) return;
    const timer = setInterval(() => {
      setActiveIndex((prev) => (prev + 1) % HERO_AGENT_NODES.length);
    }, 2600);
    return () => clearInterval(timer);
  }, [isPaused]);

  const activeAgent: AgentNodeData = HERO_AGENT_NODES[activeIndex];

  return (
    <div
      className="relative w-full rounded-2xl border border-[#1E3A5F] bg-[#0B1B32]/90 backdrop-blur-xl p-4 sm:p-5 glow-blue-soft overflow-hidden"
      onMouseEnter={() => setIsPaused(true)}
      onMouseLeave={() => setIsPaused(false)}
    >
      {/* Ambient subtle blue radial glow behind central core */}
      <div
        className="pointer-events-none absolute inset-0"
        style={{
          background:
            "radial-gradient(circle at 50% 48%, rgba(59, 130, 246, 0.18) 0%, rgba(16, 36, 64, 0.08) 42%, transparent 72%)",
        }}
      />

      {/* Top HUD Bar */}
      <div className="relative z-10 flex items-center justify-between gap-3 pb-3 border-b border-[#1E3A5F]/75">
        <div className="flex items-center gap-2">
          <span className="h-2 w-2 rounded-full bg-[#60A5FA] shadow-[0_0_10px_#60A5FA]" />
          <span className="font-mono text-[11px] tracking-wider text-[#A9BBD1] uppercase">
            Orchestration Topology · 10 Agents
          </span>
        </div>
        <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-[#1E3A5F] bg-[#102440]/90 px-2.5 py-0.5 font-mono text-[10px] text-[#60A5FA]">
          <span className="h-1.5 w-1.5 rounded-full bg-[#3B82F6] animate-pulse" />
          LIVE GRAPH ACTIVE
        </span>
      </div>

      {/* Main Constellation Canvas */}
      <div className="relative mx-auto mt-2 aspect-[720/570] w-full max-w-[680px]">
        {/* Floating Technical Status Labels */}
        <div className="pointer-events-none absolute left-1 top-2 z-20 hidden sm:flex items-center gap-1.5 rounded-md border border-[#1E3A5F] bg-[#102440]/90 px-2.5 py-1 backdrop-blur-md animate-float-gentle">
          <span className="h-1.5 w-1.5 rounded-full bg-[#60A5FA]" />
          <span className="font-mono text-[10px] tracking-wide text-[#A9BBD1]">
            TEXT-TO-WORKFLOW
          </span>
        </div>

        <div className="pointer-events-none absolute right-1 top-2 z-20 hidden sm:flex items-center gap-1.5 rounded-md border border-[#1E3A5F] bg-[#102440]/90 px-2.5 py-1 backdrop-blur-md animate-float-gentle-delayed">
          <span className="h-1.5 w-1.5 rounded-full bg-[#3B82F6]" />
          <span className="font-mono text-[10px] tracking-wide text-[#60A5FA]">
            RISK GUARDRAILS · ON
          </span>
        </div>

        <div className="pointer-events-none absolute left-1 bottom-2 z-20 hidden sm:flex items-center gap-1.5 rounded-md border border-[#1E3A5F] bg-[#102440]/90 px-2.5 py-1 backdrop-blur-md animate-float-gentle-delayed">
          <span className="h-1.5 w-1.5 rounded-full bg-[#60A5FA]" />
          <span className="font-mono text-[10px] tracking-wide text-[#A9BBD1]">
            SELF-HEALING · ARMED
          </span>
        </div>

        <div className="pointer-events-none absolute right-1 bottom-2 z-20 hidden sm:flex items-center gap-1.5 rounded-md border border-[#1E3A5F] bg-[#102440]/90 px-2.5 py-1 backdrop-blur-md animate-float-gentle">
          <span className="h-1.5 w-1.5 rounded-full bg-[#93C5FD]" />
          <span className="font-mono text-[10px] tracking-wide text-[#A9BBD1]">
            HUMAN APPROVAL GATE
          </span>
        </div>

        {/* SVG Orchestration Mesh */}
        <svg
          viewBox="0 0 720 570"
          className="h-full w-full overflow-visible"
          role="img"
          aria-label="NEXORA AI Multi-Agent Orchestration Visualization"
        >
          <defs>
            <radialGradient id="core-aura" cx="50%" cy="50%" r="50%">
              <stop offset="0%" stopColor="#3B82F6" stopOpacity="0.45" />
              <stop offset="55%" stopColor="#1D4ED8" stopOpacity="0.16" />
              <stop offset="100%" stopColor="#071426" stopOpacity="0" />
            </radialGradient>
            <linearGradient id="active-line-grad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#93C5FD" />
              <stop offset="50%" stopColor="#3B82F6" />
              <stop offset="100%" stopColor="#60A5FA" />
            </linearGradient>
            <filter id="node-glow" x="-30%" y="-30%" width="160%" height="160%">
              <feGaussianBlur stdDeviation="4" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {/* Background orbital architecture rings */}
          <circle cx={CX} cy={CY} r="135" fill="url(#core-aura)" />
          <ellipse
            cx={CX}
            cy={CY}
            rx={RX}
            ry={RY}
            fill="none"
            stroke="#1E3A5F"
            strokeOpacity="0.45"
            strokeWidth="1"
            strokeDasharray="4 6"
          />
          <circle
            cx={CX}
            cy={CY}
            r="112"
            fill="none"
            stroke="#1E3A5F"
            strokeOpacity="0.7"
            strokeWidth="1"
            strokeDasharray="6 6"
            className="animate-spin-slow"
            style={{ transformOrigin: "360px 285px" }}
          />
          <circle
            cx={CX}
            cy={CY}
            r="84"
            fill="none"
            stroke="#3B82F6"
            strokeOpacity="0.32"
            strokeWidth="1"
            strokeDasharray="2 5"
            className="animate-spin-reverse-slow"
            style={{ transformOrigin: "360px 285px" }}
          />

          {/* Connecting lines from central hub to all 10 specialized agent nodes */}
          {HERO_AGENT_NODES.map((agent, idx) => {
            const pos = getNodePosition(agent.angleDeg);
            const pathD = buildCurvedPath(CX, CY, pos.x, pos.y);
            const isActive = idx === activeIndex;

            return (
              <g key={agent.id}>
                {/* Base link */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={isActive ? "url(#active-line-grad)" : "#1E3A5F"}
                  strokeWidth={isActive ? 2.2 : 1.15}
                  strokeOpacity={isActive ? 0.95 : 0.65}
                  filter={isActive ? "url(#node-glow)" : undefined}
                  className="transition-all duration-300"
                />
                {/* Animated data flow stream */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={isActive ? "#93C5FD" : "#3B82F6"}
                  strokeWidth={isActive ? 2.4 : 1.2}
                  strokeOpacity={isActive ? 0.9 : 0.35}
                  strokeDasharray="5 11"
                  strokeLinecap="round"
                  className="animate-flow-dash"
                />
                {/* Glowing terminal dot on edge */}
                <circle
                  cx={pos.x}
                  cy={pos.y}
                  r={isActive ? 5 : 3}
                  fill={isActive ? "#60A5FA" : "#1E3A5F"}
                  stroke={isActive ? "#F8FAFC" : "#3B82F6"}
                  strokeWidth={isActive ? 1.5 : 1}
                />
              </g>
            );
          })}

          {/* Central NEXORA AI Orchestration Hub */}
          <g
            className="animate-pulse-ring"
            style={{ transformOrigin: "360px 285px" }}
          >
            <circle
              cx={CX}
              cy={CY}
              r="58"
              fill="#102440"
              stroke="#3B82F6"
              strokeOpacity="0.55"
              strokeWidth="1.5"
            />
          </g>
          <circle
            cx={CX}
            cy={CY}
            r="49"
            fill="#071426"
            stroke="#60A5FA"
            strokeOpacity="0.85"
            strokeWidth="1.75"
            filter="url(#node-glow)"
          />
          <circle
            cx={CX}
            cy={CY}
            r="41"
            fill="#142B49"
            fillOpacity="0.6"
            stroke="#1E3A5F"
            strokeWidth="1"
          />
          {/* Hub Emblem */}
          <path
            d={`M ${CX - 11} ${CY + 5} V ${CY - 13} L ${CX + 11} ${CY + 5} V ${CY - 13}`}
            fill="none"
            stroke="#60A5FA"
            strokeWidth="2.4"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
          <circle cx={CX} cy={CY - 4} r="2.3" fill="#F8FAFC" />
          <text
            x={CX}
            y={CY + 22}
            textAnchor="middle"
            fill="#F8FAFC"
            fontSize="10.5"
            fontWeight="700"
            letterSpacing="1.3"
          >
            NEXORA AI
          </text>
          <text
            x={CX}
            y={CY + 34}
            textAnchor="middle"
            fill="#60A5FA"
            fontSize="7.5"
            fontFamily="monospace"
            letterSpacing="0.8"
          >
            ORCHESTRATOR
          </text>
        </svg>

        {/* Interactive Positioned Agent Node Pills */}
        {HERO_AGENT_NODES.map((agent, idx) => {
          const pos = getNodePosition(agent.angleDeg);
          const Icon = AGENT_ICONS[agent.id] || BrainCircuit;
          const isActive = idx === activeIndex;

          const leftPct = (pos.x / 720) * 100;
          const topPct = (pos.y / 570) * 100;

          return (
            <button
              key={agent.id}
              type="button"
              onClick={() => setActiveIndex(idx)}
              onFocus={() => {
                setIsPaused(true);
                setActiveIndex(idx);
              }}
              style={{
                left: `${leftPct}%`,
                top: `${topPct}%`,
                transform: "translate(-50%, -50%)",
              }}
              className={`group absolute z-10 flex items-center gap-1.5 rounded-xl border px-2 py-1.5 sm:px-2.5 sm:py-1.5 text-left transition-all duration-300 cursor-pointer ${
                isActive
                  ? "border-[#60A5FA] bg-[#142B49] text-[#F8FAFC] shadow-[0_0_24px_rgba(59,130,246,0.45)] scale-105 z-20"
                  : "border-[#1E3A5F] bg-[#102440]/95 text-[#A9BBD1] hover:border-[#3B82F6]/70 hover:bg-[#142B49] hover:text-[#F8FAFC]"
              }`}
              aria-label={`Inspect ${agent.name}`}
            >
              <span
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg border transition-colors ${
                  isActive
                    ? "border-[#60A5FA]/70 bg-[#3B82F6]/25 text-[#93C5FD]"
                    : "border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA]"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
              </span>
              <span className="hidden sm:block leading-tight">
                <span className="block text-[11px] font-semibold whitespace-nowrap">
                  {agent.shortLabel}
                </span>
                <span className="block font-mono text-[9px] text-[#60A5FA]">
                  {agent.code}
                </span>
              </span>
            </button>
          );
        })}
      </div>

      {/* Bottom Active Agent Telemetry Strip */}
      <div className="relative z-10 mt-3 rounded-xl border border-[#1E3A5F] bg-[#071426]/90 px-4 py-3 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="rounded bg-[#142B49] border border-[#1E3A5F] px-1.5 py-0.5 font-mono text-[10px] text-[#60A5FA]">
              {activeAgent.code}
            </span>
            <p className="truncate text-xs sm:text-sm font-semibold text-[#F8FAFC]">
              {activeAgent.name}
            </p>
          </div>
          <p className="mt-1 text-xs text-[#A9BBD1] leading-relaxed">
            {activeAgent.role}
          </p>
        </div>
        <div className="shrink-0 self-start sm:self-center rounded-lg border border-[#3B82F6]/35 bg-[#102440] px-2.5 py-1 font-mono text-[10px] text-[#93C5FD] whitespace-nowrap">
          {activeAgent.statusText}
        </div>
      </div>
    </div>
  );
}
