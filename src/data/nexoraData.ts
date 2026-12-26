export interface AgentNodeData {
  id: string;
  name: string;
  shortLabel: string;
  code: string;
  role: string;
  statusText: string;
  angleDeg: number;
  ring: "inner" | "outer";
}

export interface WorkflowStage {
  step: number;
  title: string;
  agent: string;
  duration: string;
  shadeBg: string;
  shadeBorder: string;
  shadeDot: string;
  shadeText: string;
  badgeLabel: string;
  summary: string;
  metrics: { label: string; value: string }[];
}

export interface FeatureItem {
  id: string;
  title: string;
  description: string;
  tag: string;
  iconKey:
    | "orchestration"
    | "document"
    | "risk"
    | "decision"
    | "healing"
    | "approval";
}

export interface ProcessStep {
  number: string;
  title: string;
  description: string;
  agentRef: string;
}

export interface TechItem {
  name: string;
  category: string;
  description: string;
  code: string;
}

export const HERO_AGENT_NODES: AgentNodeData[] = [
  {
    id: "nlu",
    name: "Natural Language Understanding Agent",
    shortLabel: "NLU Agent",
    code: "NLU-01",
    role: "Parses intent, entities, constraints, and policy scope from natural language commands.",
    statusText: "INTENT PARSED · 99.4%",
    angleDeg: -90,
    ring: "outer",
  },
  {
    id: "planner",
    name: "Workflow Planning Agent",
    shortLabel: "Workflow Planner",
    code: "PLN-02",
    role: "Constructs an ordered DAG execution graph and assigns specialized sub-agents.",
    statusText: "DAG COMPILED · 8 STAGES",
    angleDeg: -54,
    ring: "outer",
  },
  {
    id: "doc",
    name: "Document Intelligence Agent",
    shortLabel: "Document Intel",
    code: "DOC-03",
    role: "Extracts structured fields, tables, and credentials from uploaded records.",
    statusText: "SCHEMA EXTRACTED · OCR",
    angleDeg: -18,
    ring: "outer",
  },
  {
    id: "verify",
    name: "Verification Agent",
    shortLabel: "Verification",
    code: "VRF-04",
    role: "Cross-checks extracted claims against eligibility thresholds and source records.",
    statusText: "CROSS-CHECK · VERIFIED",
    angleDeg: 18,
    ring: "outer",
  },
  {
    id: "risk",
    name: "Risk Assessment Agent",
    shortLabel: "Risk Assessment",
    code: "RSK-05",
    role: "Detects anomalies, duplicate submissions, and policy compliance exceptions.",
    statusText: "RISK SCORE · 0.14 LOW",
    angleDeg: 54,
    ring: "outer",
  },
  {
    id: "decision",
    name: "Decision Agent",
    shortLabel: "Decision Agent",
    code: "DEC-06",
    role: "Synthesizes evidence-backed recommendations based on deterministic rules.",
    statusText: "RECOMMENDATION · READY",
    angleDeg: 90,
    ring: "outer",
  },
  {
    id: "approval",
    name: "Human Approval System",
    shortLabel: "Human Approval",
    code: "HAP-07",
    role: "Pauses sensitive state transitions for explicit human review and sign-off.",
    statusText: "GATE · HUMAN CONTROL",
    angleDeg: 126,
    ring: "outer",
  },
  {
    id: "execution",
    name: "Execution Agent",
    shortLabel: "Execution Agent",
    code: "EXE-08",
    role: "Executes approved downstream actions idempotently across connected targets.",
    statusText: "DISPATCH · STANDBY",
    angleDeg: 162,
    ring: "outer",
  },
  {
    id: "monitoring",
    name: "Monitoring Agent",
    shortLabel: "Monitoring",
    code: "MON-09",
    role: "Tracks step latency, audit logs, and state integrity across active workflows.",
    statusText: "TELEMETRY · STREAMING",
    angleDeg: 198,
    ring: "outer",
  },
  {
    id: "healing",
    name: "Self-Healing Agent",
    shortLabel: "Self-Healing",
    code: "SHL-10",
    role: "Detects transient tool failures, applies fallback paths, and safely retries.",
    statusText: "RECOVERY · ARMED",
    angleDeg: 234,
    ring: "outer",
  },
];

export const SAMPLE_WORKFLOW_COMMAND =
  "Process scholarship applications, verify documents, identify risks, and forward eligible applications for approval.";

