
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export interface BackendAnalysis {
  command_id: string;
  command: string;
  workflow_type: string;
  category: string;
  intent: string;
  total_steps: number;
  workflow_steps: {
    step: number;
    task: string;
    assigned_agent: string;
    status: string;
  }[];
  requires_human_approval: boolean;
  status: string;
  created_at: string;
}

export async function analyzeCommand(command: string) {
  const response = await fetch(
    `${API_BASE_URL}/api/commands/analyze`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ command }),
    }
  );

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : "Command analysis failed."
    );
  }

  return data.analysis as BackendAnalysis;
}

export async function getRecentCommands() {
  const response = await fetch(
    `${API_BASE_URL}/api/commands/recent`,
    { cache: "no-store" }
  );

  if (!response.ok) {
    throw new Error("Unable to fetch recent commands.");
  }

  return response.json();
}
