export type ActivityCategory =
  | "Workflow Events"
  | "Agent Events"
  | "Document Events"
  | "Risk Events"
  | "Approval Events"
  | "System Events";

export type ActivityTypeLabel =
  | "Workflow Created"
  | "Workflow Executed"
  | "Agent Started"
  | "Agent Completed"
  | "Document Processed"
  | "Risk Detected"
  | "Decision Generated"
  | "Approval Granted"
  | "Approval Rejected"
  | "Execution Failed";

export type HistoryDateRange = "all" | "today" | "7d" | "30d";

export interface ActivityTimelineEntry {
  id: string;
  type: ActivityTypeLabel;
  category: ActivityCategory;
  title: string;
  description: string;
  workflow: string;
  responsible: string;
  timestamp: string;
  daysAgo: number;
  status: "Completed" | "Active" | "Attention" | "Declined";
  linkedExecutionId?: string;
}

export type ExecutionStatus =
  | "Completed"
  | "Running"
  | "Failed"
  | "Cancelled"
  | "Awaiting Approval";

export interface ExecutionAgentActivityItem {
  agentName: string;
  task: string;
  status: "Completed" | "Running" | "Attention" | "Standby";
}

export interface ExecutionStepDetail {
  stepName: string;
  agentResponsible: string;
  timeRange: string;
  result: string;
  status: "Completed" | "Running" | "Failed" | "Pending";
}

export interface ExecutionRelatedRecord {
  label: string;
  recordId: string;
  href: string;
}

export interface WorkflowExecutionRecord {
  id: string;
  workflowName: string;
  triggeredBy: string;
  agentsInvolvedCount: number;
  startedAt: string;
  completedAt: string;
  duration: string;
  status: ExecutionStatus;
  sortKey: number;
  daysAgo: number;
  agentActivity: ExecutionAgentActivityItem[];
  steps: ExecutionStepDetail[];
  issuesAndErrors: string[];
  relatedRecords: ExecutionRelatedRecord[];
}

export interface AuditTrailEntry {
  eventId: string;
  action: string;
  actor: string;
  timestamp: string;
  relatedRecord: string;
  description: string;
}

export interface HistoryNotificationItem {
  id: string;
  message: string;
  time: string;
}

export const HISTORY_SUMMARY_CARDS = [
  {
    id: "total",
    label: "Total Activities",
    value: "1,284",
    description: "Recorded workflow, agent, and audit events",
    indicatorPct: 100,
  },
  {
    id: "success",
    label: "Successful Executions",
    value: "968",
    description: "Completed without unrecovered errors",
    indicatorPct: 75,
  },
  {
    id: "failed",
    label: "Failed Executions",
    value: "42",
    description: "Halted or escalated after retry checks",
    indicatorPct: 16,
  },
  {
    id: "pending",
    label: "Pending Actions",
    value: "24",
    description: "Awaiting human approval or follow-up",
    indicatorPct: 28,
  },
] as const;

export const HISTORY_NOTIFICATIONS: HistoryNotificationItem[] = [
  {
    id: "hn-1",
    message: "EXE-3094 paused at Human Approval checkpoint for Scholarship batch.",
    time: "4 mins ago",
  },
  {
    id: "hn-2",
    message: "EXE-3089 halted after missing supplier tax certificate check.",
    time: "1 day ago",
  },
];

export const ACTIVITY_CATEGORIES: ("All Activities" | ActivityCategory)[] = [
  "All Activities",
  "Workflow Events",
  "Agent Events",
  "Document Events",
  "Risk Events",
  "Approval Events",
  "System Events",
];

