import type { Metadata } from "next";
import { RiskDecisionsClient } from "@/components/risk-decisions/RiskDecisionsClient";

export const metadata: Metadata = {
  title: "Risk & Decisions — NEXORA AI",
  description:
    "Identify operational risks, evaluate evidence, and review explainable AI decision recommendations in NEXORA AI.",
};

export default function RiskDecisionsPage() {
  return <RiskDecisionsClient />;
}
