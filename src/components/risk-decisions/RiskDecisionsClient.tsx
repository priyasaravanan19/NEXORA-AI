"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Menu, RefreshCw, ShieldAlert, Play } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import {
  approvalsApi,
  executionsApi,
  getApiErrorMessage,
  orchestratorApi,
} from "@/lib/apiClient";
import { ApprovalRequestRecord, ExecutionRecord } from "@/lib/types";

function RiskDecisionsContent() {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [approvals, setApprovals] = useState<ApprovalRequestRecord[]>([]);
  const [executions, setExecutions] = useState<ExecutionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [probeCommand, setProbeCommand] = useState(
    "Delete student STU1025 permanently"
  );
  const [probeResult, setProbeResult] = useState<Record<
    string,
    unknown
  > | null>(null);
  const [probing, setProbing] = useState(false);

  const loadRiskTelemetry = useCallback(async () => {
    const [aprRes, execRes] = await Promise.allSettled([
      approvalsApi.listPending(),
      executionsApi.list(),
    ]);
    if (aprRes.status === "fulfilled") {
      setApprovals(aprRes.value.approvals ?? []);
    }
    if (execRes.status === "fulfilled") {
      setExecutions(execRes.value.executions ?? []);
    }
    if (aprRes.status === "rejected" && execRes.status === "rejected") {
      setErrorMsg(getApiErrorMessage(aprRes.reason));
    } else {
      setErrorMsg(null);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadRiskTelemetry();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadRiskTelemetry]);

  const handleRefresh = () => {
    setLoading(true);
    setErrorMsg(null);
    void loadRiskTelemetry();
  };

  const riskBreakdown = useMemo(() => {
    const counts: Record<string, number> = {
      LOW: 0,
      MEDIUM: 0,
      HIGH: 0,
      CRITICAL: 0,
    };
    for (const item of [...approvals, ...executions]) {
      const lvl = String(item.risk_level || "LOW").toUpperCase();
      if (lvl in counts) counts[lvl] += 1;
    }
    return counts;
  }, [approvals, executions]);

  const handleAssessCommand = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!probeCommand.trim()) return;
    setProbing(true);
    setErrorMsg(null);
    try {
      const res = await orchestratorApi.assessCommand(probeCommand.trim());
      setProbeResult(res);
    } catch (err) {
      setErrorMsg(getApiErrorMessage(err));
    } finally {
      setProbing(false);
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
                  <ShieldAlert className="w-5 h-5 text-[#60A5FA]" />
                  <span>Risk & Decisions</span>
                </h1>
                <p className="text-xs sm:text-sm text-[#A9BBD1]">
                  Live Risk Assessment & Decision Agent evaluator
                  (/api/agents/assess-command) plus observed risk distribution.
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
              <UserSessionMenu />
            </div>
          </div>
        </header>

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {errorMsg && (
            <div className="rounded-xl border border-amber-400/40 bg-amber-950/25 px-4 py-3 text-xs text-amber-200">
              {errorMsg}
            </div>
          )}

          {/* Observed Risk Counts */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {Object.entries(riskBreakdown).map(([level, count]) => (
              <div
                key={level}
                className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5"
              >
                <span className="font-mono text-xs text-[#60A5FA]">
                  {level} RISK
                </span>
                <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                  {count}
                </p>
                <p className="mt-1 text-[11px] text-[#A9BBD1]">
                  Observed across live approvals & executions
                </p>
              </div>
            ))}
          </div>

          {/* Interactive Risk & Decision Simulator */}
          <section className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-4">
            <div>
              <h2 className="text-base font-semibold text-[#F8FAFC]">
                Evaluate Risk & Decision Policy (Non-Mutating)
              </h2>
              <p className="text-xs text-[#A9BBD1] mt-0.5">
                Tests NLU, Capability, Planning, Risk Assessment, and Decision
                Agent proofs against your authenticated session.
              </p>
            </div>

            <form
              onSubmit={handleAssessCommand}
              className="flex flex-col sm:flex-row gap-2.5"
            >
              <input
                type="text"
                value={probeCommand}
                onChange={(e) => setProbeCommand(e.target.value)}
                placeholder="Enter command to assess risk level..."
                className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3.5 py-2.5 text-xs text-[#F8FAFC]"
              />
              <button
                type="submit"
                disabled={probing}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2.5 text-xs font-semibold text-[#F8FAFC] cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                <span>{probing ? "Assessing..." : "Assess Risk & Decision"}</span>
              </button>
            </form>

            {probeResult && (
              <pre className="max-h-96 overflow-auto rounded-xl border border-[#1E3A5F] bg-[#071426] p-4 font-mono text-[11px] text-[#DBEAFE]">
                {JSON.stringify(probeResult, null, 2)}
              </pre>
            )}
          </section>
        </main>
      </div>
    </div>
  );
}

export function RiskDecisionsClient() {
  return (
    <AuthGuard>
      <RiskDecisionsContent />
    </AuthGuard>
  );
}
