export type RiskPriority = "Critical" | "High" | "Medium" | "Low";

export type RiskCategory =
  | "Missing Information"
  | "Duplicate Records"
  | "Data Inconsistency"
  | "Policy Violation"
  | "Unusual Transaction"
  | "Document Mismatch";

export type DateRangeOption = "7d" | "30d" | "90d" | "all";

export interface RiskEvidenceItem {
  label: string;
  value: string;
}

export interface RiskAssessmentRecord {
  id: string;
  workflow: string;
  category: RiskCategory;
  score: number;
  priority: RiskPriority;
  detectedIssue: string;
  date: string;
  dateSortKey: number;
  daysAgo: number;
  relatedAgent: string;
  supportingEvidence: RiskEvidenceItem[];
  riskExplanation: string;
  recommendedAction: string;
}

export type DecisionRecommendationType =
  | "Request Additional Documents"
  | "Send for Manual Verification"
  | "Flag for Human Review"
  | "Escalate to Authorized Reviewer"
  | "Continue After Verification";

export type DecisionStatus =
  | "Pending Review"
  | "Recommendation Accepted"
  | "Sent for Further Review";

export interface DecisionRecommendationRecord {
  id: string;
  relatedWorkflow: string;
  identifiedIssue: string;
  recommendation: DecisionRecommendationType;
  supportingEvidenceSummary: string;
  confidenceScore: number;
  status: DecisionStatus;
  shortExplanation: string;
  summary: string;
  evidenceConsidered: string[];
  businessRules: string[];
  riskAssessmentSummary: string;
  recommendedNextAction: string;
  detailedExplanation: string;
}

export interface RiskNotificationItem {
  id: string;
  message: string;
  time: string;
}

export const RISK_OVERVIEW_BASELINE = {
  totalAssessments: 128,
  highPriorityRisks: 18,
  decisionsPending: 24,
  resolvedRisks: 86,
};

export const RISK_NOTIFICATIONS: RiskNotificationItem[] = [
  {
    id: "rn-1",
    message:
      "RSK-9042 flagged duplicate applicant submission in Scholarship Application Processing.",
    time: "4 mins ago",
  },
  {
    id: "rn-2",
    message:
      "DEC-7018 awaits human review for Invoice Verification variance ($4,280).",
    time: "19 mins ago",
  },
];

export const RISK_DISTRIBUTION_BANDS = [
  {
    tier: "Critical Risk",
    range: "75–100",
    count: 6,
    percentage: 14,
    barColor: "bg-[#93C5FD]",
    badgeClass: "border-[#60A5FA]/75 bg-[#1D4ED8]/35 text-[#F8FAFC]",
  },
  {
    tier: "High Risk",
    range: "50–74",
    count: 18,
    percentage: 28,
    barColor: "bg-[#60A5FA]",
    badgeClass: "border-[#60A5FA]/55 bg-[#142B49] text-[#93C5FD]",
  },
  {
    tier: "Medium Risk",
    range: "25–49",
    count: 42,
    percentage: 56,
    barColor: "bg-[#3B82F6]",
    badgeClass: "border-[#3B82F6]/45 bg-[#133058] text-[#60A5FA]",
  },
  {
    tier: "Low Risk",
    range: "0–24",
    count: 62,
    percentage: 82,
    barColor: "bg-[#2563EB]",
    badgeClass: "border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1]",
  },
] as const;

export const RISK_CATEGORIES: RiskCategory[] = [
  "Missing Information",
  "Duplicate Records",
  "Data Inconsistency",
  "Policy Violation",
  "Unusual Transaction",
  "Document Mismatch",
];