export const ACTIVITY_TIMELINE_ENTRIES: ActivityTimelineEntry[] = [
  {
    id: "ACT-9410",
    type: "Decision Generated",
    category: "Agent Events",
    title: "Decision Generated",
    description:
      "Compiled recommendation packet for 21 eligible scholarship applications and isolated 3 records for review.",
    workflow: "Scholarship Application Processing",
    responsible: "Decision Agent",
    timestamp: "Dec 10, 2026 · 19:42",
    daysAgo: 0,
    status: "Active",
    linkedExecutionId: "EXE-3094",
  },
  {
    id: "ACT-9409",
    type: "Risk Detected",
    category: "Risk Events",
    title: "Risk Detected",
    description:
      "Identified duplicate applicant national ID across APP-2026-0194 and APP-2026-0168.",
    workflow: "Scholarship Application Processing",
    responsible: "Risk Assessment Agent",
    timestamp: "Dec 10, 2026 · 19:41",
    daysAgo: 0,
    status: "Attention",
    linkedExecutionId: "EXE-3094",
  },
  {
    id: "ACT-9408",
    type: "Document Processed",
    category: "Document Events",
    title: "Document Processed",
    description:
      "Extracted structured fields from 72 student transcripts and income certificates.",
    workflow: "Scholarship Application Processing",
    responsible: "Document Intelligence Agent",
    timestamp: "Dec 10, 2026 · 19:40",
    daysAgo: 0,
    status: "Completed",
    linkedExecutionId: "EXE-3094",
  },
  {
    id: "ACT-9406",
    type: "Approval Granted",
    category: "Approval Events",
    title: "Approval Granted",
    description:
      "Authorized Q4 Vendor Invoice Batch #18 after zero-variance PO verification.",
    workflow: "Invoice Verification",
    responsible: "Priya Sharma",
    timestamp: "Dec 10, 2026 · 17:14",
    daysAgo: 0,
    status: "Completed",
    linkedExecutionId: "EXE-3092",
  },
  {
    id: "ACT-9404",
    type: "Agent Completed",
    category: "Agent Events",
    title: "Agent Completed",
    description:
      "Completed PO line-item reconciliation for 18 commercial vendor invoices.",
    workflow: "Invoice Verification",
    responsible: "Verification Agent",
    timestamp: "Dec 10, 2026 · 17:12",
    daysAgo: 0,
    status: "Completed",
    linkedExecutionId: "EXE-3092",
  },
  {
    id: "ACT-9401",
    type: "Workflow Executed",
    category: "Workflow Events",
    title: "Workflow Executed",
    description:
      "Completed Document Verification pipeline across 42 compliance PDF submissions.",
    workflow: "Document Verification",
    responsible: "Orchestrator Agent",
    timestamp: "Dec 10, 2026 · 11:05",
    daysAgo: 0,
    status: "Completed",
    linkedExecutionId: "EXE-3091",
  },
  {
    id: "ACT-9398",
    type: "Agent Started",
    category: "Agent Events",
    title: "Agent Started",
    description:
      "Initiated onboarding compliance parsing for December engineering cohort.",
    workflow: "Employee Onboarding",
    responsible: "Planning Agent",
    timestamp: "Dec 09, 2026 · 15:24",
    daysAgo: 1,
    status: "Active",
    linkedExecutionId: "EXE-3090",
  },
  {
    id: "ACT-9395",
    type: "Approval Rejected",
    category: "Approval Events",
    title: "Approval Rejected",
    description:
      "Declined emergency hardware PO #879 due to unapproved supplier rate card.",
    workflow: "Purchase Order Processing",
    responsible: "Arjun Mehta",
    timestamp: "Dec 09, 2026 · 16:02",
    daysAgo: 1,
    status: "Declined",
    linkedExecutionId: "EXE-3089",
  },
  {
    id: "ACT-9392",
    type: "Execution Failed",
    category: "System Events",
    title: "Execution Failed",
    description:
      "Purchase Order #PO-884 halted after missing supplier tax clearance certificate and retry limit.",
    workflow: "Purchase Order Processing",
    responsible: "Execution Agent",
    timestamp: "Dec 09, 2026 · 09:48",
    daysAgo: 1,
    status: "Attention",
    linkedExecutionId: "EXE-3089",
  },
  {
    id: "ACT-9388",
    type: "Workflow Created",
    category: "Workflow Events",
    title: "Workflow Created",
    description:
      "Registered updated Scholarship Application Processing configuration v2.4.",
    workflow: "Scholarship Application Processing",
    responsible: "Priya Sharma",
    timestamp: "Dec 08, 2026 · 10:15",
    daysAgo: 2,
    status: "Completed",
    linkedExecutionId: "EXE-3094",
  },
];

