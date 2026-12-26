import type { Metadata } from "next";
import { HistoryClient } from "@/components/history/HistoryClient";

export const metadata: Metadata = {
  title: "History — NEXORA AI",
  description:
    "Track workflow executions, agent activities, decisions, and audit trail events in NEXORA AI.",
};

export default function HistoryPage() {
  return <HistoryClient />;
}
