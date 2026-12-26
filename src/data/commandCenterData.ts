export interface ExampleCommandItem {
  id: string;
  title: string;
  command: string;
  category: string;
}

export interface CommandAnalysisPreview {
  detectedObjective: string;
  workflowCategory: string;
  requiredAgents: string[];
  documentsRequired: string[];
  tasksIdentified: string[];
  workflowPlan: string[];
}

export interface RecentCommandRecord {
  id: string;
  description: string;
  commandText: string;
  dateTime: string;
  status: "Preview Generated" | "Awaiting Approval" | "Completed";
}

export const MAX_COMMAND_LENGTH = 1000;

export const EXAMPLE_COMMANDS: ExampleCommandItem[] = [
  {
    id: "attendance",
    title: "Low Attendance Report",
    command: "Show students whose attendance is below 75 percent.",
    category: "Attendance Management",
  },
  {
    id: "faculty",
    title: "Faculty Directory Lookup",
    command: "Find faculty members in the CSE department.",
    category: "Faculty Management",
  },
  {
    id: "admissions",
    title: "Pending Admissions",
    command: "Show pending admission applications.",
    category: "Admission Management",
  },
  {
    id: "research",
    title: "Ongoing Research Projects",
    command: "Show ongoing research projects.",
    category: "Research Management",
  },
];

const PRESET_ANALYSES: Record<string, CommandAnalysisPreview> = {
  scholarship: {
    detectedObjective:
      "Process submitted scholarship applications, verify supporting student documents, screen for eligibility risks, and route qualified records for human approval.",
    workflowCategory: "Academic Grants & Compliance",
    requiredAgents: [
      "Natural Language Understanding Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Decision Agent",
      "Human Approval System",
    ],
    documentsRequired: [
      "Academic Transcripts",
      "Enrollment Verification Letter",
      "Household Income Statement",
      "Government ID Proof",
    ],
    tasksIdentified: [
      "Extract applicant details and academic scores",
      "Verify document completeness and institutional validity",
      "Detect duplicate applications and policy anomalies",
      "Prepare eligibility recommendations for human sign-off",
    ],
    workflowPlan: [
      "Understand user request",
      "Extract application information",
      "Verify documents",
      "Detect duplicate records",
      "Assess potential risks",
      "Generate recommended decision",
      "Request human approval",
      "Execute approved actions",
    ],
  },
  invoice: {
    detectedObjective:
      "Parse incoming vendor invoices, validate line-item totals against purchase orders, flag duplicate or mismatched entries, and prepare an exception summary.",
    workflowCategory: "Financial Audit & Reconciliation",
    requiredAgents: [
      "Natural Language Understanding Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Decision Agent",
      "Human Approval System",
    ],
    documentsRequired: [
      "Vendor PDF Invoices",
      "Approved Purchase Orders",
      "Tax & Registration Records",
      "Payment Ledger Extracts",
    ],
    tasksIdentified: [
      "Extract vendor ID, invoice numbers, and line-item amounts",
      "Cross-check totals against purchase order baselines",
      "Detect duplicate invoice numbers and anomalous charges",
      "Route flagged discrepancies for finance reviewer approval",
    ],
    workflowPlan: [
      "Understand user request",
      "Extract invoice line items",
      "Verify purchase order alignment",
      "Detect duplicate invoice entries",
      "Assess financial discrepancy risks",
      "Generate audit recommendation",
      "Request finance team approval",
      "Execute ledger update actions",
    ],
  },
  onboarding: {
    detectedObjective:
      "Validate new-hire onboarding packets, check identity and tax forms for completeness, generate department provisioning checklists, and request HR sign-off.",
    workflowCategory: "People Operations & Provisioning",
    requiredAgents: [
      "Natural Language Understanding Agent",
      "Workflow Planning Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Decision Agent",
      "Human Approval System",
    ],
    documentsRequired: [
      "Signed Offer Letter",
      "Identity & Work Authorization",
      "Tax Withholding Forms",
      "Direct Deposit Details",
    ],
    tasksIdentified: [
      "Extract candidate profile and role start date",
      "Verify mandatory HR compliance forms",
      "Compile IT access and orientation task sequence",
      "Pause provisioning queue for HR manager approval",
    ],
    workflowPlan: [
      "Understand user request",
      "Extract candidate onboarding records",
      "Verify required compliance forms",
      "Identify missing or expired documents",
      "Assess policy & access risks",
      "Generate onboarding task checklist",
      "Request HR manager approval",
      "Execute provisioning actions",
    ],
  },
  "document-analysis": {
    detectedObjective:
      "Ingest uploaded document bundles, extract key structured entities and clauses, detect missing mandatory attachments, and produce a structured review report.",
    workflowCategory: "Document Intelligence & Completeness",
    requiredAgents: [
      "Natural Language Understanding Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Monitoring Agent",
    ],
    documentsRequired: [
      "Primary Submission Packet",
      "Supporting Annexes & Schedules",
      "Compliance Checklist Template",
    ],
    tasksIdentified: [
      "Parse key dates, entities, and monetary figures",
      "Compare extracted artifacts against required checklist",
      "Flag missing pages, unsigned sections, or mismatches",
      "Compile structured extraction summary for review",
    ],
    workflowPlan: [
      "Understand user request",
      "Classify uploaded documents",
      "Extract structured key fields",
      "Compare against required checklist",
      "Identify missing or inconsistent items",
      "Generate completeness assessment",
      "Request reviewer confirmation",
      "Archive structured report",
    ],
  },
};

