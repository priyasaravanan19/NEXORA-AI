import type { Metadata } from "next";
import { DashboardClient } from "@/components/dashboard/DashboardClient";

export const metadata: Metadata = {
  title: "Dashboard — NEXORA AI",
  description:
    "Monitor your intelligent workflows, specialized AI agents, and pending human approvals in NEXORA AI.",
};

export default function DashboardPage() {
  return <DashboardClient />;
}
