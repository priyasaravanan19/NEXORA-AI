export type ApprovalRiskLevel = "Critical" | "High" | "Medium" | "Low";

export type ApprovalRequestStatus =
  | "Pending Approval"
  | "Approved"
  | "Rejected"
  | "Information Requested";

export type ApprovalDateRange = "all" | "7d" | "30d" | "90d";

export interface ExtractedEvidenceField {
  label: string;
  value: string;
}

export interface ApprovalRequestRecord {
  id: string;
  workflowName: string;
  requestedAction: string;
  submittedBy: string;
  riskLevel: ApprovalRiskLevel;
  submittedDate: string;
  daysAgo: number;
  status: ApprovalRequestStatus;
  verificationComplete: boolean;
  riskReviewComplete: boolean;
  timelineCurrentStep: 1 | 2 | 3 | 4 | 5 | 6;
  aiRecommendation: {
    recommendedAction: string;
    reason: string;
    confidenceScore: number;
    relatedRiskScore: number;
  };
  supportingEvidence: {
    relatedDocuments: string[];
    extractedInfo: ExtractedEvidenceField[];
    verificationResults: string[];
    missingInfo: string[];
    inconsistencies: string[];
  };
  decisionExplanation: string;
  workflowContext: {
    completedSteps: string[];
    nextPendingStep: string;
  };
}

export interface ApprovalActivityRecord {
  id: string;
  requestId: string;
  workflow: string;
  reviewer: string;
  actionTaken: "Approved" | "Rejected" | "Information Requested";
  comments: string;
  dateTime: string;
  requestedActionSummary: string;
}

export interface ApprovalNotificationItem {
  id: string;
  message: string;
  time: string;
}

export const APPROVALS_BASELINE_STATS = {
  totalRequests: 156,
  pendingApproval: 32,
  approved: 98,
  rejected: 26,
};

export const APPROVAL_WORKFLOW_NAMES = [
  "Scholarship Application Processing",
  "Invoice Verification",
  "Employee Onboarding",
  "Purchase Order Processing",
  "Document Verification",
] as const;

export const APPROVAL_TIMELINE_STEPS = [
  { step: 1, label: "Command Received" },
  { step: 2, label: "Workflow Planned" },
  { step: 3, label: "Documents Verified" },
  { step: 4, label: "Risk Assessment Completed" },
  { step: 5, label: "Human Approval" },
  { step: 6, label: "Authorized Execution" },
] as const;

export const APPROVAL_NOTIFICATIONS: ApprovalNotificationItem[] = [
  {
    id: "an-1",
    message:
      "APR-5042 (Scholarship Application Processing) is awaiting human sign-off.",
    time: "4 mins ago",
  },
  {
    id: "an-2",
    message:
      "APR-5041 (Invoice Verification) flagged an 18.4% PO variance for finance review.",
    time: "18 mins ago",
  },
];

