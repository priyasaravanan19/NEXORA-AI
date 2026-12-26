export interface SidebarNavItem {
  id: string;
  label: string;
  href: string;
  iconKey:
    | "dashboard"
    | "command-center"
    | "modules"
    | "workflows"
    | "ai-agents"
    | "risk-decisions"
    | "documents"
    | "approvals"
    | "history"
    | "analytics"
    | "settings";
  active?: boolean;
}

export interface DashboardStat {
  id: string;
  label: string;
  value: string;
  supportingLabel: string;
  iconKey: "total" | "active" | "completed" | "approvals";
}

export type WorkflowStatus =
  | "In Progress"
  | "Completed"
  | "Awaiting Approval"
  | "Queued";

export interface WorkflowActivityRow {
  id: string;
  name: string;
  type: string;
  status: WorkflowStatus;
  lastUpdated: string;
}

export type AgentOperationalStatus =
  | "Active"
  | "Idle"
  | "Attention Required";

export interface AgentStatusRow {
  id: string;
  name: string;
  role: string;
  status: AgentOperationalStatus;
}

export interface NotificationItem {
  id: string;
  title: string;
  time: string;
}

export const SIDEBAR_NAV_ITEMS: SidebarNavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    href: "/dashboard",
    iconKey: "dashboard",
    active: true,
  },
  {
    id: "command-center",
    label: "Command Center",
    href: "/command-center",
    iconKey: "command-center",
  },
  {
    id: "modules",
    label: "Domain Modules",
    href: "/modules",
    iconKey: "modules",
  },
  {
    id: "workflows",
    label: "Workflows",
    href: "/workflows",
    iconKey: "workflows",
  },
  {
    id: "ai-agents",
    label: "AI Agents",
    href: "/ai-agents",
    iconKey: "ai-agents",
  },
  {
    id: "risk-decisions",
    label: "Risk & Decisions",
    href: "/risk-decisions",
    iconKey: "risk-decisions",
  },
  {
    id: "documents",
    label: "Documents",
    href: "/documents",
    iconKey: "documents",
  },
  {
    id: "approvals",
    label: "Approvals",
    href: "/approvals",
    iconKey: "approvals",
  },
  {
    id: "history",
    label: "History",
    href: "/history",
    iconKey: "history",
  },
  {
    id: "analytics",
    label: "Analytics",
    href: "/analytics",
    iconKey: "analytics",
  },
  {
    id: "settings",
    label: "Settings",
    href: "#settings",
    iconKey: "settings",
  },
];

export const DASHBOARD_STATS: DashboardStat[] = [
  {
    id: "total-workflows",
    label: "Total Workflows",
    value: "148",
    supportingLabel: "Sample data · Cumulative runs",
    iconKey: "total",
  },
  {
    id: "active-workflows",
    label: "Active Workflows",
    value: "9",
    supportingLabel: "Sample data · Running now",
    iconKey: "active",
  },
  {
    id: "completed-workflows",
    label: "Completed Workflows",
    value: "132",
    supportingLabel: "Sample data · Verified runs",
    iconKey: "completed",
  },
  {
    id: "pending-approvals",
    label: "Pending Approvals",
    value: "7",
    supportingLabel: "Sample data · Human gate queue",
    iconKey: "approvals",
  },
];

export const RECENT_WORKFLOW_ACTIVITY: WorkflowActivityRow[] = [
  {
    id: "wf-1042",
    name: "Scholarship Batch Review #24",
    type: "Document & Risk Screening",
    status: "Awaiting Approval",
    lastUpdated: "4 mins ago",
  },
  {
    id: "wf-1041",
    name: "Vendor Compliance Audit Q4",
    type: "Verification Pipeline",
    status: "In Progress",
    lastUpdated: "11 mins ago",
  },
  {
    id: "wf-1040",
    name: "Research Grant Eligibility Check",
    type: "Decision Intelligence",
    status: "Completed",
    lastUpdated: "28 mins ago",
  },
  {
    id: "wf-1039",
    name: "Invoice Discrepancy Reconciliation",
    type: "Document Processing",
    status: "Completed",
    lastUpdated: "1 hour ago",
  },
  {
    id: "wf-1038",
    name: "Student Aid Renewal Intake",
    type: "Multi-Agent Orchestration",
    status: "Queued",
    lastUpdated: "2 hours ago",
  },
];

export const AGENT_STATUS_LIST: AgentStatusRow[] = [
  {
    id: "orchestrator",
    name: "Orchestrator Agent",
    role: "Workflow planning & task routing",
    status: "Active",
  },
  {
    id: "document",
    name: "Document Agent",
    role: "Structured extraction & parsing",
    status: "Active",
  },
  {
    id: "risk",
    name: "Risk Agent",
    role: "Policy anomaly & duplicate scan",
    status: "Attention Required",
  },
  {
    id: "decision",
    name: "Decision Agent",
    role: "Evidence-based rule synthesis",
    status: "Active",
  },
  {
    id: "execution",
    name: "Execution Agent",
    role: "Post-approval action dispatch",
    status: "Idle",
  },
];

export const DEMO_NOTIFICATIONS: NotificationItem[] = [
  {
    id: "n-1",
    title: "Scholarship Batch Review #24 paused at Human Approval gate.",
    time: "4 mins ago",
  },
  {
    id: "n-2",
    title: "Risk Agent flagged 1 duplicate record for reviewer check.",
    time: "18 mins ago",
  },
];

export const PENDING_APPROVALS_SUMMARY = {
  count: 7,
  description:
    "Workflow runs paused at human governance checkpoints awaiting authorization.",
};