const ALL_8_AGENTS_BASE: ExecutionAgentActivityItem[] = [
  {
    agentName: "Orchestrator Agent",
    task: "Coordinated agent execution sequence and state transitions",
    status: "Completed",
  },
  {
    agentName: "NLU Agent",
    task: "Parsed natural language command and policy constraints",
    status: "Completed",
  },
  {
    agentName: "Planning Agent",
    task: "Compiled ordered DAG workflow steps",
    status: "Completed",
  },
  {
    agentName: "Document Intelligence Agent",
    task: "Extracted structured fields and tables from attachments",
    status: "Completed",
  },
  {
    agentName: "Verification Agent",
    task: "Validated field completeness and cross-checked source records",
    status: "Completed",
  },
  {
    agentName: "Risk Assessment Agent",
    task: "Scored policy exceptions and duplicate records",
    status: "Completed",
  },
  {
    agentName: "Decision Agent",
    task: "Generated evidence-backed recommendation summary",
    status: "Completed",
  },
  {
    agentName: "Execution Agent",
    task: "Awaiting human authorization or post-approval dispatch",
    status: "Standby",
  },
];

export const WORKFLOW_EXECUTION_HISTORY: WorkflowExecutionRecord[] = [
  {
    id: "EXE-3094",
    workflowName: "Scholarship Application Processing",
    triggeredBy: "Priya Sharma (Command Center)",
    agentsInvolvedCount: 7,
    startedAt: "Dec 10, 2026 · 19:40",
    completedAt: "Pending Approval",
    duration: "23.4s",
    status: "Awaiting Approval",
    sortKey: 202612101940,
    daysAgo: 0,
    agentActivity: ALL_8_AGENTS_BASE.map((a) =>
      a.agentName === "Risk Assessment Agent"
        ? {
            ...a,
            task: "Flagged 1 duplicate applicant ID and 2 incomplete certificates",
            status: "Attention",
          }
        : a
    ),
    steps: [
      {
        stepName: "Parse Command & Plan Workflow",
        agentResponsible: "NLU Agent & Planning Agent",
        timeRange: "19:40:01 – 19:40:04",
        result: "Compiled 6-stage scholarship review plan",
        status: "Completed",
      },
      {
        stepName: "Extract Transcripts & Income Certificates",
        agentResponsible: "Document Intelligence Agent",
        timeRange: "19:40:05 – 19:40:16",
        result: "72 documents parsed",
        status: "Completed",
      },
      {
        stepName: "Verify Eligibility & Screen Risks",
        agentResponsible: "Verification & Risk Assessment Agents",
        timeRange: "19:40:17 – 19:40:24",
        result: "21 eligible, 3 flagged for review",
        status: "Completed",
      },
      {
        stepName: "Human Approval Gate",
        agentResponsible: "Human Approval System",
        timeRange: "19:40:24 – Active",
        result: "Awaiting authorized reviewer sign-off",
        status: "Pending",
      },
    ],
    issuesAndErrors: [
      "1 duplicate applicant national ID isolated (APP-2026-0168).",
      "Income_Certificate.pdf missing attesting renewal reference ID.",
    ],
    relatedRecords: [
      { label: "Documents", recordId: "DOC-4018", href: "/documents" },
      { label: "Risk Assessment", recordId: "RSK-9042", href: "/risk-decisions" },
      { label: "Approval Request", recordId: "APR-5042", href: "/approvals" },
    ],
  },
  {
    id: "EXE-3093",
    workflowName: "Invoice Verification",
    triggeredBy: "Scheduled Batch Trigger",
    agentsInvolvedCount: 7,
    startedAt: "Dec 10, 2026 · 18:15",
    completedAt: "In Progress",
    duration: "14.2s",
    status: "Running",
    sortKey: 202612101815,
    daysAgo: 0,
    agentActivity: ALL_8_AGENTS_BASE.map((a) =>
      a.agentName === "Risk Assessment Agent"
        ? {
            ...a,
            task: "Evaluating +18.4% PO variance on Invoice #INV-7731",
            status: "Running",
          }
        : a.agentName === "Decision Agent" || a.agentName === "Execution Agent"
          ? { ...a, task: "Queued for upstream completion", status: "Standby" }
          : a
    ),
    steps: [
      {
        stepName: "Extract Vendor Invoice Lines",
        agentResponsible: "Document Intelligence Agent",
        timeRange: "18:15:02 – 18:15:10",
        result: "12 line items extracted",
        status: "Completed",
      },
      {
        stepName: "Assess PO Variance Risk",
        agentResponsible: "Risk Assessment Agent",
        timeRange: "18:15:11 – Active",
        result: "Evaluating 5% tolerance rule",
        status: "Running",
      },
    ],
    issuesAndErrors: [
      "Invoice total ($27,480.00) exceeds PO #8812 baseline ($23,200.00).",
    ],
    relatedRecords: [
      { label: "Document", recordId: "DOC-4015", href: "/documents" },
      { label: "Risk Assessment", recordId: "RSK-9041", href: "/risk-decisions" },
      { label: "Approval Request", recordId: "APR-5041", href: "/approvals" },
    ],
  },
  {
    id: "EXE-3092",
    workflowName: "Invoice Verification",
    triggeredBy: "Priya Sharma (Workflows)",
    agentsInvolvedCount: 8,
    startedAt: "Dec 10, 2026 · 17:11",
    completedAt: "Dec 10, 2026 · 17:14",
    duration: "26.1s",
    status: "Completed",
    sortKey: 202612101711,
    daysAgo: 0,
    agentActivity: ALL_8_AGENTS_BASE.map((a) =>
      a.agentName === "Execution Agent"
        ? {
            ...a,
            task: "Committed verified clearance batch following approval",
            status: "Completed",
          }
        : a
    ),
    steps: [
      {
        stepName: "Parse Q4 Vendor Invoices",
        agentResponsible: "Document Intelligence Agent",
        timeRange: "17:11:42 – 17:11:52",
        result: "18 invoices parsed",
        status: "Completed",
      },
      {
        stepName: "Verify & Screen Duplicates",
        agentResponsible: "Verification & Risk Agents",
        timeRange: "17:11:53 – 17:12:03",
        result: "Zero variance or duplicate errors",
        status: "Completed",
      },
      {
        stepName: "Human Approval & Ledger Archive",
        agentResponsible: "Execution Agent",
        timeRange: "17:14:01 – 17:14:08",
        result: "Batch archived cleanly",
        status: "Completed",
      },
    ],
    issuesAndErrors: [],
    relatedRecords: [
      { label: "Approval Record", recordId: "APR-5032", href: "/approvals" },
      { label: "Workflow Definition", recordId: "WF-2039", href: "/workflows" },
    ],
  },
  {
    id: "EXE-3091",
    workflowName: "Document Verification",
    triggeredBy: "Command Center Instruction",
    agentsInvolvedCount: 6,
    startedAt: "Dec 10, 2026 · 11:04",
    completedAt: "Dec 10, 2026 · 11:05",
    duration: "25.0s",
    status: "Completed",
    sortKey: 202612101104,
    daysAgo: 0,
    agentActivity: ALL_8_AGENTS_BASE.map((a) =>
      a.agentName === "Execution Agent"
        ? { ...a, task: "Published verification report", status: "Completed" }
        : a
    ),
    steps: [
      {
        stepName: "Classify Compliance PDFs",
        agentResponsible: "Document Intelligence Agent",
        timeRange: "11:04:41 – 11:04:52",
        result: "42 files classified",
        status: "Completed",
      },
      {
        stepName: "Validate Required Clauses",
        agentResponsible: "Verification Agent",
        timeRange: "11:04:53 – 11:05:06",
        result: "All mandatory clauses verified",
        status: "Completed",
      },
    ],
    issuesAndErrors: [],
    relatedRecords: [
      { label: "Documents", recordId: "DOC-4012", href: "/documents" },
      { label: "Workflow Definition", recordId: "WF-2031", href: "/workflows" },
    ],
  },
  {
    id: "EXE-3090",
    workflowName: "Employee Onboarding",
    triggeredBy: "HR Cohort Schedule",
    agentsInvolvedCount: 6,
    startedAt: "Dec 09, 2026 · 15:24",
    completedAt: "Cancelled at 15:26",
    duration: "19.5s",
    status: "Cancelled",
    sortKey: 202612091524,
    daysAgo: 1,
    agentActivity: ALL_8_AGENTS_BASE.map((a) =>
      a.agentName === "Decision Agent" || a.agentName === "Execution Agent"
        ? { ...a, task: "Cancelled prior to dispatch", status: "Standby" }
        : a
    ),
    steps: [
      {
        stepName: "Parse Onboarding Packets",
        agentResponsible: "Document Intelligence Agent",
        timeRange: "15:24:50 – 15:25:04",
        result: "Records extracted",
        status: "Completed",
      },
      {
        stepName: "Operator Cancellation",
        agentResponsible: "Orchestrator Agent",
        timeRange: "15:26:00",
        result: "Cancelled pending HR start-date update",
        status: "Completed",
      },
    ],
    issuesAndErrors: [
      "Run cancelled by operator before directory provisioning step.",
    ],
    relatedRecords: [
      { label: "Document", recordId: "DOC-4016", href: "/documents" },
      { label: "Risk Assessment", recordId: "RSK-9034", href: "/risk-decisions" },
    ],
  },
  {
    id: "EXE-3089",
    workflowName: "Purchase Order Processing",
    triggeredBy: "Procurement Queue",
    agentsInvolvedCount: 7,
    startedAt: "Dec 09, 2026 · 09:47",
    completedAt: "Dec 09, 2026 · 09:48",
    duration: "32.0s",
    status: "Failed",
    sortKey: 202612090947,
    daysAgo: 1,
    agentActivity: ALL_8_AGENTS_BASE.map((a) =>
      a.agentName === "Risk Assessment Agent" ||
      a.agentName === "Execution Agent"
        ? {
            ...a,
            task: "Halted on missing 2026 supplier tax clearance file",
            status: "Attention",
          }
        : a
    ),
    steps: [
      {
        stepName: "Validate Requisition Budget",
        agentResponsible: "Verification Agent",
        timeRange: "09:47:30 – 09:47:42",
        result: "Budget center verified",
        status: "Completed",
      },
      {
        stepName: "Supplier Compliance Gate",
        agentResponsible: "Risk Assessment Agent",
        timeRange: "09:47:43 – 09:48:02",
        result: "Failed: Missing active tax clearance certificate",
        status: "Failed",
      },
    ],
    issuesAndErrors: [
      "Missing active 2026 supplier tax clearance certificate for PO-2026-0884 ($14,650.00).",
      "Retry attempt 2/2 exhausted; escalated to procurement operations.",
    ],
    relatedRecords: [
      { label: "Risk Assessment", recordId: "RSK-9037", href: "/risk-decisions" },
      { label: "Approval Request", recordId: "APR-5037", href: "/approvals" },
    ],
  },
];