export const INITIAL_RISK_ASSESSMENTS: RiskAssessmentRecord[] = [
  {
    id: "RSK-9042",
    workflow: "Scholarship Application Processing",
    category: "Duplicate Records",
    score: 86,
    priority: "Critical",
    detectedIssue:
      "Applicant national ID matches an active award submission from the same academic term.",
    date: "Dec 10, 2026",
    dateSortKey: 20261210,
    daysAgo: 0,
    relatedAgent: "Risk Assessment Agent",
    supportingEvidence: [
      { label: "Matched Applicant ID", value: "APP-2026-0194 / APP-2026-0168" },
      { label: "Document Reference", value: "Student_Application_01.pdf" },
      { label: "Matched Field", value: "Government ID & Date of Birth" },
      { label: "Policy Rule", value: "SCH-DUP-01 (Single Award Per Cycle)" },
    ],
    riskExplanation:
      "Allowing duplicate applications to advance concurrently could result in double scholarship disbursement and audit non-compliance.",
    recommendedAction:
      "Isolate both submissions from automated award routing and escalate to a program reviewer for identity verification.",
  },
  {
    id: "RSK-9041",
    workflow: "Invoice Verification",
    category: "Unusual Transaction",
    score: 78,
    priority: "Critical",
    detectedIssue:
      "Invoice total exceeds approved purchase order ceiling by 18.4% without addendum.",
    date: "Dec 10, 2026",
    dateSortKey: 20261210,
    daysAgo: 0,
    relatedAgent: "Risk Assessment Agent",
    supportingEvidence: [
      { label: "Invoice Document", value: "Invoice_2026.pdf (#INV-7731)" },
      { label: "Approved PO Amount", value: "$23,200.00" },
      { label: "Submitted Invoice Total", value: "$27,480.00 (+$4,280.00)" },
      { label: "Threshold Rule", value: "FIN-TOL-05 (Max 5% Variance)" },
    ],
    riskExplanation:
      "Unreconciled invoice overages bypass budget controls and require formal finance authorization prior to settlement.",
    recommendedAction:
      "Hold disbursement and route variance evidence packet to the finance controller for manual verification.",
  },
  {
    id: "RSK-9039",
    workflow: "Document Verification",
    category: "Missing Information",
    score: 64,
    priority: "High",
    detectedIssue:
      "Income certificate lacks attesting officer seal and valid renewal reference ID.",
    date: "Dec 09, 2026",
    dateSortKey: 20261209,
    daysAgo: 1,
    relatedAgent: "Verification Agent",
    supportingEvidence: [
      { label: "Document", value: "Income_Certificate.pdf" },
      { label: "Applicant ID", value: "APP-2026-0211" },
      { label: "Missing Field", value: "Issuer Renewal Reference & Stamp" },
      { label: "Validation Rule", value: "DOC-COMP-03" },
    ],
    riskExplanation:
      "Incomplete income verification prevents objective eligibility scoring under need-based grant criteria.",
    recommendedAction:
      "Request an updated attested certificate from the applicant before advancing the application.",
  },
  {
    id: "RSK-9037",
    workflow: "Purchase Order Processing",
    category: "Policy Violation",
    score: 71,
    priority: "High",
    detectedIssue:
      "Selected supplier lacks an active tax clearance certificate for orders above $10,000.",
    date: "Dec 08, 2026",
    dateSortKey: 20261208,
    daysAgo: 2,
    relatedAgent: "Risk Assessment Agent",
    supportingEvidence: [
      { label: "Purchase Order", value: "PO-2026-0884" },
      { label: "Order Value", value: "$14,650.00" },
      { label: "Missing Compliance Record", value: "2026 Tax Clearance File" },
      { label: "Policy Reference", value: "PROC-COMP-12" },
    ],
    riskExplanation:
      "Issuing a purchase order to an unverified supplier breaches procurement compliance standards.",
    recommendedAction:
      "Pause order dispatch and notify procurement operations to collect the active tax certificate.",
  },
  {
    id: "RSK-9034",
    workflow: "Employee Onboarding",
    category: "Document Mismatch",
    score: 46,
    priority: "Medium",
    detectedIssue:
      "Legal surname spelling differs between offer record and uploaded identity scan.",
    date: "Dec 06, 2026",
    dateSortKey: 20261206,
    daysAgo: 4,
    relatedAgent: "Verification Agent",
    supportingEvidence: [
      { label: "Primary File", value: "Employee_Records.docx" },
      { label: "Identity Scan", value: "Identity_Proof.png" },
      { label: "Discrepancy", value: "Middle initial omitted on identity scan" },
    ],
    riskExplanation:
      "Name discrepancies across HR and payroll systems can delay tax registration and access provisioning.",
    recommendedAction:
      "Flag for HR coordinator confirmation prior to finalizing employee directory provisioning.",
  },
  {
    id: "RSK-9031",
    workflow: "Scholarship Application Processing",
    category: "Data Inconsistency",
    score: 41,
    priority: "Medium",
    detectedIssue:
      "Reported cumulative GPA (3.92) differs from parsed transcript summary (3.78).",
    date: "Dec 03, 2026",
    dateSortKey: 20261203,
    daysAgo: 7,
    relatedAgent: "Verification Agent",
    supportingEvidence: [
      { label: "Application Form", value: "Scholarship_Form.pdf (3.92 GPA)" },
      { label: "Transcript Extract", value: "Academic_Transcript.pdf (3.78 GPA)" },
      { label: "Threshold Minimum", value: "3.50 GPA Required" },
    ],
    riskExplanation:
      "While both scores exceed the minimum threshold, merit ranking formulas require an accurate verified GPA.",
    recommendedAction:
      "Send for manual verification against the official registrar transcript before ranking.",
  },
  {
    id: "RSK-9027",
    workflow: "Document Verification",
    category: "Missing Information",
    score: 22,
    priority: "Low",
    detectedIssue:
      "Optional secondary contact phone number omitted on enrollment confirmation scan.",
    date: "Nov 22, 2026",
    dateSortKey: 20261122,
    daysAgo: 18,
    relatedAgent: "Document Intelligence Agent",
    supportingEvidence: [
      { label: "Document", value: "Campus_Enrollment_Scan.jpg" },
      { label: "Primary Contact", value: "Verified institutional email present" },
    ],
    riskExplanation:
      "Low operational impact because verified primary academic email and student ID are complete.",
    recommendedAction:
      "Continue after verification while logging an informational completeness note.",
  },
  {
    id: "RSK-9022",
    workflow: "Invoice Verification",
    category: "Data Inconsistency",
    score: 19,
    priority: "Low",
    detectedIssue:
      "Billing period label uses DD/MM/YYYY format instead of workspace standard MM/DD/YYYY.",
    date: "Nov 11, 2026",
    dateSortKey: 20261111,
    daysAgo: 29,
    relatedAgent: "Document Intelligence Agent",
    supportingEvidence: [
      { label: "Vendor Document", value: "Vendor_Contract_Q4.pdf" },
      { label: "Normalized Date", value: "Dec 07, 2026" },
    ],
    riskExplanation:
      "Formatting variation was automatically normalized during schema parsing with zero monetary variance.",
    recommendedAction:
      "Continue after verification; no escalation required.",
  },
];