export const INITIAL_APPROVAL_REQUESTS: ApprovalRequestRecord[] = [
  {
    id: "APR-5042",
    workflowName: "Scholarship Application Processing",
    requestedAction: "Authorize 21 Eligible Scholarship Awards",
    submittedBy: "Decision Agent",
    riskLevel: "High",
    submittedDate: "Dec 10, 2026",
    daysAgo: 0,
    status: "Pending Approval",
    verificationComplete: true,
    riskReviewComplete: true,
    timelineCurrentStep: 5,
    aiRecommendation: {
      recommendedAction: "Approve Eligible Batch & Hold 3 Flagged Records",
      reason:
        "21 applications met all academic and income verification criteria; 1 duplicate ID and 2 incomplete income certificates were isolated.",
      confidenceScore: 93,
      relatedRiskScore: 34,
    },
    supportingEvidence: {
      relatedDocuments: [
        "Student_Application_01.pdf",
        "Income_Certificate.pdf",
        "Academic_Transcript_Batch24.pdf",
      ],
      extractedInfo: [
        { label: "Eligible Applicants", value: "21 / 24 Submissions" },
        { label: "Held for Review", value: "3 Submissions" },
        { label: "Total Recommended Grant", value: "$63,000.00" },
        { label: "Academic Cycle", value: "2026 Spring Intake" },
      ],
      verificationResults: [
        "Institutional enrollment verified for all 21 eligible candidates",
        "GPA threshold (>= 3.50) confirmed against registrar transcripts",
      ],
      missingInfo: [
        "Income_Certificate.pdf (APP-2026-0211) lacks attesting renewal ID — excluded from batch",
      ],
      inconsistencies: [
        "Duplicate national ID detected on APP-2026-0168 — isolated from eligible list",
      ],
    },
    decisionExplanation:
      "Scholarship fund disbursements represent consequential financial commitments and require explicit human program-director authorization before execution.",
    workflowContext: {
      completedSteps: [
        "Command Received",
        "Workflow Planned",
        "Documents Verified",
        "Risk Assessment Completed",
      ],
      nextPendingStep: "Execution Agent: Forward 21 approved award packets",
    },
  },
  {
    id: "APR-5041",
    workflowName: "Invoice Verification",
    requestedAction: "Approve Variance Settlement (+$4,280.00)",
    submittedBy: "Risk Assessment Agent",
    riskLevel: "Critical",
    submittedDate: "Dec 10, 2026",
    daysAgo: 0,
    status: "Pending Approval",
    verificationComplete: true,
    riskReviewComplete: true,
    timelineCurrentStep: 5,
    aiRecommendation: {
      recommendedAction: "Hold Payment Pending Addendum Confirmation",
      reason:
        "Invoice #INV-7731 total ($27,480.00) exceeds PO #8812 baseline ($23,200.00) by 18.4%, surpassing the 5% policy tolerance.",
      confidenceScore: 91,
      relatedRiskScore: 78,
    },
    supportingEvidence: {
      relatedDocuments: ["Invoice_2026.pdf", "Purchase_Order_8812.pdf"],
      extractedInfo: [
        { label: "Vendor", value: "Apex Cloud Systems" },
        { label: "Invoice Total", value: "$27,480.00" },
        { label: "Approved PO Ceiling", value: "$23,200.00" },
        { label: "Variance", value: "+$4,280.00 (18.4%)" },
      ],
      verificationResults: [
        "Tax registration ID matched vendor master record",
        "Duplicate invoice check passed",
      ],
      missingInfo: ["Signed change-order addendum for extra service hours"],
      inconsistencies: [
        "Invoice subtotal exceeds approved purchase order limit by $4,280.00",
      ],
    },
    decisionExplanation:
      "Financial variances above 5% cannot be cleared autonomously and require authorized finance controller review.",
    workflowContext: {
      completedSteps: [
        "Command Received",
        "Workflow Planned",
        "Documents Verified",
        "Risk Assessment Completed",
      ],
      nextPendingStep: "Execution Agent: Post approved ledger entry or hold",
    },
  },
  {
    id: "APR-5039",
    workflowName: "Employee Onboarding",
    requestedAction: "Confirm Legal Name & Provisioning Access",
    submittedBy: "Verification Agent",
    riskLevel: "Medium",
    submittedDate: "Dec 09, 2026",
    daysAgo: 1,
    status: "Pending Approval",
    verificationComplete: true,
    riskReviewComplete: true,
    timelineCurrentStep: 5,
    aiRecommendation: {
      recommendedAction: "Confirm Preferred Legal Name & Proceed",
      reason:
        "Tax and work authorization documents are valid; only a middle initial omission exists between the DOCX record and PNG ID scan.",
      confidenceScore: 86,
      relatedRiskScore: 46,
    },
    supportingEvidence: {
      relatedDocuments: ["Employee_Records.docx", "Identity_Proof.png"],
      extractedInfo: [
        { label: "Candidate", value: "Ananya R. Deshmukh" },
        { label: "Department", value: "Platform Engineering" },
        { label: "Start Date", value: "Dec 15, 2026" },
      ],
      verificationResults: [
        "Work authorization valid through 2029",
        "Tax withholding declaration signed",
      ],
      missingInfo: [],
      inconsistencies: [
        "Middle initial 'R.' appears in Employee_Records.docx but not on Identity_Proof.png",
      ],
    },
    decisionExplanation:
      "Identity alignment affects payroll and directory account creation, requiring HR coordinator confirmation.",
    workflowContext: {
      completedSteps: [
        "Command Received",
        "Workflow Planned",
        "Documents Verified",
        "Risk Assessment Completed",
      ],
      nextPendingStep: "Execution Agent: Provision IT & HR onboarding tasks",
    },
  },
  {
    id: "APR-5037",
    workflowName: "Purchase Order Processing",
    requestedAction: "Release Purchase Order #PO-884 ($14,650.00)",
    submittedBy: "Decision Agent",
    riskLevel: "High",
    submittedDate: "Dec 08, 2026",
    daysAgo: 2,
    status: "Information Requested",
    verificationComplete: true,
    riskReviewComplete: true,
    timelineCurrentStep: 4,
    aiRecommendation: {
      recommendedAction: "Collect Active 2026 Tax Clearance Before Release",
      reason:
        "Order exceeds $10,000 threshold under policy PROC-COMP-12 while supplier tax clearance certificate is missing.",
      confidenceScore: 89,
      relatedRiskScore: 71,
    },
    supportingEvidence: {
      relatedDocuments: ["Vendor_Contract_Q4.pdf", "Requisition_PO884.pdf"],
      extractedInfo: [
        { label: "Supplier", value: "Northstar Logistics" },
        { label: "Order Value", value: "$14,650.00" },
        { label: "Cost Center", value: "Operations Q4" },
      ],
      verificationResults: ["Budget center allocation confirmed"],
      missingInfo: ["Active 2026 supplier tax clearance certificate"],
      inconsistencies: [],
    },
    decisionExplanation:
      "Procurement policy prohibits releasing orders above $10,000 without verified supplier tax compliance.",
    workflowContext: {
      completedSteps: [
        "Command Received",
        "Workflow Planned",
        "Documents Verified",
      ],
      nextPendingStep: "Await updated supplier tax clearance document",
    },
  },
  {
    id: "APR-5035",
    workflowName: "Document Verification",
    requestedAction: "Accept Normalized Contract Metadata",
    submittedBy: "Decision Agent",
    riskLevel: "Low",
    submittedDate: "Dec 06, 2026",
    daysAgo: 4,
    status: "Pending Approval",
    verificationComplete: true,
    riskReviewComplete: true,
    timelineCurrentStep: 5,
    aiRecommendation: {
      recommendedAction: "Approve Normalized Metadata Archive",
      reason:
        "Date format variation was safely normalized with zero clause or monetary discrepancies.",
      confidenceScore: 96,
      relatedRiskScore: 19,
    },
    supportingEvidence: {
      relatedDocuments: ["Vendor_Contract_Q4.pdf"],
      extractedInfo: [
        { label: "Document ID", value: "DOC-4012-VC" },
        { label: "Normalized Date", value: "Dec 07, 2026" },
        { label: "Signatories", value: "2 / 2 Verified" },
      ],
      verificationResults: [
        "All mandatory SLA clauses extracted and matched",
        "No duplicate contract versions found",
      ],
      missingInfo: [],
      inconsistencies: [
        "Date notation DD/MM/YYYY normalized to workspace standard MM/DD/YYYY",
      ],
    },
    decisionExplanation:
      "Final archival sign-off confirms metadata normalization before updating the compliance index.",
    workflowContext: {
      completedSteps: [
        "Command Received",
        "Workflow Planned",
        "Documents Verified",
        "Risk Assessment Completed",
      ],
      nextPendingStep: "Execution Agent: Commit metadata to compliance archive",
    },
  },
];