export const AUDIT_TRAIL_ENTRIES: AuditTrailEntry[] = [
  {
    eventId: "AUD-7120",
    action: "Approval Decision Recorded",
    actor: "Priya Sharma (Reviewer)",
    timestamp: "Dec 10, 2026 · 17:14:02",
    relatedRecord: "APR-5032",
    description:
      "Authorized Q4 Vendor Invoice Batch #18 after verifying 18 PO-matched invoices.",
  },
  {
    eventId: "AUD-7118",
    action: "Risk Assessment Updated",
    actor: "Risk Assessment Agent",
    timestamp: "Dec 10, 2026 · 19:41:12",
    relatedRecord: "RSK-9042",
    description:
      "Elevated duplicate applicant record risk score to 86/100 in Scholarship Batch #24.",
  },
  {
    eventId: "AUD-7115",
    action: "Agent Task Completed",
    actor: "Verification Agent",
    timestamp: "Dec 10, 2026 · 11:05:06",
    relatedRecord: "EXE-3091",
    description:
      "Completed schema and signature validation across 42 compliance PDF documents.",
  },
  {
    eventId: "AUD-7112",
    action: "Failed Execution Attempt",
    actor: "Execution Agent",
    timestamp: "Dec 09, 2026 · 09:48:02",
    relatedRecord: "EXE-3089",
    description:
      "Halted Purchase Order #PO-884 after missing supplier tax clearance threshold check.",
  },
  {
    eventId: "AUD-7109",
    action: "Workflow Configuration Changed",
    actor: "Priya Sharma (Operator)",
    timestamp: "Dec 08, 2026 · 10:15:30",
    relatedRecord: "WF-2041",
    description:
      "Enabled mandatory Human Approval Gate for Scholarship Application Processing v2.4.",
  },
];
