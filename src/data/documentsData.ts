export type DocumentFileType = "PDF" | "DOCX" | "PNG" | "JPG";

export type DocumentProcessingStatus =
  | "Uploaded"
  | "Processing"
  | "Processed"
  | "Needs Review"
  | "Failed";

export interface ExtractedFieldItem {
  label: string;
  value: string;
}

export interface DocumentTimelineItem {
  stage: string;
  time: string;
  detail: string;
  state: "completed" | "active" | "pending" | "attention";
}

export interface DocumentRecord {
  id: string;
  name: string;
  fileType: DocumentFileType;
  fileSize: string;
  relatedWorkflow: string;
  uploadedDate: string;
  uploadedSortKey: number;
  status: DocumentProcessingStatus;
  extractedInfo: ExtractedFieldItem[];
  verificationResults: string[];
  missingInformation: string[];
  duplicateDetectionStatus: string;
  timeline: DocumentTimelineItem[];
  previewNote: string;
  localObjectUrl?: string;
}

export interface DocumentNotification {
  id: string;
  message: string;
  time: string;
}

export const DOCUMENT_SUMMARY_CARDS = [
  {
    id: "total",
    label: "Total Documents",
    value: 248,
    caption: "Workspace document repository",
  },
  {
    id: "processed",
    label: "Processed",
    value: 186,
    caption: "Extraction pipeline complete",
  },
  {
    id: "pending",
    label: "Pending Review",
    value: 42,
    caption: "Awaiting operator verification",
  },
  {
    id: "issues",
    label: "Issues Detected",
    value: 20,
    caption: "Flagged for missing or invalid fields",
  },
] as const;

export const DOCUMENT_NOTIFICATIONS: DocumentNotification[] = [
  {
    id: "dn-1",
    message: "Income_Certificate.pdf flagged for missing issuer signature.",
    time: "6 mins ago",
  },
  {
    id: "dn-2",
    message: "Student_Application_01.pdf passed validation checks.",
    time: "22 mins ago",
  },
];