export const WORKFLOW_TIMELINE_STAGES: WorkflowStage[] = [
  {
    step: 1,
    title: "Command received",
    agent: "Orchestration Gateway",
    duration: "0.12s",
    shadeBg: "bg-[#0F2340]",
    shadeBorder: "border-[#1E3A5F]",
    shadeDot: "bg-[#60A5FA]/60",
    shadeText: "text-[#A9BBD1]",
    badgeLabel: "INGESTED",
    summary:
      "Text instruction captured, normalized, and bound to a traceable workflow execution ID.",
    metrics: [
      { label: "Run ID", value: "NXR-2026-8419" },
      { label: "Input Mode", value: "Text Command" },
      { label: "Policy Profile", value: "Academic-Grants-v2" },
    ],
  },
  {
    step: 2,
    title: "Understanding request",
    agent: "Natural Language Understanding Agent",
    duration: "0.48s",
    shadeBg: "bg-[#11294A]",
    shadeBorder: "border-[#234876]",
    shadeDot: "bg-[#60A5FA]/75",
    shadeText: "text-[#BFDBFE]",
    badgeLabel: "PARSED",
    summary:
      "Identified 4 primary objectives: application intake, document verification, risk screening, and approval routing.",
    metrics: [
      { label: "Domain", value: "Scholarship Review" },
      { label: "Intent Confidence", value: "99.2%" },
      { label: "Approval Required", value: "Enforced" },
    ],
  },
  {
    step: 3,
    title: "Planning workflow",
    agent: "Workflow Planning Agent",
    duration: "0.64s",
    shadeBg: "bg-[#133058]",
    shadeBorder: "border-[#27558F]",
    shadeDot: "bg-[#60A5FA]/85",
    shadeText: "text-[#BFDBFE]",
    badgeLabel: "GRAPH BUILT",
    summary:
      "Constructed a 6-agent directed execution plan with deterministic checkpoints and retry guardrails.",
    metrics: [
      { label: "Assigned Agents", value: "6 Specialized" },
      { label: "Fallback Rules", value: "Self-Healing Armed" },
      { label: "Batch Size", value: "24 Applications" },
    ],
  },
  {
    step: 4,
    title: "Extracting documents",
    agent: "Document Intelligence Agent",
    duration: "1.85s",
    shadeBg: "bg-[#143766]",
    shadeBorder: "border-[#2D64A8]",
    shadeDot: "bg-[#3B82F6]",
    shadeText: "text-[#DBEAFE]",
    badgeLabel: "EXTRACTED",
    summary:
      "Parsed academic transcripts, enrollment letters, and household income statements into validated JSON records.",
    metrics: [
      { label: "Files Parsed", value: "72 Documents" },
      { label: "Field Completeness", value: "98.6%" },
      { label: "Schema Validation", value: "Passed" },
    ],
  },
  {
    step: 5,
    title: "Verifying information",
    agent: "Verification Agent",
    duration: "1.12s",
    shadeBg: "bg-[#153E75]",
    shadeBorder: "border-[#3372C2]",
    shadeDot: "bg-[#3B82F6]",
    shadeText: "text-[#DBEAFE]",
    badgeLabel: "VERIFIED",
    summary:
      "Cross-checked GPA cutoffs, institutional accreditation, and applicant identity markers across submitted files.",
    metrics: [
      { label: "Criteria Matched", value: "21 / 24 Eligible" },
      { label: "Missing Docs", value: "2 Flagged" },
      { label: "Checksum Match", value: "Confirmed" },
    ],
  },
  {
    step: 6,
    title: "Assessing risk",
    agent: "Risk Assessment Agent",
    duration: "0.94s",
    shadeBg: "bg-[#174685]",
    shadeBorder: "border-[#3B82F6]/70",
    shadeDot: "bg-[#60A5FA]",
    shadeText: "text-[#EFF6FF]",
    badgeLabel: "SCREENED",
    summary:
      "Detected 1 duplicate applicant ID and 2 income-transcript discrepancies; isolated flagged records from fast-track batch.",
    metrics: [
      { label: "Duplicates Found", value: "1 Isolated" },
      { label: "Policy Exceptions", value: "2 Escalated" },
      { label: "Batch Risk Tier", value: "Low (0.14)" },
    ],
  },
  {
    step: 7,
    title: "Decision generated",
    agent: "Decision Agent",
    duration: "0.52s",
    shadeBg: "bg-[#1A4E96]",
    shadeBorder: "border-[#60A5FA]/65",
    shadeDot: "bg-[#93C5FD]",
    shadeText: "text-[#F8FAFC]",
    badgeLabel: "RECOMMENDED",
    summary:
      "Compiled an evidence-backed approval packet: 21 applications recommended for award disbursement, 3 held for manual review.",
    metrics: [
      { label: "Eligible Packet", value: "21 Applicants" },
      { label: "Manual Hold", value: "3 Applicants" },
      { label: "Audit Trail", value: "Attached" },
    ],
  },
  {
    step: 8,
    title: "Waiting for human approval",
    agent: "Human Approval System",
    duration: "Active Gate",
    shadeBg: "bg-[#1D57A8]/85",
    shadeBorder: "border-[#60A5FA]",
    shadeDot: "bg-[#BFDBFE]",
    shadeText: "text-[#F8FAFC]",
    badgeLabel: "AWAITING APPROVAL",
    summary:
      "Execution paused at mandatory governance checkpoint. Reviewer authorization is required before forwarding awards.",
    metrics: [
      { label: "Gate Status", value: "Pending Sign-Off" },
      { label: "Approver Role", value: "Program Director" },
      { label: "Next Agent", value: "Execution Agent" },
    ],
  },
];

