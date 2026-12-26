export type AgentSimStatus = "Active" | "Idle" | "Attention Required";

export type AgentIconKey =
  | "network"
  | "message-square"
  | "workflow"
  | "file-search"
  | "shield-check"
  | "shield-alert"
  | "brain-circuit"
  | "zap";

export interface AgentRecentEvent {
  timestamp: string;
  summary: string;
}

export interface AgentProfile {
  id: string;
  name: string;
  iconKey: AgentIconKey;
  description: string;
  responsibilities: string[];
  status: AgentSimStatus;
  tasksCompleted: number;
  successRate: string;
  inputResponsibilities: string[];
  outputResponsibilities: string[];
  recentActivity: AgentRecentEvent[];
}

export interface AgentActivityRecord {
  id: string;
  agentName: string;
  currentTask: string;
  workflow: string;
  status: AgentSimStatus;
  lastActive: string;
}

export const AI_AGENTS_DATA: AgentProfile[] = [
  {
    id: "orchestrator",
    name: "Orchestrator Agent",
    iconKey: "network",
    description:
      "Coordinates specialized agents and manages workflow execution.",
    responsibilities: [
      "Agent coordination",
      "Task distribution",
      "Workflow management",
    ],
    status: "Active",
    tasksCompleted: 312,
    successRate: "99.4%",
    inputResponsibilities: [
      "Compiled execution graph from Planning Agent",
      "Real-time agent completion & retry signals",
      "Human approval gate responses",
    ],
    outputResponsibilities: [
      "Ordered task dispatches to downstream agents",
      "Workflow state transitions & checkpoint logs",
      "Escalation triggers for paused or halted steps",
    ],
    recentActivity: [
      {
        timestamp: "4 mins ago",
        summary:
          "Routed 24 scholarship packets from Verification to Risk Assessment.",
      },
      {
        timestamp: "19 mins ago",
        summary:
          "Held execution pipeline at Human Approval checkpoint #WF-2041.",
      },
    ],
  },
  {
    id: "nlu",
    name: "NLU Agent",
    iconKey: "message-square",
    description: "Understands natural-language instructions from users.",
    responsibilities: [
      "Command understanding",
      "Intent detection",
      "Information extraction",
    ],
    status: "Active",
    tasksCompleted: 428,
    successRate: "98.8%",
    inputResponsibilities: [
      "Plain-text natural language commands from Command Center",
      "Workspace policy & domain vocabulary context",
    ],
    outputResponsibilities: [
      "Structured intent payload & target entities",
      "Detected constraints, thresholds, and approval flags",
    ],
    recentActivity: [
      {
        timestamp: "7 mins ago",
        summary:
          "Parsed natural language scholarship verification objective (99.2% confidence).",
      },
      {
        timestamp: "34 mins ago",
        summary:
          "Extracted financial audit constraints from invoice review prompt.",
      },
    ],
  },
  {
    id: "planning",
    name: "Planning Agent",
    iconKey: "workflow",
    description:
      "Converts user instructions into structured workflow steps.",
    responsibilities: [
      "Task decomposition",
      "Step sequencing",
      "Workflow planning",
    ],
    status: "Active",
    tasksCompleted: 289,
    successRate: "99.1%",
    inputResponsibilities: [
      "Structured intent specification from NLU Agent",
      "Available specialized agent capability registry",
    ],
    outputResponsibilities: [
      "Ordered step-by-step workflow DAG",
      "Agent assignment map & retry fallback rules",
    ],
    recentActivity: [
      {
        timestamp: "8 mins ago",
        summary:
          "Generated 8-stage workflow plan for Scholarship Application Processing.",
      },
      {
        timestamp: "42 mins ago",
        summary:
          "Compiled 5-step reconciliation sequence for Invoice Verification.",
      },
    ],
  },
  {
    id: "document-intelligence",
    name: "Document Intelligence Agent",
    iconKey: "file-search",
    description: "Reads documents and extracts important information.",
    responsibilities: [
      "PDF processing",
      "Data extraction",
      "Document classification",
    ],
    status: "Active",
    tasksCompleted: 540,
    successRate: "97.9%",
    inputResponsibilities: [
      "Uploaded PDF transcripts, invoices, and compliance files",
      "Target document schema definitions",
    ],
    outputResponsibilities: [
      "Classified document types with confidence metadata",
      "Normalized JSON fields and table extractions",
    ],
    recentActivity: [
      {
        timestamp: "6 mins ago",
        summary:
          "Extracted 72 academic transcripts and income statements for Batch #24.",
      },
      {
        timestamp: "51 mins ago",
        summary:
          "Classified 42 multi-page compliance PDFs in Document Verification.",
      },
    ],
  },
  {
    id: "verification",
    name: "Verification Agent",
    iconKey: "shield-check",
    description:
      "Checks the accuracy and completeness of extracted information.",
    responsibilities: [
      "Data validation",
      "Document verification",
      "Duplicate checking",
    ],
    status: "Active",
    tasksCompleted: 476,
    successRate: "98.6%",
    inputResponsibilities: [
      "Extracted document fields from Document Intelligence Agent",
      "Mandatory field checklists & historical record index",
    ],
    outputResponsibilities: [
      "Field-level validation pass/fail flags",
      "Duplicate submission & missing-attachment reports",
    ],
    recentActivity: [
      {
        timestamp: "5 mins ago",
        summary:
          "Validated GPA and enrollment records across 24 scholarship packets.",
      },
      {
        timestamp: "29 mins ago",
        summary:
          "Confirmed purchase order line-item alignment on 18 vendor invoices.",
      },
    ],
  },
  {
    id: "risk-assessment",
    name: "Risk Assessment Agent",
    iconKey: "shield-alert",
    description:
      "Identifies potential risks and inconsistencies before execution.",
    responsibilities: [
      "Risk detection",
      "Risk scoring",
      "Evidence generation",
    ],
    status: "Attention Required",
    tasksCompleted: 264,
    successRate: "96.8%",
    inputResponsibilities: [
      "Verification reports and discrepancy flags",
      "Configured risk thresholds & compliance guardrails",
    ],
    outputResponsibilities: [
      "Quantified risk tier & anomaly classifications",
      "Evidence packets attached to escalated records",
    ],
    recentActivity: [
      {
        timestamp: "4 mins ago",
        summary:
          "Flagged 1 duplicate applicant ID and 2 income-transcript mismatches.",
      },
      {
        timestamp: "1 hour ago",
        summary:
          "Raised missing vendor tax certificate alert on Purchase Order #PO-884.",
      },
    ],
  },
  {
    id: "decision",
    name: "Decision Agent",
    iconKey: "brain-circuit",
    description:
      "Recommends the next action using evidence and configured business rules.",
    responsibilities: [
      "Decision recommendations",
      "Action selection",
      "Conflict escalation",
    ],
    status: "Idle",
    tasksCompleted: 231,
    successRate: "98.2%",
    inputResponsibilities: [
      "Verified records and Risk Assessment evidence",
      "Configured organizational eligibility & approval rules",
    ],
    outputResponsibilities: [
      "Evidence-backed approve/hold/reject recommendations",
      "Human review summaries for governance checkpoints",
    ],
    recentActivity: [
      {
        timestamp: "14 mins ago",
        summary:
          "Compiled recommendation packet: 21 eligible, 3 held for manual review.",
      },
      {
        timestamp: "1 hour ago",
        summary:
          "Cleared 18 invoice audit entries based on zero-variance rule policy.",
      },
    ],
  },
  {
    id: "execution",
    name: "Execution Agent",
    iconKey: "zap",
    description: "Executes authorised workflow operations.",
    responsibilities: [
      "Approved task execution",
      "API interactions",
      "Operation tracking",
    ],
    status: "Idle",
    tasksCompleted: 198,
    successRate: "99.0%",
    inputResponsibilities: [
      "Signed human approval tokens & authorized payloads",
      "Idempotency keys and downstream target specs",
    ],
    outputResponsibilities: [
      "Auditable execution confirmations and reference IDs",
      "Transient failure signals routed to monitoring",
    ],
    recentActivity: [
      {
        timestamp: "28 mins ago",
        summary:
          "Archived verified invoice clearance batch following finance sign-off.",
      },
      {
        timestamp: "2 hours ago",
        summary:
          "Standing by for Human Approval release on Scholarship Batch #24.",
      },
    ],
  },
];

