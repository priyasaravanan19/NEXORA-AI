import React from "react";
import {
  TrendingUp,
  Cpu,
  Clock,
  AlertCircle,
  UserCheck,
} from "lucide-react";
import {
  AgentPerformanceRow,
  WorkflowAnalyticsRow,
  formatDuration,
} from "@/data/analyticsData";

interface OperationalInsightsSectionProps {
  mostFrequentWorkflow: WorkflowAnalyticsRow;
  highestVolumeAgent: AgentPerformanceRow;
  longestDurationWorkflow: WorkflowAnalyticsRow;
  highestFailureWorkflow: WorkflowAnalyticsRow;
  totalExecutions: number;
  totalAgentTasks: number;
  humanInterventionText: string;
}

export function OperationalInsightsSection({
  mostFrequentWorkflow,
  highestVolumeAgent,
  longestDurationWorkflow,
  highestFailureWorkflow,
  totalExecutions,
  totalAgentTasks,
  humanInterventionText,
}: OperationalInsightsSectionProps) {
  const workflowShare =
    totalExecutions > 0
      ? ((mostFrequentWorkflow.totalExecutions / totalExecutions) * 100).toFixed(
          1
        )
      : "0.0";
  const agentShare =
    totalAgentTasks > 0
      ? ((highestVolumeAgent.tasksHandled / totalAgentTasks) * 100).toFixed(1)
      : "0.0";

  const insights = [
    {
      label: "Most Frequently Executed Workflow",
      value: mostFrequentWorkflow.workflowName,
      explanation: `Accounts for ${mostFrequentWorkflow.totalExecutions} runs (${workflowShare}% of total workflow executions).`,
      icon: TrendingUp,
    },
    {
      label: "Agent With Highest Task Volume",
      value: highestVolumeAgent.agentName,
      explanation: `Handled ${highestVolumeAgent.tasksHandled.toLocaleString("en-US")} tasks (${agentShare}% of total agent workload).`,
      icon: Cpu,
    },
    {
      label: "Longest Average Execution Time",
      value: `${longestDurationWorkflow.workflowName} (${formatDuration(longestDurationWorkflow.avgDurationSeconds)})`,
      explanation: `Driven by multi-step supplier compliance and threshold verification checks.`,
      icon: Clock,
    },
    {
      label: "Most Common Failure Reason",
      value: highestFailureWorkflow.topFailureReason,
      explanation: `Observed in ${highestFailureWorkflow.workflowName} (${highestFailureWorkflow.failureCount} failed runs).`,
      icon: AlertCircle,
    },
    {
      label: "Tasks Requiring Human Review",
      value: humanInterventionText,
      explanation: `Share of total workflow tasks routed through mandatory human governance checkpoints.`,
      icon: UserCheck,
    },
  ];

  return (
    <section aria-label="Operational Insights" className="space-y-4">
      <div>
        <h2 className="text-lg font-semibold text-[#F8FAFC]">
          Operational Insights
        </h2>
        <p className="text-xs text-[#A9BBD1] mt-0.5">
          Key observations calculated directly from the active workflow and
          agent records.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4">
        {insights.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.label}
              className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4.5 flex flex-col justify-between gap-3"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-[#60A5FA]">
                    {item.label}
                  </span>
                  <Icon className="w-4 h-4 shrink-0 text-[#60A5FA]" />
                </div>
                <p className="mt-2.5 text-sm font-bold text-[#F8FAFC] leading-snug">
                  {item.value}
                </p>
              </div>
              <p className="text-xs text-[#A9BBD1] leading-relaxed">
                {item.explanation}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
