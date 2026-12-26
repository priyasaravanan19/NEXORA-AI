import type { Metadata } from "next";
import { ApprovalsClient } from "@/components/approvals/ApprovalsClient";

export const metadata: Metadata = {
  title: "Approvals — NEXORA AI",
  description:
    "Review AI recommendations, inspect supporting evidence, and authorize workflow actions in NEXORA AI.",
};

export default function ApprovalsPage() {
  return <ApprovalsClient />;
}
