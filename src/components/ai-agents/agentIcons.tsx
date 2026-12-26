import React from "react";
import {
  Network,
  MessageSquare,
  Workflow,
  FileSearch,
  ShieldCheck,
  ShieldAlert,
  BrainCircuit,
  Zap,
} from "lucide-react";
import { AgentIconKey, AgentSimStatus } from "@/data/aiAgentsData";

export const AGENT_ICON_MAP: Record<
  AgentIconKey,
  React.ComponentType<{ className?: string }>
> = {
  network: Network,
  "message-square": MessageSquare,
  workflow: Workflow,
  "file-search": FileSearch,
  "shield-check": ShieldCheck,
  "shield-alert": ShieldAlert,
  "brain-circuit": BrainCircuit,
  zap: Zap,
};

export const AGENT_STATUS_BADGE: Record<
  AgentSimStatus,
  { badge: string; dot: string }
> = {
  Active: {
    badge: "border-[#3B82F6]/55 bg-[#142B49] text-[#60A5FA]",
    dot: "bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]",
  },
  Idle: {
    badge: "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]",
    dot: "bg-[#A9BBD1]/55",
  },
  "Attention Required": {
    badge: "border-[#60A5FA]/70 bg-[#1D4ED8]/25 text-[#DBEAFE]",
    dot: "bg-[#93C5FD] ring-2 ring-[#3B82F6]/45",
  },
};
