import type { Metadata } from "next";
import { CommandCenterClient } from "@/components/command-center/CommandCenterClient";

export const metadata: Metadata = {
  title: "Command Center — NEXORA AI",
  description:
    "Give natural language instructions and preview coordinated multi-agent workflow plans in NEXORA AI.",
};

export default function CommandCenterPage() {
  return <CommandCenterClient />;
}
