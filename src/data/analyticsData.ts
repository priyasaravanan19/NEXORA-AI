export type AnalyticsDateRange = "7d" | "30d" | "90d" | "year";

export interface WorkflowAnalyticsRow {
  id: string;
  workflowName: string;
  totalExecutions: number;
  successCount: number;
  failureCount: number;
  avgDurationSeconds: number;
  humanReviewCount: number;
  tasksAutomated: number;
  manualTasks: number;
  lastExecuted: string;
  lastExecutedSort: number;
  topFailureReason: string;
}

export interface AgentPerformanceRow {
  id: string;
  agentName: string;
  tasksHandled: number;
  failedTasks: number;
  avgProcessingSeconds: number;
  primaryRole: string;
}

export interface ExecutionTimePoint {
  label: string;
  successful: number;
  failed: number;
}

export interface RiskAnalyticsSnapshot {
  totalRisksDetected: number;
  highPriorityRisks: number;
  resolvedRisks: number;
  decisionsGenerated: number;
  decisionsSentForHumanReview: number;
  categories: { category: string; count: number }[];
  trendPoints: { label: string; detected: number; resolved: number }[];
}

export interface AnalyticsRangeDataset {
  rangeLabel: string;
  comparisons: {
    executionsDelta: string;
    successRateDelta: string;
    durationDelta: string;
    automatedDelta: string;
    interventionDelta: string;
  };
  workflows: WorkflowAnalyticsRow[];
  agents: AgentPerformanceRow[];
  executionTimeline: ExecutionTimePoint[];
  riskSnapshot: RiskAnalyticsSnapshot;
  avgMinutesSavedPerAutomatedTask: number;
}

export interface AnalyticsNotification {
  id: string;
  message: string;
  time: string;
}

export const ANALYTICS_NOTIFICATIONS: AnalyticsNotification[] = [
  {
    id: "anl-1",
    message:
      "Scholarship Processing accounts for 29.9% of total workflow executions.",
    time: "12 mins ago",
  },
  {
    id: "anl-2",
    message:
      "Workflow success rate improved +1.8% compared to the previous period.",
    time: "1 hour ago",
  },
];

export const ANALYTICS_DATASETS: Record<
  AnalyticsDateRange,
  AnalyticsRangeDataset