export const INITIAL_DECISION_RECOMMENDATIONS: DecisionRecommendationRecord[] =
  [
    {
      id: "DEC-7021",
      relatedWorkflow: "Scholarship Application Processing",
      identifiedIssue:
        "Duplicate national ID detected across APP-2026-0194 and APP-2026-0168.",
      recommendation: "Escalate to Authorized Reviewer",
      supportingEvidenceSummary:
        "Matched government ID and birth date across two active cycle submissions.",
      confidenceScore: 94,
      status: "Pending Review",
      shortExplanation:
        "Suggested because policy SCH-DUP-01 prohibits concurrent awards for identical applicant identifiers.",
      summary:
        "Escalate overlapping scholarship applications to an authorized program director before any award eligibility is finalized.",
      evidenceConsidered: [
        "Identical Government ID hash in Student_Application_01.pdf",
        "Matching Date of Birth across two application packets",
        "Active 2026 grant cycle ledger check",
      ],
      businessRules: [
        "SCH-DUP-01: Only one active scholarship application permitted per applicant per term.",
        "GOV-HUM-02: Duplicate identity escalations require human reviewer adjudication.",
      ],
      riskAssessmentSummary: "Critical Risk (Score 86/100) — Duplicate Records",
      recommendedNextAction:
        "Pause both applications and present side-by-side records in the Approvals queue for human resolution.",
      detailedExplanation:
        "The Decision Agent matched high-confidence identity markers across two submissions. Because scholarship awards involve financial disbursement, automated rejection is blocked in favor of human escalation.",
    },
    {
      id: "DEC-7018",
      relatedWorkflow: "Invoice Verification",
      identifiedIssue:
        "Invoice #INV-7731 exceeds approved PO amount by $4,280.00 (18.4%).",
      recommendation: "Flag for Human Review",
      supportingEvidenceSummary:
        "PO baseline $23,200 vs. invoice total $27,480 with no attached amendment.",
      confidenceScore: 91,
      status: "Pending Review",
      shortExplanation:
        "Suggested because variance exceeds the configured 5% tolerance limit under rule FIN-TOL-05.",
      summary:
        "Flag invoice batch for human finance review prior to any ledger posting or payment scheduling.",
      evidenceConsidered: [
        "Extracted subtotal and tax lines from Invoice_2026.pdf",
        "Purchase Order #8812 baseline total ($23,200.00)",
        "Absence of signed change-order attachment",
      ],
      businessRules: [
        "FIN-TOL-05: Invoices exceeding PO value by >5% must be reviewed by finance authority.",
      ],
      riskAssessmentSummary:
        "Critical Risk (Score 78/100) — Unusual Transaction",
      recommendedNextAction:
        "Hold payment authorization and request change-order documentation or finance sign-off.",
      detailedExplanation:
        "Automated ledger posting cannot proceed when an invoice surpasses its purchase order ceiling without an approved addendum.",
    },
    {
      id: "DEC-7015",
      relatedWorkflow: "Document Verification",
      identifiedIssue:
        "Income_Certificate.pdf missing attesting officer seal and renewal ID.",
      recommendation: "Request Additional Documents",
      supportingEvidenceSummary:
        "Mandatory issuer reference field empty on page 1 extraction.",
      confidenceScore: 89,
      status: "Pending Review",
      shortExplanation:
        "Suggested because eligibility verification cannot complete without an attested renewal reference.",
      summary:
        "Notify applicant to submit a clearly stamped and numbered income certificate before continuing review.",
      evidenceConsidered: [
        "Missing renewal reference ID in DOC-4017",
        "Low stamp contrast score in signature region",
      ],
      businessRules: [
        "DOC-COMP-03: Official income certificates must contain a legible issuing seal and reference number.",
      ],
      riskAssessmentSummary: "High Risk (Score 64/100) — Missing Information",
      recommendedNextAction:
        "Hold application in Pending Documents state until an attested copy is uploaded.",
      detailedExplanation:
        "Requesting updated documentation avoids premature rejection while preserving audit completeness.",
    },
    {
      id: "DEC-7012",
      relatedWorkflow: "Employee Onboarding",
      identifiedIssue:
        "Minor name formatting discrepancy between DOCX record and ID scan.",
      recommendation: "Send for Manual Verification",
      supportingEvidenceSummary:
        "Middle initial present in Employee_Records.docx, omitted in Identity_Proof.png.",
      confidenceScore: 84,
      status: "Pending Review",
      shortExplanation:
        "Suggested to ensure payroll and identity records match before account provisioning.",
      summary:
        "Route onboarding packet to HR operations for quick manual confirmation of legal name formatting.",
      evidenceConsidered: [
        "Parsed full name field in Employee_Records.docx",
        "Visual name field in Identity_Proof.png",
      ],
      businessRules: [
        "HR-ID-04: Directory provisioning requires confirmed alignment with legal identity proof.",
      ],
      riskAssessmentSummary: "Medium Risk (Score 46/100) — Document Mismatch",
      recommendedNextAction:
        "Confirm preferred legal display name in HR directory and release onboarding checklist.",
      detailedExplanation:
        "Small naming variations are common and easily resolved by an HR coordinator without halting the entire cohort.",
    },
    {
      id: "DEC-7009",
      relatedWorkflow: "Document Verification",
      identifiedIssue:
        "Minor date format difference normalized cleanly during extraction.",
      recommendation: "Continue After Verification",
      supportingEvidenceSummary:
        "Verified contract dates and zero monetary or clause inconsistencies.",
      confidenceScore: 96,
      status: "Pending Review",
      shortExplanation:
        "Suggested because date formatting was safely normalized and all compliance clauses passed.",
      summary:
        "Allow workflow progression to the standard human sign-off stage after logging the normalization note.",
      evidenceConsidered: [
        "Normalized date string in Vendor_Contract_Q4.pdf",
        "All mandatory signatory blocks verified",
      ],
      businessRules: [
        "DOC-NORM-01: Non-substantive date formatting differences may proceed after logging.",
      ],
      riskAssessmentSummary: "Low Risk (Score 19/100) — Data Inconsistency",
      recommendedNextAction:
        "Record audit note and advance packet to routine review.",
      detailedExplanation:
        "No policy thresholds were breached and extracted values remain consistent across all sections.",
    },
  ];

export const RISK_TREND_TIMELINE = [
  { period: "Week 1", highCritical: 9, mediumLow: 21 },
  { period: "Week 2", highCritical: 12, mediumLow: 24 },
  { period: "Week 3", highCritical: 7, mediumLow: 28 },
  { period: "Week 4", highCritical: 6, mediumLow: 21 },
];

export const TOP_RISK_CATEGORIES_TREND = [
  { category: "Missing Information", count: 34, widthPct: 85 },
  { category: "Data Inconsistency", count: 29, widthPct: 72 },
  { category: "Duplicate Records", count: 22, widthPct: 55 },
  { category: "Document Mismatch", count: 19, widthPct: 47 },
  { category: "Policy Violation", count: 14, widthPct: 35 },
  { category: "Unusual Transaction", count: 10, widthPct: 25 },
];
