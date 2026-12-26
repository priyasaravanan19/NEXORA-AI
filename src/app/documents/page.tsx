import type { Metadata } from "next";
import { DocumentsClient } from "@/components/documents/DocumentsClient";

export const metadata: Metadata = {
  title: "Documents — NEXORA AI",
  description:
    "Upload, organise, and review documents processed by NEXORA AI workflows.",
};

export default function DocumentsPage() {
  return <DocumentsClient />;
}