export const AGENT_ACTIVITY_RECORDS: AgentActivityRecord[] = [
  {
    id: "act-1",
    agentName: "Risk Assessment Agent",
    currentTask: "Screening duplicate applicant IDs and income variance",
    workflow: "Scholarship Application Processing",
    status: "Attention Required",
    lastActive: "4 mins ago",
  },
  {
    id: "act-2",
    agentName: "Orchestrator Agent",
    currentTask: "Routing verified batch to Human Approval gate",
    workflow: "Scholarship Application Processing",
    status: "Active",
    lastActive: "4 mins ago",
  },
  {
    id: "act-3",
    agentName: "Document Intelligence Agent",
    currentTask: "Extracting line items from vendor PDF invoices",
    workflow: "Invoice Verification",
    status: "Active",
    lastActive: "11 mins ago",
  },
  {
    id: "act-4",
    agentName: "Decision Agent",
    currentTask: "Awaiting risk evidence packet synthesis",
    workflow: "Employee Onboarding",
    status: "Idle",
    lastActive: "14 mins ago",
  },
  {
    id: "act-5",
    agentName: "Execution Agent",
    currentTask: "Standing by for authorized approval release",
    workflow: "Document Verification",
    status: "Idle",
    lastActive: "28 mins ago",
  },
];
