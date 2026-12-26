import type { Metadata } from "next";
import { AgentsClient } from "@/components/ai-agents/AgentsClient";

export const metadata: Metadata = {
  title: "AI Agents — NEXORA AI",
  description:
    "Monitor and inspect the eight specialized AI agents powering NEXORA AI workflows.",
};

export default function AiAgentsPage() {
  return <AgentsClient />;
}
