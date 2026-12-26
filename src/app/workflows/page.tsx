import type { Metadata } from "next";
import { WorkflowsClient } from "@/components/workflows/WorkflowsClient";

export const metadata: Metadata = {
  title: "Workflows — NEXORA AI",
  description:
    "Create, manage, inspect, and monitor your automated multi-agent workflows in NEXORA AI.",
};

export default function WorkflowsPage() {
  return <WorkflowsClient />;
}