export const INITIAL_DOCUMENTS_DATA: DocumentRecord[] = [
  {
    id: "DOC-4018",
    name: "Student_Application_01.pdf",
    fileType: "PDF",
    fileSize: "1.42 MB",
    relatedWorkflow: "Scholarship Application Processing",
    uploadedDate: "Dec 10, 2026",
    uploadedSortKey: 202612101930,
    status: "Processed",
    extractedInfo: [
      { label: "Student Name", value: "Aarav Kulkarni" },
      { label: "Application ID", value: "APP-2026-0194" },
      { label: "Document ID", value: "DOC-4018-SA" },
      { label: "Date", value: "Dec 10, 2026" },
      { label: "Institution Name", value: "National Institute of Technology" },
    ],
    verificationResults: [
      "Applicant signature and date block detected",
      "Enrollment year matches active 2026 academic cycle",
      "Institutional seal reference matched",
    ],
    missingInformation: [],
    duplicateDetectionStatus: "No duplicate records detected across active intake",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "19:30:02",
        detail: "File received and registered as DOC-4018.",
        state: "completed",
      },
      {
        stage: "Structured Field Extraction",
        time: "19:30:09",
        detail: "Sample schema fields populated for review.",
        state: "completed",
      },
      {
        stage: "Verification & Duplicate Check",
        time: "19:30:14",
        detail: "Cross-check passed with zero duplicate IDs.",
        state: "completed",
      },
    ],
    previewNote:
      "3-page PDF application packet containing applicant profile, academic history, and declaration.",
  },
  {
    id: "DOC-4017",
    name: "Income_Certificate.pdf",
    fileType: "PDF",
    fileSize: "860 KB",
    relatedWorkflow: "Scholarship Application Processing",
    uploadedDate: "Dec 10, 2026",
    uploadedSortKey: 202612101845,
    status: "Needs Review",
    extractedInfo: [
      { label: "Student Name", value: "Meera Nair" },
      { label: "Application ID", value: "APP-2026-0211" },
      { label: "Document ID", value: "DOC-4017-IC" },
      { label: "Date", value: "Dec 08, 2026" },
      { label: "Institution Name", value: "State Engineering College" },
    ],
    verificationResults: [
      "Issuing authority header detected",
      "Annual household income bracket parsed",
    ],
    missingInformation: [
      "Attesting officer stamp clarity is low on page 1",
      "Certificate renewal reference number missing",
    ],
    duplicateDetectionStatus: "Unique document checksum; no duplicates found",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "18:45:10",
        detail: "PDF ingested into Scholarship workflow queue.",
        state: "completed",
      },
      {
        stage: "Structured Field Extraction",
        time: "18:45:18",
        detail: "Extracted applicant and income threshold fields.",
        state: "completed",
      },
      {
        stage: "Flagged for Operator Review",
        time: "18:45:23",
        detail: "Routed to review queue due to missing reference ID.",
        state: "attention",
      },
    ],
    previewNote:
      "1-page official household income certificate submitted for need-based scholarship review.",
  },
  {
    id: "DOC-4016",
    name: "Employee_Records.docx",
    fileType: "DOCX",
    fileSize: "524 KB",
    relatedWorkflow: "Employee Onboarding",
    uploadedDate: "Dec 10, 2026",
    uploadedSortKey: 202612101620,
    status: "Processing",
    extractedInfo: [
      { label: "Student Name", value: "Rohan Verma (Candidate)" },
      { label: "Application ID", value: "ONB-2026-0842" },
      { label: "Document ID", value: "DOC-4016-ER" },
      { label: "Date", value: "Dec 10, 2026" },
      { label: "Institution Name", value: "NEXORA Engineering Division" },
    ],
    verificationResults: [
      "DOCX structure validated and sections indexed",
      "Awaiting final compliance field cross-check",
    ],
    missingInformation: ["Pending final verification pass"],
    duplicateDetectionStatus: "Scan in progress",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "16:20:05",
        detail: "Uploaded for Employee Onboarding batch.",
        state: "completed",
      },
      {
        stage: "Section Parsing Active",
        time: "16:20:14",
        detail: "Extracting tax, role, and emergency contact blocks.",
        state: "active",
      },
      {
        stage: "Verification Gate",
        time: "Pending",
        detail: "Scheduled immediately after parsing finishes.",
        state: "pending",
      },
    ],
    previewNote:
      "Structured Word document containing onboarding checklist, tax declaration, and role assignment.",
  },
  {
    id: "DOC-4015",
    name: "Invoice_2026.pdf",
    fileType: "PDF",
    fileSize: "1.18 MB",
    relatedWorkflow: "Invoice Verification",
    uploadedDate: "Dec 09, 2026",
    uploadedSortKey: 202612091710,
    status: "Processed",
    extractedInfo: [
      { label: "Student Name", value: "Apex Cloud Systems (Vendor)" },
      { label: "Application ID", value: "INV-2026-7731" },
      { label: "Document ID", value: "DOC-4015-IV" },
      { label: "Date", value: "Dec 09, 2026" },
      { label: "Institution Name", value: "Enterprise Procurement Unit" },
    ],
    verificationResults: [
      "Line-item totals reconcile with PO #8812",
      "Tax registration identifier verified",
    ],
    missingInformation: [],
    duplicateDetectionStatus: "No duplicate invoice numbers found",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "17:10:12",
        detail: "Vendor invoice added to verification queue.",
        state: "completed",
      },
      {
        stage: "Line-Item Extraction",
        time: "17:10:21",
        detail: "Parsed 12 billing line items and subtotal.",
        state: "completed",
      },
      {
        stage: "Verification Complete",
        time: "17:10:28",
        detail: "Marked Processed with zero discrepancies.",
        state: "completed",
      },
    ],
    previewNote:
      "2-page commercial invoice PDF with itemized service charges and tax breakdown.",
  },
  {
    id: "DOC-4014",
    name: "Identity_Proof.png",
    fileType: "PNG",
    fileSize: "2.05 MB",
    relatedWorkflow: "Employee Onboarding",
    uploadedDate: "Dec 09, 2026",
    uploadedSortKey: 202612091140,
    status: "Uploaded",
    extractedInfo: [
      { label: "Student Name", value: "Ananya Deshmukh" },
      { label: "Application ID", value: "ONB-2026-0839" },
      { label: "Document ID", value: "DOC-4014-ID" },
      { label: "Date", value: "Dec 09, 2026" },
      { label: "Institution Name", value: "Civil Identity Registry" },
    ],
    verificationResults: ["Image resolution check passed (300 DPI)"],
    missingInformation: ["Queued for automated extraction pipeline"],
    duplicateDetectionStatus: "Not yet evaluated",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "11:40:00",
        detail: "PNG scan staged in workspace repository.",
        state: "completed",
      },
      {
        stage: "Queued for Extraction",
        time: "Pending",
        detail: "Waiting for Document Intelligence Agent slot.",
        state: "pending",
      },
    ],
    previewNote:
      "High-resolution PNG identity card scan staged for onboarding verification.",
  },
  {
    id: "DOC-4013",
    name: "Scholarship_Form.pdf",
    fileType: "PDF",
    fileSize: "690 KB",
    relatedWorkflow: "Scholarship Application Processing",
    uploadedDate: "Dec 08, 2026",
    uploadedSortKey: 202612081505,
    status: "Failed",
    extractedInfo: [
      { label: "Student Name", value: "Karthik Subramanian" },
      { label: "Application ID", value: "APP-2026-0172" },
      { label: "Document ID", value: "DOC-4013-SF" },
      { label: "Date", value: "Dec 08, 2026" },
      { label: "Institution Name", value: "Central Science University" },
    ],
    verificationResults: [
      "File header readable, partial metadata recovered",
    ],
    missingInformation: [
      "Page 2 declaration block unreadable due to scan skew",
      "Academic advisor countersignature not detected",
    ],
    duplicateDetectionStatus:
      "Potential match flagged against APP-2026-0168 — requires review",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "15:05:11",
        detail: "PDF submitted to Scholarship pipeline.",
        state: "completed",
      },
      {
        stage: "Extraction Failed",
        time: "15:05:24",
        detail: "Page 2 image quality below minimum readability threshold.",
        state: "attention",
      },
    ],
    previewNote:
      "2-page scholarship application form requiring re-upload of a clear second page.",
  },
  {
    id: "DOC-4012",
    name: "Vendor_Contract_Q4.pdf",
    fileType: "PDF",
    fileSize: "3.10 MB",
    relatedWorkflow: "Purchase Order Processing",
    uploadedDate: "Dec 07, 2026",
    uploadedSortKey: 202612071420,
    status: "Processed",
    extractedInfo: [
      { label: "Student Name", value: "Northstar Logistics (Signatory)" },
      { label: "Application ID", value: "PO-2026-0884" },
      { label: "Document ID", value: "DOC-4012-VC" },
      { label: "Date", value: "Dec 07, 2026" },
      { label: "Institution Name", value: "Procurement & Legal Operations" },
    ],
    verificationResults: [
      "Master service terms and renewal dates verified",
      "Authorized signatory blocks present",
    ],
    missingInformation: [],
    duplicateDetectionStatus: "No duplicate contract versions detected",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "14:20:04",
        detail: "Contract PDF registered in procurement folder.",
        state: "completed",
      },
      {
        stage: "Processed & Archived",
        time: "14:20:33",
        detail: "All clauses indexed cleanly.",
        state: "completed",
      },
    ],
    previewNote:
      "12-page supplier agreement covering Q4 fulfillment terms and SLA clauses.",
  },
  {
    id: "DOC-4011",
    name: "Campus_Enrollment_Scan.jpg",
    fileType: "JPG",
    fileSize: "1.04 MB",
    relatedWorkflow: "Document Verification",
    uploadedDate: "Dec 06, 2026",
    uploadedSortKey: 202612061015,
    status: "Needs Review",
    extractedInfo: [
      { label: "Student Name", value: "Diya Menon" },
      { label: "Application ID", value: "APP-2026-0149" },
      { label: "Document ID", value: "DOC-4011-CE" },
      { label: "Date", value: "Dec 06, 2026" },
      { label: "Institution Name", value: "Institute of Applied Sciences" },
    ],
    verificationResults: ["Enrollment registration number extracted"],
    missingInformation: ["Registrar seal date partially cropped"],
    duplicateDetectionStatus: "No duplicate enrollment certificates found",
    timeline: [
      {
        stage: "Document Uploaded",
        time: "10:15:08",
        detail: "JPG attachment staged for verification.",
        state: "completed",
      },
      {
        stage: "Needs Review",
        time: "10:15:19",
        detail: "Cropped margin flagged for human confirmation.",
        state: "attention",
      },
    ],
    previewNote:
      "Single-page scanned enrollment confirmation letter from university registrar.",
  },
];