export const FEATURE_ITEMS: FeatureItem[] = [
  {
    id: "orchestration",
    title: "Multi-Agent Orchestration",
    description:
      "Coordinate specialized AI agents to complete complex tasks.",
    tag: "GRAPH COORDINATION",
    iconKey: "orchestration",
  },
  {
    id: "document",
    title: "Intelligent Document Processing",
    description:
      "Extract and analyse information from uploaded documents.",
    tag: "STRUCTURED EXTRACTION",
    iconKey: "document",
  },
  {
    id: "risk",
    title: "Risk Assessment Intelligence",
    description:
      "Detect inconsistencies, duplicate records, and potential risks.",
    tag: "ANOMALY SCREENING",
    iconKey: "risk",
  },
  {
    id: "decision",
    title: "Decision Intelligence",
    description:
      "Generate evidence-based recommendations using configured rules.",
    tag: "POLICY REASONING",
    iconKey: "decision",
  },
  {
    id: "healing",
    title: "Self-Healing Workflows",
    description:
      "Handle recoverable failures and safely retry operations.",
    tag: "FAULT RECOVERY",
    iconKey: "healing",
  },
  {
    id: "approval",
    title: "Human-in-the-Loop Approval",
    description:
      "Keep humans in control of sensitive and important decisions.",
    tag: "GOVERNANCE GATE",
    iconKey: "approval",
  },
];

export const HOW_IT_WORKS_STEPS: ProcessStep[] = [
  {
    number: "01",
    title: "Give a Command",
    description:
      "Describe the operational objective in plain natural language text along with relevant documents or rules.",
    agentRef: "Text Command Interface",
  },
  {
    number: "02",
    title: "Understand & Plan",
    description:
      "The NLU and Planning agents parse intent, constraints, and compile an ordered multi-agent workflow.",
    agentRef: "NLU & Planning Agents",
  },
  {
    number: "03",
    title: "Coordinate AI Agents",
    description:
      "Document Intelligence and Verification agents extract fields, validate records, and share structured state.",
    agentRef: "Document & Verification Agents",
  },
  {
    number: "04",
    title: "Assess Risks & Decide",
    description:
      "Risk Assessment screens for anomalies and duplicates before the Decision Agent drafts recommendations.",
    agentRef: "Risk & Decision Agents",
  },
  {
    number: "05",
    title: "Human Approval",
    description:
      "Sensitive actions pause at an auditable checkpoint so human reviewers retain final authority.",
    agentRef: "Human Approval System",
  },
  {
    number: "06",
    title: "Execute & Monitor",
    description:
      "Approved tasks run cleanly while Monitoring and Self-Healing agents track telemetry and recover faults.",
    agentRef: "Execution, Monitoring & Self-Healing",
  },
];

export const TECHNOLOGY_ITEMS: TechItem[] = [
  {
    name: "Python",
    category: "Core Runtime",
    description: "Typed asynchronous agent services and orchestration logic.",
    code: "PY",
  },
  {
    name: "FastAPI",
    category: "API Layer",
    description: "High-throughput service endpoints and schema validation.",
    code: "FA",
  },
  {
    name: "Next.js",
    category: "Frontend Interface",
    description: "Responsive enterprise web architecture and visual telemetry.",
    code: "NX",
  },
  {
    name: "LangGraph",
    category: "Agent Graphs",
    description: "Stateful multi-agent control flow and human-in-the-loop checkpoints.",
    code: "LG",
  },
  {
    name: "MongoDB",
    category: "Document Store",
    description: "Flexible persistence for workflow state, artifacts, and audit trails.",
    code: "DB",
  },
  {
    name: "Large Language Models",
    category: "Reasoning Engine",
    description: "Natural language comprehension, synthesis, and policy evaluation.",
    code: "LLM",
  },
];