export const INITIAL_APPROVAL_HISTORY: ApprovalActivityRecord[] = [
  {
    id: "ACT-8014",
    requestId: "APR-5032",
    workflow: "Invoice Verification",
    reviewer: "Priya Sharma",
    actionTaken: "Approved",
    comments: "Verified 18 zero-variance vendor invoices against Q4 PO ledger.",
    dateTime: "Dec 10, 2026 · 17:14",
    requestedActionSummary: "Authorize Q4 Vendor Invoice Batch #18",
  },
  {
    id: "ACT-8012",
    requestId: "APR-5029",
    workflow: "Purchase Order Processing",
    reviewer: "Arjun Mehta",
    actionTaken: "Rejected",
    comments:
      "Rejected due to unapproved supplier rate card above regional cap.",
    dateTime: "Dec 09, 2026 · 16:02",
    requestedActionSummary: "Release Emergency Hardware PO #879",
  },
  {
    id: "ACT-8009",
    requestId: "APR-5037",
    workflow: "Purchase Order Processing",
    reviewer: "Priya Sharma",
    actionTaken: "Information Requested",
    comments:
      "Requested active 2026 supplier tax clearance certificate from vendor.",
    dateTime: "Dec 08, 2026 · 14:35",
    requestedActionSummary: "Release Purchase Order #PO-884 ($14,650.00)",
  },
];
