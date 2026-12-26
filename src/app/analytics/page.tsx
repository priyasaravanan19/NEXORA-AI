import type { Metadata } from "next";
import { AnalyticsClient } from "@/components/analytics/AnalyticsClient";

export const metadata: Metadata = {
  title: "Analytics — NEXORA AI",
  description:
    "Understand workflow performance, AI agent efficiency, operational risks, and automation outcomes in NEXORA AI.",
};

export default function AnalyticsPage() {
  return <AnalyticsClient />;
}