> = {
  year: {
    rangeLabel: "This Year",
    comparisons: {
      executionsDelta: "+14.2% vs previous year",
      successRateDelta: "+1.8% vs previous period",
      durationDelta: "-18s faster avg duration",
      automatedDelta: "+19.4% tasks automated",
      interventionDelta: "-2.1% lower manual rate",
    },
    workflows: [
      {
        id: "wf-sch",
        workflowName: "Scholarship Processing",
        totalExecutions: 384,
        successCount: 368,
        failureCount: 16,
        avgDurationSeconds: 148,
        humanReviewCount: 58,
        tasksAutomated: 2610,
        manualTasks: 380,
        lastExecuted: "Dec 10, 2026 · 19:40",
        lastExecutedSort: 202612101940,
        topFailureReason: "Incomplete income certificate scan",
      },
      {
        id: "wf-inv",
        workflowName: "Invoice Verification",
        totalExecutions: 312,
        successCount: 297,
        failureCount: 15,
        avgDurationSeconds: 134,
        humanReviewCount: 36,
        tasksAutomated: 2140,
        manualTasks: 280,
        lastExecuted: "Dec 10, 2026 · 18:15",
        lastExecutedSort: 202612101815,
        topFailureReason: "Purchase order variance threshold exceeded",
      },
      {
        id: "wf-doc",
        workflowName: "Document Verification",
        totalExecutions: 268,
        successCount: 256,
        failureCount: 12,
        avgDurationSeconds: 118,
        humanReviewCount: 24,
        tasksAutomated: 1720,
        manualTasks: 210,
        lastExecuted: "Dec 10, 2026 · 11:05",
        lastExecutedSort: 202612101105,
        topFailureReason: "Low-resolution signature block",
      },
      {
        id: "wf-onb",
        workflowName: "Employee Onboarding",
        totalExecutions: 192,
        successCount: 178,
        failureCount: 14,
        avgDurationSeconds: 212,
        humanReviewCount: 22,
        tasksAutomated: 1180,
        manualTasks: 190,
        lastExecuted: "Dec 09, 2026 · 15:24",
        lastExecutedSort: 202612091524,
        topFailureReason: "Missing signed compliance attachment",
      },
      {
        id: "wf-po",
        workflowName: "Purchase Order Processing",
        totalExecutions: 128,
        successCount: 111,
        failureCount: 17,
        avgDurationSeconds: 246,
        humanReviewCount: 20,
        tasksAutomated: 810,
        manualTasks: 148,
        lastExecuted: "Dec 09, 2026 · 09:48",
        lastExecutedSort: 202612090948,
        topFailureReason: "Missing supplier tax clearance certificate",
      },
    ],
    agents: [
      {
        id: "ag-doc",
        agentName: "Document Intelligence Agent",
        tasksHandled: 1840,
        failedTasks: 38,
        avgProcessingSeconds: 1.8,
        primaryRole: "PDF & DOCX structured extraction",
      },
      {
        id: "ag-ver",
        agentName: "Verification Agent",
        tasksHandled: 1620,
        failedTasks: 24,
        avgProcessingSeconds: 1.4,
        primaryRole: "Field validation & duplicate checks",
      },
      {
        id: "ag-orc",
        agentName: "Orchestrator Agent",
        tasksHandled: 1284,
        failedTasks: 8,
        avgProcessingSeconds: 0.4,
        primaryRole: "Multi-agent execution routing",
      },
      {
        id: "ag-nlu",
        agentName: "NLU Agent",
        tasksHandled: 1284,
        failedTasks: 15,
        avgProcessingSeconds: 0.6,
        primaryRole: "Natural language intent parsing",
      },
      {
        id: "ag-pln",
        agentName: "Planning Agent",
        tasksHandled: 1284,
        failedTasks: 12,
        avgProcessingSeconds: 0.7,
        primaryRole: "Step decomposition & DAG compilation",
      },
      {
        id: "ag-rsk",
        agentName: "Risk Assessment Agent",
        tasksHandled: 1120,
        failedTasks: 34,
        avgProcessingSeconds: 1.1,
        primaryRole: "Anomaly scoring & evidence generation",
      },
      {
        id: "ag-dec",
        agentName: "Decision Agent",
        tasksHandled: 746,
        failedTasks: 14,
        avgProcessingSeconds: 0.8,
        primaryRole: "Policy-based recommendation synthesis",
      },
      {
        id: "ag-exe",
        agentName: "Execution Agent",
        tasksHandled: 490,
        failedTasks: 10,
        avgProcessingSeconds: 1.2,
        primaryRole: "Authorized operation dispatch",
      },
    ],
    executionTimeline: [
      { label: "Q1", successful: 246, failed: 18 },
      { label: "Q2", successful: 288, failed: 20 },
      { label: "Q3", successful: 322, failed: 19 },
      { label: "Q4", successful: 354, failed: 17 },
    ],
    riskSnapshot: {
      totalRisksDetected: 128,
      highPriorityRisks: 24,
      resolvedRisks: 86,
      decisionsGenerated: 112,
      decisionsSentForHumanReview: 46,
      categories: [
        { category: "Missing Information", count: 34 },
        { category: "Data Inconsistency", count: 29 },
        { category: "Duplicate Records", count: 22 },
        { category: "Document Mismatch", count: 19 },
        { category: "Policy Violation", count: 14 },
        { category: "Unusual Transaction", count: 10 },
      ],
      trendPoints: [
        { label: "Q1", detected: 28, resolved: 22 },
        { label: "Q2", detected: 34, resolved: 25 },
        { label: "Q3", detected: 35, resolved: 21 },
        { label: "Q4", detected: 31, resolved: 18 },
      ],
    },
    avgMinutesSavedPerAutomatedTask: 2.1,
  },
  "90d": {
    rangeLabel: "Last 90 Days",
    comparisons: {
      executionsDelta: "+9.6% vs prior 90 days",
      successRateDelta: "+1.2% vs prior 90 days",
      durationDelta: "-11s faster avg duration",
      automatedDelta: "+12.8% tasks automated",
      interventionDelta: "-1.4% lower manual rate",
    },
    workflows: [
      {
        id: "wf-sch",
        workflowName: "Scholarship Processing",
        totalExecutions: 128,
        successCount: 123,
        failureCount: 5,
        avgDurationSeconds: 142,
        humanReviewCount: 19,
        tasksAutomated: 870,
        manualTasks: 124,
        lastExecuted: "Dec 10, 2026 · 19:40",
        lastExecutedSort: 202612101940,
        topFailureReason: "Incomplete income certificate scan",
      },
      {
        id: "wf-inv",
        workflowName: "Invoice Verification",
        totalExecutions: 104,
        successCount: 99,
        failureCount: 5,
        avgDurationSeconds: 130,
        humanReviewCount: 12,
        tasksAutomated: 712,
        manualTasks: 90,
        lastExecuted: "Dec 10, 2026 · 18:15",
        lastExecutedSort: 202612101815,
        topFailureReason: "Purchase order variance threshold exceeded",
      },
      {
        id: "wf-doc",
        workflowName: "Document Verification",
        totalExecutions: 88,
        successCount: 84,
        failureCount: 4,
        avgDurationSeconds: 115,
        humanReviewCount: 8,
        tasksAutomated: 572,
        manualTasks: 68,
        lastExecuted: "Dec 10, 2026 · 11:05",
        lastExecutedSort: 202612101105,
        topFailureReason: "Low-resolution signature block",
      },
      {
        id: "wf-onb",
        workflowName: "Employee Onboarding",
        totalExecutions: 64,
        successCount: 60,
        failureCount: 4,
        avgDurationSeconds: 206,
        humanReviewCount: 7,
        tasksAutomated: 392,
        manualTasks: 62,
        lastExecuted: "Dec 09, 2026 · 15:24",
        lastExecutedSort: 202612091524,
        topFailureReason: "Missing signed compliance attachment",
      },
      {
        id: "wf-po",
        workflowName: "Purchase Order Processing",
        totalExecutions: 42,
        successCount: 37,
        failureCount: 5,
        avgDurationSeconds: 238,
        humanReviewCount: 6,
        tasksAutomated: 268,
        manualTasks: 48,
        lastExecuted: "Dec 09, 2026 · 09:48",
        lastExecutedSort: 202612090948,
        topFailureReason: "Missing supplier tax clearance certificate",
      },
    ],
    agents: [
      {
        id: "ag-doc",
        agentName: "Document Intelligence Agent",
        tasksHandled: 612,
        failedTasks: 11,
        avgProcessingSeconds: 1.7,
        primaryRole: "PDF & DOCX structured extraction",
      },
      {
        id: "ag-ver",
        agentName: "Verification Agent",
        tasksHandled: 540,
        failedTasks: 8,
        avgProcessingSeconds: 1.3,
        primaryRole: "Field validation & duplicate checks",
      },
      {
        id: "ag-orc",
        agentName: "Orchestrator Agent",
        tasksHandled: 426,
        failedTasks: 2,
        avgProcessingSeconds: 0.4,
        primaryRole: "Multi-agent execution routing",
      },
      {
        id: "ag-nlu",
        agentName: "NLU Agent",
        tasksHandled: 426,
        failedTasks: 4,
        avgProcessingSeconds: 0.6,
        primaryRole: "Natural language intent parsing",
      },
      {
        id: "ag-pln",
        agentName: "Planning Agent",
        tasksHandled: 426,
        failedTasks: 4,
        avgProcessingSeconds: 0.7,
        primaryRole: "Step decomposition & DAG compilation",
      },
      {
        id: "ag-rsk",
        agentName: "Risk Assessment Agent",
        tasksHandled: 374,
        failedTasks: 10,
        avgProcessingSeconds: 1.1,
        primaryRole: "Anomaly scoring & evidence generation",
      },
      {
        id: "ag-dec",
        agentName: "Decision Agent",
        tasksHandled: 242,
        failedTasks: 4,
        avgProcessingSeconds: 0.8,
        primaryRole: "Policy-based recommendation synthesis",
      },
      {
        id: "ag-exe",
        agentName: "Execution Agent",
        tasksHandled: 160,
        failedTasks: 3,
        avgProcessingSeconds: 1.2,
        primaryRole: "Authorized operation dispatch",
      },
    ],
    executionTimeline: [
      { label: "Month 1", successful: 124, failed: 8 },
      { label: "Month 2", successful: 136, failed: 8 },
      { label: "Month 3", successful: 143, failed: 7 },
    ],
    riskSnapshot: {
      totalRisksDetected: 44,
      highPriorityRisks: 9,
      resolvedRisks: 31,
      decisionsGenerated: 39,
      decisionsSentForHumanReview: 16,
      categories: [
        { category: "Missing Information", count: 12 },
        { category: "Data Inconsistency", count: 10 },
        { category: "Duplicate Records", count: 8 },
        { category: "Document Mismatch", count: 6 },
        { category: "Policy Violation", count: 5 },
        { category: "Unusual Transaction", count: 3 },
      ],
      trendPoints: [
        { label: "Month 1", detected: 14, resolved: 11 },
        { label: "Month 2", detected: 16, resolved: 11 },
        { label: "Month 3", detected: 14, resolved: 9 },
      ],
    },
    avgMinutesSavedPerAutomatedTask: 2.1,
  },
  "30d": {
    rangeLabel: "Last 30 Days",
    comparisons: {
      executionsDelta: "+6.8% vs prior 30 days",
      successRateDelta: "+0.9% vs prior 30 days",
      durationDelta: "-9s faster avg duration",
      automatedDelta: "+8.4% tasks automated",
      interventionDelta: "-0.8% lower manual rate",
    },
    workflows: [
      {
        id: "wf-sch",
        workflowName: "Scholarship Processing",
        totalExecutions: 48,
        successCount: 46,
        failureCount: 2,
        avgDurationSeconds: 139,
        humanReviewCount: 7,
        tasksAutomated: 326,
        manualTasks: 44,
        lastExecuted: "Dec 10, 2026 · 19:40",
        lastExecutedSort: 202612101940,
        topFailureReason: "Incomplete income certificate scan",
      },
      {
        id: "wf-inv",
        workflowName: "Invoice Verification",
        totalExecutions: 39,
        successCount: 37,
        failureCount: 2,
        avgDurationSeconds: 128,
        humanReviewCount: 5,
        tasksAutomated: 268,
        manualTasks: 32,
        lastExecuted: "Dec 10, 2026 · 18:15",
        lastExecutedSort: 202612101815,
        topFailureReason: "Purchase order variance threshold exceeded",
      },
      {
        id: "wf-doc",
        workflowName: "Document Verification",
        totalExecutions: 32,
        successCount: 31,
        failureCount: 1,
        avgDurationSeconds: 112,
        humanReviewCount: 3,
        tasksAutomated: 210,
        manualTasks: 24,
        lastExecuted: "Dec 10, 2026 · 11:05",
        lastExecutedSort: 202612101105,
        topFailureReason: "Low-resolution signature block",
      },
      {
        id: "wf-onb",
        workflowName: "Employee Onboarding",
        totalExecutions: 24,
        successCount: 23,
        failureCount: 1,
        avgDurationSeconds: 198,
        humanReviewCount: 3,
        tasksAutomated: 146,
        manualTasks: 22,
        lastExecuted: "Dec 09, 2026 · 15:24",
        lastExecutedSort: 202612091524,
        topFailureReason: "Missing signed compliance attachment",
      },
      {
        id: "wf-po",
        workflowName: "Purchase Order Processing",
        totalExecutions: 17,
        successCount: 15,
        failureCount: 2,
        avgDurationSeconds: 232,
        humanReviewCount: 3,
        tasksAutomated: 108,
        manualTasks: 18,
        lastExecuted: "Dec 09, 2026 · 09:48",
        lastExecutedSort: 202612090948,
        topFailureReason: "Missing supplier tax clearance certificate",
      },
    ],
    agents: [
      {
        id: "ag-doc",
        agentName: "Document Intelligence Agent",
        tasksHandled: 228,
        failedTasks: 4,
        avgProcessingSeconds: 1.7,
        primaryRole: "PDF & DOCX structured extraction",
      },
      {
        id: "ag-ver",
        agentName: "Verification Agent",
        tasksHandled: 204,
        failedTasks: 3,
        avgProcessingSeconds: 1.3,
        primaryRole: "Field validation & duplicate checks",
      },
      {
        id: "ag-orc",
        agentName: "Orchestrator Agent",
        tasksHandled: 160,
        failedTasks: 1,
        avgProcessingSeconds: 0.4,
        primaryRole: "Multi-agent execution routing",
      },
      {
        id: "ag-nlu",
        agentName: "NLU Agent",
        tasksHandled: 160,
        failedTasks: 1,
        avgProcessingSeconds: 0.6,
        primaryRole: "Natural language intent parsing",
      },
      {
        id: "ag-pln",
        agentName: "Planning Agent",
        tasksHandled: 160,
        failedTasks: 1,
        avgProcessingSeconds: 0.7,
        primaryRole: "Step decomposition & DAG compilation",
      },
      {
        id: "ag-rsk",
        agentName: "Risk Assessment Agent",
        tasksHandled: 140,
        failedTasks: 4,
        avgProcessingSeconds: 1.0,
        primaryRole: "Anomaly scoring & evidence generation",
      },
      {
        id: "ag-dec",
        agentName: "Decision Agent",
        tasksHandled: 92,
        failedTasks: 2,
        avgProcessingSeconds: 0.8,
        primaryRole: "Policy-based recommendation synthesis",
      },
      {
        id: "ag-exe",
        agentName: "Execution Agent",
        tasksHandled: 54,
        failedTasks: 1,
        avgProcessingSeconds: 1.1,
        primaryRole: "Authorized operation dispatch",
      },
    ],
    executionTimeline: [
      { label: "Week 1", successful: 34, failed: 2 },
      { label: "Week 2", successful: 38, failed: 2 },
      { label: "Week 3", successful: 39, failed: 2 },
      { label: "Week 4", successful: 41, failed: 2 },
    ],
    riskSnapshot: {
      totalRisksDetected: 18,
      highPriorityRisks: 4,
      resolvedRisks: 12,
      decisionsGenerated: 15,
      decisionsSentForHumanReview: 7,
      categories: [
        { category: "Missing Information", count: 5 },
        { category: "Data Inconsistency", count: 4 },
        { category: "Duplicate Records", count: 3 },
        { category: "Document Mismatch", count: 3 },
        { category: "Policy Violation", count: 2 },
        { category: "Unusual Transaction", count: 1 },
      ],
      trendPoints: [
        { label: "Week 1", detected: 5, resolved: 4 },
        { label: "Week 2", detected: 4, resolved: 3 },
        { label: "Week 3", detected: 5, resolved: 3 },
        { label: "Week 4", detected: 4, resolved: 2 },
      ],
    },
    avgMinutesSavedPerAutomatedTask: 2.1,
  },
  "7d": {
    rangeLabel: "Last 7 Days",
    comparisons: {
      executionsDelta: "+4.5% vs prior 7 days",
      successRateDelta: "+0.6% vs prior 7 days",
      durationDelta: "-6s faster avg duration",
      automatedDelta: "+5.2% tasks automated",
      interventionDelta: "-0.5% lower manual rate",
    },
    workflows: [
      {
        id: "wf-sch",
        workflowName: "Scholarship Processing",
        totalExecutions: 14,
        successCount: 13,
        failureCount: 1,
        avgDurationSeconds: 136,
        humanReviewCount: 2,
        tasksAutomated: 94,
        manualTasks: 12,
        lastExecuted: "Dec 10, 2026 · 19:40",
        lastExecutedSort: 202612101940,
        topFailureReason: "Incomplete income certificate scan",
      },
      {
        id: "wf-inv",
        workflowName: "Invoice Verification",
        totalExecutions: 11,
        successCount: 11,
        failureCount: 0,
        avgDurationSeconds: 125,
        humanReviewCount: 2,
        tasksAutomated: 76,
        manualTasks: 9,
        lastExecuted: "Dec 10, 2026 · 18:15",
        lastExecutedSort: 202612101815,
        topFailureReason: "Purchase order variance threshold exceeded",
      },
      {
        id: "wf-doc",
        workflowName: "Document Verification",
        totalExecutions: 9,
        successCount: 9,
        failureCount: 0,
        avgDurationSeconds: 110,
        humanReviewCount: 1,
        tasksAutomated: 60,
        manualTasks: 7,
        lastExecuted: "Dec 10, 2026 · 11:05",
        lastExecutedSort: 202612101105,
        topFailureReason: "Low-resolution signature block",
      },
      {
        id: "wf-onb",
        workflowName: "Employee Onboarding",
        totalExecutions: 7,
        successCount: 7,
        failureCount: 0,
        avgDurationSeconds: 194,
        humanReviewCount: 1,
        tasksAutomated: 42,
        manualTasks: 6,
        lastExecuted: "Dec 09, 2026 · 15:24",
        lastExecutedSort: 202612091524,
        topFailureReason: "Missing signed compliance attachment",
      },
      {
        id: "wf-po",
        workflowName: "Purchase Order Processing",
        totalExecutions: 5,
        successCount: 4,
        failureCount: 1,
        avgDurationSeconds: 228,
        humanReviewCount: 1,
        tasksAutomated: 32,
        manualTasks: 5,
        lastExecuted: "Dec 09, 2026 · 09:48",
        lastExecutedSort: 202612090948,
        topFailureReason: "Missing supplier tax clearance certificate",
      },
    ],
    agents: [
      {
        id: "ag-doc",
        agentName: "Document Intelligence Agent",
        tasksHandled: 64,
        failedTasks: 1,
        avgProcessingSeconds: 1.7,
        primaryRole: "PDF & DOCX structured extraction",
      },
      {
        id: "ag-ver",
        agentName: "Verification Agent",
        tasksHandled: 58,
        failedTasks: 1,
        avgProcessingSeconds: 1.3,
        primaryRole: "Field validation & duplicate checks",
      },
      {
        id: "ag-orc",
        agentName: "Orchestrator Agent",
        tasksHandled: 46,
        failedTasks: 0,
        avgProcessingSeconds: 0.4,
        primaryRole: "Multi-agent execution routing",
      },
      {
        id: "ag-nlu",
        agentName: "NLU Agent",
        tasksHandled: 46,
        failedTasks: 0,
        avgProcessingSeconds: 0.6,
        primaryRole: "Natural language intent parsing",
      },
      {
        id: "ag-pln",
        agentName: "Planning Agent",
        tasksHandled: 46,
        failedTasks: 0,
        avgProcessingSeconds: 0.7,
        primaryRole: "Step decomposition & DAG compilation",
      },
      {
        id: "ag-rsk",
        agentName: "Risk Assessment Agent",
        tasksHandled: 40,
        failedTasks: 1,
        avgProcessingSeconds: 1.0,
        primaryRole: "Anomaly scoring & evidence generation",
      },
      {
        id: "ag-dec",
        agentName: "Decision Agent",
        tasksHandled: 27,
        failedTasks: 0,
        avgProcessingSeconds: 0.8,
        primaryRole: "Policy-based recommendation synthesis",
      },
      {
        id: "ag-exe",
        agentName: "Execution Agent",
        tasksHandled: 16,
        failedTasks: 0,
        avgProcessingSeconds: 1.1,
        primaryRole: "Authorized operation dispatch",
      },
    ],
    executionTimeline: [
      { label: "Mon", successful: 6, failed: 0 },
      { label: "Tue", successful: 7, failed: 1 },
      { label: "Wed", successful: 6, failed: 0 },
      { label: "Thu", successful: 8, failed: 0 },
      { label: "Fri", successful: 9, failed: 1 },
      { label: "Sat", successful: 4, failed: 0 },
      { label: "Sun", successful: 4, failed: 0 },
    ],
    riskSnapshot: {
      totalRisksDetected: 6,
      highPriorityRisks: 2,
      resolvedRisks: 4,
      decisionsGenerated: 5,
      decisionsSentForHumanReview: 3,
      categories: [
        { category: "Missing Information", count: 2 },
        { category: "Data Inconsistency", count: 1 },
        { category: "Duplicate Records", count: 1 },
        { category: "Document Mismatch", count: 1 },
        { category: "Policy Violation", count: 1 },
        { category: "Unusual Transaction", count: 0 },
      ],
      trendPoints: [
        { label: "Mon–Tue", detected: 2, resolved: 2 },
        { label: "Wed–Thu", detected: 2, resolved: 1 },
        { label: "Fri–Sun", detected: 2, resolved: 1 },
      ],
    },
    avgMinutesSavedPerAutomatedTask: 2.1,
  },
};