export function buildCommandAnalysisPreview(
  rawCommand: string
): CommandAnalysisPreview {
  const normalized = rawCommand.trim().toLowerCase();

  if (normalized.includes("scholarship") || normalized.includes("student")) {
    return PRESET_ANALYSES.scholarship;
  }
  if (normalized.includes("invoice") || normalized.includes("duplicate")) {
    return PRESET_ANALYSES.invoice;
  }
  if (normalized.includes("employee") || normalized.includes("onboarding")) {
    return PRESET_ANALYSES.onboarding;
  }
  if (
    normalized.includes("missing documents") ||
    normalized.includes("extract important")
  ) {
    return PRESET_ANALYSES["document-analysis"];
  }

  const trimmedSummary =
    rawCommand.trim().length > 140
      ? `${rawCommand.trim().slice(0, 137)}...`
      : rawCommand.trim();

  return {
    detectedObjective: `Coordinate multi-agent planning, verification, and risk-checked execution for: "${trimmedSummary}"`,
    workflowCategory: "Custom Natural Language Workflow",
    requiredAgents: [
      "Natural Language Understanding Agent",
      "Workflow Planning Agent",
      "Document Intelligence Agent",
      "Verification Agent",
      "Risk Assessment Agent",
      "Decision Agent",
      "Human Approval System",
    ],
    documentsRequired: [
      "Task Input Records / Attachments",
      "Configured Policy & Rule Definitions",
    ],
    tasksIdentified: [
      "Parse natural language intent and operational constraints",
      "Extract and validate structured task inputs",
      "Evaluate compliance, inconsistencies, and execution risks",
      "Route recommended actions through human approval gate",
    ],
    workflowPlan: [
      "Understand user request",
      "Extract relevant task inputs",
      "Verify data consistency",
      "Detect potential anomalies",
      "Assess operational risks",
      "Generate recommended decision",
      "Request human approval",
      "Execute approved actions",
    ],
  };
}

export const RECENT_COMMANDS_DEMO: RecentCommandRecord[] = [
  {
    id: "cmd-01",
    description: "Process scholarship applications and verify student documents.",
    commandText: "Process scholarship applications and verify student documents.",
    dateTime: "Dec 10, 2026 · 19:42",
    status: "Awaiting Approval",
  },
  {
    id: "cmd-02",
    description: "Analyse invoices and identify duplicate or incorrect entries.",
    commandText: "Analyse invoices and identify duplicate or incorrect entries.",
    dateTime: "Dec 10, 2026 · 17:15",
    status: "Completed",
  },
  {
    id: "cmd-03",
    description: "Process employee documents and prepare onboarding tasks.",
    commandText: "Process employee documents and prepare onboarding tasks.",
    dateTime: "Dec 10, 2026 · 14:08",
    status: "Preview Generated",
  },
];
