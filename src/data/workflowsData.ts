export type WorkflowItemStatus = "Running" | "Completed" | "Failed" | "Paused";

export interface WorkflowTimelineEntry {
  step: string;
  time: string;
  detail: string;
  state: "completed" | "active" | "pending" | "halted";
}

export interface WorkflowRecord {
  id: string;
  name: string;
  description: string;
  category: string;
  createdDate: string;
  createdSortKey: number;
  lastExecuted: string;
  status: WorkflowItemStatus;
  agents: string[];
  steps: string[];
  timeline: WorkflowTimelineEntry[];
  lastExecutionDetails: {
    triggerSource: string;
    duration: string;
    outcomeNote: string;
  };
}

export const WORKFLOW_CATEGORIES = [
  "Academic & Grants",
  "Finance & Audit",
  "People Operations",
  "Document Intelligence",
  "Procurement",
] as const;

export const AVAILABLE_WORKFLOW_AGENTS = [
  "Natural Language Understanding Agent",
  "Workflow Planning Agent",
  "Document Intelligence Agent",
  "Verification Agent",
  "Risk Assessment Agent",
  "Decision Agent",
  "Human Approval System",
  "Execution Agent",
  "Monitoring Agent",
  "Self-Healing Agent",
] as const;

export const INITIAL_WORKFLOWS_DATA: WorkflowRecord[] = [
  {
    id: "WF-2041",
    name: "Scholarship Application Processing",
    description:
      "End-to-end processing of student scholarship applications, verifying academic transcripts, screening income disclosures for duplicate or inconsistent records, and routing eligible applicants for human approval.",
    category: "Academic & Grants",
    createdDate: "Dec 08, 2026",
    createdSortKey: 20261208,
    lastExecuted: "Dec 10, 2026 · 19:40",
    status: "Running",
    agents: [
      "Natural Language Understanding Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Decision Agent",
      "Human Approval System",
    ],
    steps: [
      "Ingest scholarship submission batch",
      "Extract transcripts and household income fields",
      "Verify institutional enrollment and GPA thresholds",
      "Screen for duplicate applicant records",
      "Generate eligibility decision summary",
      "Await human program director approval",
    ],
    timeline: [
      {
        step: "Batch Intake & Intent Binding",
        time: "19:40:04",
        detail: "24 scholarship packets indexed into workflow queue.",
        state: "completed",
      },
      {
        step: "Document Extraction & Verification",
        time: "19:40:18",
        detail: "72 supporting records parsed and cross-checked.",
        state: "completed",
      },
      {
        step: "Risk & Duplicate Screening",
        time: "19:40:27",
        detail: "1 duplicate record isolated; 21 eligible applicants prepared.",
        state: "active",
      },
      {
        step: "Human Approval Checkpoint",
        time: "Pending",
        detail: "Queued for authorized reviewer sign-off.",
        state: "pending",
      },
    ],
    lastExecutionDetails: {
      triggerSource: "Command Center Text Instruction (Demo)",
      duration: "23.4s (In Progress)",
      outcomeNote:
        "21 eligible applications awaiting human approval gate; 3 flagged for review.",
    },
  },
  {
    id: "WF-2039",
    name: "Invoice Verification",
    description:
      "Validates vendor invoices against approved purchase orders, extracts tax and line-item figures, detects duplicate invoice numbers, and prepares audit-ready summaries.",
    category: "Finance & Audit",
    createdDate: "Dec 06, 2026",
    createdSortKey: 20261206,
    lastExecuted: "Dec 10, 2026 · 17:12",
    status: "Completed",
    agents: [
      "Document Intelligence Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Decision Agent",
      "Execution Agent",
    ],
    steps: [
      "Extract invoice header and line-item totals",
      "Match vendor ID and PO reference numbers",
      "Detect duplicate or overlapping billing entries",
      "Generate audit clearance recommendation",
      "Archive verified ledger packet",
    ],
    timeline: [
      {
        step: "Invoice Parsing",
        time: "17:11:42",
        detail: "Extracted 18 vendor invoices with 99.1% field coverage.",
        state: "completed",
      },
      {
        step: "PO Reconciliation",
        time: "17:11:55",
        detail: "Matched all line items against Q4 procurement baselines.",
        state: "completed",
      },
      {
        step: "Duplicate & Variance Check",
        time: "17:12:03",
        detail: "Zero duplicate billing entries detected.",
        state: "completed",
      },
      {
        step: "Audit Archive Written",
        time: "17:12:08",
        detail: "Verification summary committed cleanly.",
        state: "completed",
      },
    ],
    lastExecutionDetails: {
      triggerSource: "Scheduled Batch Run (Demo)",
      duration: "26.1s",
      outcomeNote:
        "All 18 vendor invoices verified cleanly with zero variance exceptions.",
    },
  },
  {
    id: "WF-2035",
    name: "Employee Onboarding",
    description:
      "Collects and validates new-hire compliance documents, compiles department IT provisioning checklists, and pauses for HR administrator sign-off prior to account creation.",
    category: "People Operations",
    createdDate: "Dec 04, 2026",
    createdSortKey: 20261204,
    lastExecuted: "Dec 09, 2026 · 15:25",
    status: "Paused",
    agents: [
      "Workflow Planning Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Human Approval System",
    ],
    steps: [
      "Collect signed offer and tax forms",
      "Verify identity and work authorization fields",
      "Generate role-based access checklist",
      "Hold for HR director confirmation",
    ],
    timeline: [
      {
        step: "Onboarding Packet Received",
        time: "15:24:50",
        detail: "New-hire records loaded for Engineering cohort.",
        state: "completed",
      },
      {
        step: "Compliance Document Check",
        time: "15:25:04",
        detail: "Tax and identity documents validated.",
        state: "completed",
      },
      {
        step: "Workflow Paused by Operator",
        time: "15:25:19",
        detail: "Paused pending start-date policy update from HR.",
        state: "pending",
      },
    ],
    lastExecutionDetails: {
      triggerSource: "Operator Manual Trigger (Demo)",
      duration: "29.0s (Paused)",
      outcomeNote:
        "Paused prior to provisioning checklist dispatch by operator action.",
    },
  },
  {
    id: "WF-2031",
    name: "Document Verification",
    description:
      "Extracts mandatory clauses, signatures, and metadata from submitted compliance files, flags missing attachments, and compiles structured verification reports.",
    category: "Document Intelligence",
    createdDate: "Dec 02, 2026",
    createdSortKey: 20261202,
    lastExecuted: "Dec 10, 2026 · 11:05",
    status: "Completed",
    agents: [
      "Document Intelligence Agent",
      "Verification Agent",
      "Monitoring Agent",
    ],
    steps: [
      "Classify uploaded document formats",
      "Extract required fields and signature blocks",
      "Check completeness against checklist schema",
      "Emit structured verification report",
    ],
    timeline: [
      {
        step: "Document Classification",
        time: "11:04:41",
        detail: "Classified 42 multi-page compliance PDFs.",
        state: "completed",
      },
      {
        step: "Schema Extraction & Validation",
        time: "11:04:58",
        detail: "Verified required signatures and effective dates.",
        state: "completed",
      },
      {
        step: "Verification Report Generated",
        time: "11:05:06",
        detail: "Structured verification output published.",
        state: "completed",
      },
    ],
    lastExecutionDetails: {
      triggerSource: "Command Center Instruction (Demo)",
      duration: "25.0s",
      outcomeNote: "42 documents verified with full compliance schema match.",
    },
  },
  {
    id: "WF-2028",
    name: "Purchase Order Processing",
    description:
      "Reviews incoming procurement requests, validates budget center approvals, evaluates supplier risk thresholds, and routes authorized orders to fulfillment.",
    category: "Procurement",
    createdDate: "Nov 29, 2026",
    createdSortKey: 20261129,
    lastExecuted: "Dec 09, 2026 · 09:48",
    status: "Failed",
    agents: [
      "Workflow Planning Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Self-Healing Agent",
      "Execution Agent",
    ],
    steps: [
      "Validate requisition budget codes",
      "Verify vendor registration status",
      "Assess procurement threshold risks",
      "Dispatch approved purchase order",
    ],
    timeline: [
      {
        step: "Requisition Intake",
        time: "09:47:30",
        detail: "Loaded PO batch #PO-884 for department review.",
        state: "completed",
      },
      {
        step: "Vendor Registry Check",
        time: "09:47:48",
        detail: "Detected missing vendor tax certificate on 1 entry.",
        state: "completed",
      },
      {
        step: "Downstream Dispatch Halted",
        time: "09:48:02",
        detail: "Self-Healing retry limit reached on external ERP mock connector.",
        state: "halted",
      },
    ],
    lastExecutionDetails: {
      triggerSource: "Procurement Queue (Demo)",
      duration: "32.0s (Halted)",
      outcomeNote:
        "Halted after Self-Healing retry threshold on missing vendor tax certificate.",
    },
  },
];