export function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = Math.round(seconds % 60);
  return `${mins}m ${String(secs).padStart(2, "0")}s`;
}

export function computeAnalyticsSummary(dataset: AnalyticsRangeDataset) {
  const totalExecutions = dataset.workflows.reduce(
    (sum, w) => sum + w.totalExecutions,
    0
  );
  const successfulExecutions = dataset.workflows.reduce(
    (sum, w) => sum + w.successCount,
    0
  );
  const failedExecutions = dataset.workflows.reduce(
    (sum, w) => sum + w.failureCount,
    0
  );
  const successRatePct =
    totalExecutions > 0 ? (successfulExecutions / totalExecutions) * 100 : 0;

  const weightedDurationSum = dataset.workflows.reduce(
    (sum, w) => sum + w.avgDurationSeconds * w.totalExecutions,
    0
  );
  const avgDurationSec =
    totalExecutions > 0 ? Math.round(weightedDurationSum / totalExecutions) : 0;

  const tasksAutomated = dataset.workflows.reduce(
    (sum, w) => sum + w.tasksAutomated,
    0
  );
  const manualTasks = dataset.workflows.reduce(
    (sum, w) => sum + w.manualTasks,
    0
  );
  const totalTasks = tasksAutomated + manualTasks;
  const humanInterventionPct =
    totalTasks > 0 ? (manualTasks / totalTasks) * 100 : 0;

  const totalAgentTasks = dataset.agents.reduce(
    (sum, a) => sum + a.tasksHandled,
    0
  );

  // Calculated Operational Insights directly from underlying records
  const mostFrequentWorkflow = [...dataset.workflows].sort(
    (a, b) => b.totalExecutions - a.totalExecutions
  )[0];
  const highestVolumeAgent = [...dataset.agents].sort(
    (a, b) => b.tasksHandled - a.tasksHandled
  )[0];
  const longestDurationWorkflow = [...dataset.workflows].sort(
    (a, b) => b.avgDurationSeconds - a.avgDurationSeconds
  )[0];
  const highestFailureWorkflow = [...dataset.workflows].sort(
    (a, b) => b.failureCount - a.failureCount
  )[0];

  const hoursSaved = Math.round(
    (tasksAutomated * dataset.avgMinutesSavedPerAutomatedTask) / 60
  );

  return {
    totalExecutions,
    successfulExecutions,
    failedExecutions,
    successRateText: `${successRatePct.toFixed(1)}%`,
    avgDurationText: formatDuration(avgDurationSec),
    tasksAutomated,
    manualTasks,
    totalTasks,
    humanInterventionPct: Number(humanInterventionPct.toFixed(1)),
    humanInterventionText: `${humanInterventionPct.toFixed(1)}%`,
    totalAgentTasks,
    hoursSaved,
    insights: {
      mostFrequentWorkflow,
      highestVolumeAgent,
      longestDurationWorkflow,
      highestFailureWorkflow,
    },
  };
}
