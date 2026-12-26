"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  GitBranch,
  Menu,
  Play,
  RefreshCw,
  Search,
  CheckCircle2,
  Activity,
  ShieldAlert,
} from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import {
  executionsApi,
  getApiErrorMessage,
  orchestratorApi,
  verificationsApi,
} from "@/lib/apiClient";
import {
  ExecutionRecord,
  OrchestratorRunResponse,
  VerificationRecord,
} from "@/lib/types";

interface DomainWorkflowDefinition {
  moduleName: string;
  tabHref: string;
  category: string;
  sampleCommand: string;
  description: string;
}

const DOMAIN_WORKFLOW_DEFINITIONS: DomainWorkflowDefinition[] = [
  {
    moduleName: "Student Management",
    tabHref: "/modules?tab=students",
    category: "Academic Records",
    sampleCommand: "Show all CSE students in year 2.",
    description:
      "Student registration, profile lookup, department/year filtering, updates, and approval-gated deletions.",
  },
  {
    moduleName: "Scholarship Management",
    tabHref: "/modules?tab=scholarships",
    category: "Financial Aid",
    sampleCommand: "Show scholarships available for second-year students.",
    description:
      "Scholarship program setup, student eligibility checks, duplicate-safe applications, and approved status decisions.",
  },
  {
    moduleName: "Attendance Management",
    tabHref: "/modules?tab=attendance",
    category: "Compliance & Attendance",
    sampleCommand: "Show students whose attendance is below 75 percent.",
    description:
      "Attendance recording, aggregate percentages, low-attendance shortage detection, updates, and gated removal.",
  },
  {
    moduleName: "Admission Management",
    tabHref: "/modules?tab=admissions",
    category: "Admissions",
    sampleCommand: "Show pending admission applications.",
    description:
      "Application intake, progress tracking, program/status filtering, and approval-enforced admission decisions.",
  },
  {
    moduleName: "Examination Management",
    tabHref: "/modules?tab=examinations",
    category: "Examinations",
    sampleCommand: "Show all scheduled examinations.",
    description:
      "Exam creation, marks recording/updating, statistics calculation, and approval-gated result publication.",
  },
  {
    moduleName: "Faculty Management",
    tabHref: "/modules?tab=faculty",
    category: "Faculty Operations",
    sampleCommand: "Find faculty members in the CSE department.",
    description:
      "Faculty onboarding, directory search by department/designation, profile updates, and approval-gated deletions.",
  },
  {
    moduleName: "Research Management",
    tabHref: "/modules?tab=research",
    category: "Research & Grants",
    sampleCommand: "Show ongoing research projects.",
    description:
      "Research project lifecycle tracking, milestones, formal approval submission, and gated status approvals.",
  },
  {
    moduleName: "Document Management",
    tabHref: "/documents",
    category: "Document Intelligence",
    sampleCommand: "Show all uploaded documents needing review.",
    description:
      "PDF/DOCX/TXT/Image upload, Tesseract OCR extraction, Gemini classification, validation, and gated delete.",
  },
];

