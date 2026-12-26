"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { BarChart3, Download, Menu, RefreshCw } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import {
  approvalsApi,
  documentsApi,
  executionsApi,
  getApiErrorMessage,
  verificationsApi,
} from "@/lib/apiClient";
import {
  ApprovalRequestRecord,
  DocumentRecord,
  ExecutionRecord,
  VerificationRecord,
} from "@/lib/types";

function AnalyticsContent() {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [executions, setExecutions] = useState<ExecutionRecord[]>([]);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequestRecord[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [restrictedNotes, setRestrictedNotes] = useState<string[]>([]);

  const loadAnalytics = useCallback(async () => {
    const notes: string[] = [];
    const [exRes, verRes, aprRes, docRes] = await Promise.allSettled([
      executionsApi.list(),
      verificationsApi.list(),
      approvalsApi.listPending(),
      documentsApi.list(),
    ]);

    if (exRes.status === "fulfilled") {
      setExecutions(exRes.value.executions ?? []);
    } else {
      notes.push(`Executions: ${getApiErrorMessage(exRes.reason)}`);
    }

    if (verRes.status === "fulfilled") {
      setVerifications(verRes.value.verifications ?? []);
    } else {
      notes.push(`Verifications: ${getApiErrorMessage(verRes.reason)}`);
    }

    if (aprRes.status === "fulfilled") {
      setApprovals(aprRes.value.approvals ?? []);
    } else {
      notes.push(`Approvals: ${getApiErrorMessage(aprRes.reason)}`);
    }

    if (docRes.status === "fulfilled") {
      setDocuments(docRes.value.documents ?? []);
    } else {
      notes.push(`Documents: ${getApiErrorMessage(docRes.reason)}`);
    }

    setRestrictedNotes(notes);
    setLoading(false);
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadAnalytics();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadAnalytics]);

  const handleRefresh = () => {
    setLoading(true);
    void loadAnalytics();
  };

  const moduleBreakdown = useMemo(() => {
    const map: Record<
      string,
      { total: number; completed: number; verified: number; failed: number }
    > = {};
    const verMap: Record<string, VerificationRecord> = {};
    verifications.forEach((v) => {
      if (v.execution_id) verMap[v.execution_id] = v;
    });

    for (const ex of executions) {
      const mod = ex.module || "Unspecified";
      if (!map[mod]) {
        map[mod] = { total: 0, completed: 0, verified: 0, failed: 0 };
      }
      map[mod].total += 1;
      if (ex.status === "COMPLETED") map[mod].completed += 1;
      else if (["FAILED", "BLOCKED"].includes(String(ex.status).toUpperCase())) {
        map[mod].failed += 1;
      }
      if (verMap[ex.execution_id]?.verification_status === "VERIFIED") {
        map[mod].verified += 1;
      }
    }
    return Object.entries(map).sort((a, b) => b[1].total - a[1].total);
  }, [executions, verifications]);

  const handleExport = () => {
    const lines = ["module,total_executions,completed,verified,failed"];
    moduleBreakdown.forEach(([mod, s]) => {
      lines.push(`"${mod}",${s.total},${s.completed},${s.verified},${s.failed}`);
    });
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "nexora-live-analytics.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const verifiedRate =
    verifications.length > 0
      ? `${Math.round(
          (verifications.filter((v) => v.verification_status === "VERIFIED")
            .length /
            verifications.length) *
            100
        )}%`
      : "—";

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
            <div className="flex items-center gap-3.5">
              <button
                type="button"
                onClick={() => setMobileSidebarOpen(true)}
                className="lg:hidden flex h-9 w-9 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1]"
              >
                <Menu className="w-4 h-4" />
              </button>
              <div>
                <h1 className="text-xl sm:text-2xl font-bold text-[#F8FAFC] flex items-center gap-2">
                  <BarChart3 className="w-5 h-5 text-[#60A5FA]" />
                  <span>Live Analytics</span>
                </h1>
                <p className="text-xs sm:text-sm text-[#A9BBD1]">
                  Aggregated strictly from live FastAPI execution,
                  verification, approval, and document endpoints.
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2.5 ml-auto">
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
              <button
                type="button"
                onClick={handleExport}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-3.5 py-2 text-xs font-semibold text-[#F8FAFC] cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Export CSV</span>
              </button>
              <UserSessionMenu />
            </div>
          </div>
        </header>

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {restrictedNotes.length > 0 && (
            <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] p-4 text-xs text-[#A9BBD1] space-y-1">
              <div className="font-semibold text-[#F8FAFC]">
                Partial / Role-Scoped Visibility
              </div>
              {restrictedNotes.map((n) => (
                <p key={n}>{n}</p>
              ))}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">Total Executions</span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {executions.length}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">Verification Pass Rate</span>
              <p className="mt-2 text-2xl font-bold text-[#60A5FA]">
                {verifiedRate}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">Pending Approvals</span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {approvals.length}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">Accessible Documents</span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {documents.length}
              </p>
            </div>
          </div>

          <section className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden">
            <div className="px-5 py-4 border-b border-[#1E3A5F] text-base font-semibold text-[#F8FAFC]">
              Module Performance Breakdown
            </div>
            {moduleBreakdown.length === 0 ? (
              <div className="p-5 text-xs text-[#A9BBD1]">
                No execution telemetry recorded yet.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-[#1E3A5F] bg-[#0B1B32] font-mono text-[10px] uppercase text-[#A9BBD1]">
                      <th className="py-3 px-4">Module</th>
                      <th className="py-3 px-4">Total Runs</th>
                      <th className="py-3 px-4">Completed</th>
                      <th className="py-3 px-4">Independently Verified</th>
                      <th className="py-3 px-4">Failed / Blocked</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1E3A5F]/65">
                    {moduleBreakdown.map(([mod, s]) => (
                      <tr key={mod}>
                        <td className="py-3 px-4 font-semibold text-[#F8FAFC]">
                          {mod}
                        </td>
                        <td className="py-3 px-4 font-mono">{s.total}</td>
                        <td className="py-3 px-4 font-mono text-[#93C5FD]">
                          {s.completed}
                        </td>
                        <td className="py-3 px-4 font-mono text-[#60A5FA]">
                          {s.verified}
                        </td>
                        <td className="py-3 px-4 font-mono text-red-200">
                          {s.failed}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}

export function AnalyticsClient() {
  return (
    <AuthGuard>
      <AnalyticsContent />
    </AuthGuard>
  );
}