function WorkflowsContent() {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [executions, setExecutions] = useState<ExecutionRecord[]>([]);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [runningModule, setRunningModule] = useState<string | null>(null);
  const [quickRunResult, setQuickRunResult] =
    useState<OrchestratorRunResponse | null>(null);

  const loadTelemetry = useCallback(async () => {
    const [execRes, verRes] = await Promise.allSettled([
      executionsApi.list(),
      verificationsApi.list(),
    ]);
    if (execRes.status === "fulfilled") {
      setErrorMsg(null);
      setExecutions(execRes.value.executions ?? []);
    } else {
      setErrorMsg(getApiErrorMessage(execRes.reason));
    }
    if (verRes.status === "fulfilled") {
      setVerifications(verRes.value.verifications ?? []);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadTelemetry();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadTelemetry]);

  const handleRefresh = () => {
    setLoading(true);
    setErrorMsg(null);
    void loadTelemetry();
  };

  const filteredWorkflows = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return DOMAIN_WORKFLOW_DEFINITIONS;
    return DOMAIN_WORKFLOW_DEFINITIONS.filter(
      (wf) =>
        wf.moduleName.toLowerCase().includes(q) ||
        wf.category.toLowerCase().includes(q) ||
        wf.description.toLowerCase().includes(q)
    );
  }, [searchQuery]);

  const handleQuickRun = async (wf: DomainWorkflowDefinition) => {
    setRunningModule(wf.moduleName);
    setErrorMsg(null);
    try {
      const res = await orchestratorApi.run({ command: wf.sampleCommand });
      setQuickRunResult(res);
      await loadTelemetry();
    } catch (err) {
      setErrorMsg(getApiErrorMessage(err));
    } finally {
      setRunningModule(null);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={() => {}}
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <header className="sticky top-0 z-30 border-b border-[#1E3A5F]/85 bg-[#071426]/90 backdrop-blur-xl">
          <div className="px-5 sm:px-7 py-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3.5 min-w-0">
              <button
                type="button"
                onClick={() => setMobileSidebarOpen(true)}
                className="lg:hidden flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1]"
              >
                <Menu className="w-4 h-4" />
              </button>
              <div>
                <h1 className="text-xl sm:text-2xl font-bold text-[#F8FAFC] flex items-center gap-2">
                  <GitBranch className="w-5 h-5 text-[#60A5FA]" />
                  <span>Domain Workflows</span>
                </h1>
                <p className="text-xs sm:text-sm text-[#A9BBD1]">
                  Live orchestrator execution pipelines across all 8 NEXORA AI
                  domain modules.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5 ml-auto">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-[#60A5FA]" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter workflows..."
                  className="rounded-xl border border-[#1E3A5F] bg-[#102440] pl-8 pr-3 py-2 text-xs text-[#F8FAFC]"
                />
              </div>
              <button
                type="button"
                onClick={handleRefresh}
                disabled={loading}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#102440] px-3 py-2 text-xs text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
              >
                <RefreshCw
                  className={`w-3.5 h-3.5 text-[#60A5FA] ${
                    loading ? "animate-spin" : ""
                  }`}
                />
              </button>
              <UserSessionMenu />
            </div>
          </div>
        </header>

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {errorMsg && (
            <div className="rounded-xl border border-amber-400/40 bg-amber-950/25 px-4 py-3 text-xs text-amber-200 flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          {quickRunResult && (
            <div className="rounded-2xl border border-[#3B82F6]/50 bg-[#142B49] p-4 space-y-1.5 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-mono text-[#60A5FA]">
                  Quick Orchestrator Run: {quickRunResult.command_id}
                </span>
                <span className="rounded-full border border-[#3B82F6]/50 bg-[#0B1B32] px-2.5 py-0.5 font-mono text-[10px]">
                  {quickRunResult.workflow_status}
                </span>
              </div>
              <p className="text-[#DBEAFE]">
                {typeof quickRunResult.response === "string"
                  ? quickRunResult.response
                  : String(
                      (quickRunResult.response as Record<string, unknown>)
                        ?.message ||
                        quickRunResult.error ||
                        "Pipeline finished."
                    )}
              </p>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4">
              <span className="text-xs text-[#A9BBD1]">
                Configured Domain Pipelines
              </span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {DOMAIN_WORKFLOW_DEFINITIONS.length}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4">
              <span className="text-xs text-[#A9BBD1] flex items-center gap-1.5">
                <Activity className="w-3.5 h-3.5 text-[#60A5FA]" />
                Visible Executions
              </span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {errorMsg ? "Restricted" : executions.length}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4">
              <span className="text-xs text-[#A9BBD1] flex items-center gap-1.5">
                <CheckCircle2 className="w-3.5 h-3.5 text-[#60A5FA]" />
                VERIFIED Verifications
              </span>
              <p className="mt-2 text-2xl font-bold text-[#60A5FA]">
                {errorMsg
                  ? "Restricted"
                  : verifications.filter(
                      (v) => v.verification_status === "VERIFIED"
                    ).length}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {filteredWorkflows.map((wf) => {
              const modExecs = executions.filter(
                (e) => e.module === wf.moduleName
              );
              const modVers = verifications.filter(
                (v) =>
                  v.module === wf.moduleName &&
                  v.verification_status === "VERIFIED"
              );
              return (
                <div
                  key={wf.moduleName}
                  className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 flex flex-col justify-between gap-4"
                >
                  <div className="space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2 py-0.5 font-mono text-[10px] text-[#60A5FA]">
                        {wf.category}
                      </span>
                      <span className="font-mono text-[11px] text-[#A9BBD1]">
                        {modExecs.length} runs · {modVers.length} verified
                      </span>
                    </div>
                    <h2 className="text-base font-bold text-[#F8FAFC]">
                      {wf.moduleName}
                    </h2>
                    <p className="text-xs text-[#A9BBD1] leading-relaxed">
                      {wf.description}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-[#1E3A5F]">
                    <button
                      type="button"
                      disabled={runningModule === wf.moduleName}
                      onClick={() => void handleQuickRun(wf)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] disabled:opacity-50 px-3 py-1.5 text-xs font-semibold text-[#F8FAFC] cursor-pointer"
                    >
                      <Play className="w-3.5 h-3.5" />
                      <span>
                        {runningModule === wf.moduleName
                          ? "Running..."
                          : "Test Sample Query"}
                      </span>
                    </button>

                    <Link
                      href={wf.tabHref}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD]"
                    >
                      <span>Open Module</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                  </div>
                </div>
              );
            })}
          </div>
        </main>
      </div>
    </div>
  );
}

export function WorkflowsClient() {
  return (
    <AuthGuard>
      <WorkflowsContent />
    </AuthGuard>
  );
}
