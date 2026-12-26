"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Cpu, Database, Menu, RefreshCw, ShieldCheck } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import {
  agentsApi,
  executionsApi,
  getApiErrorMessage,
} from "@/lib/apiClient";
import { AgentsListResponse, ExecutionRecord } from "@/lib/types";

function AgentsContent() {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [agentsData, setAgentsData] = useState<AgentsListResponse | null>(null);
  const [healthData, setHealthData] = useState<Record<string, unknown> | null>(
    null
  );
  const [executions, setExecutions] = useState<ExecutionRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const loadAgents = useCallback(async () => {
    const [agRes, hlRes, exRes] = await Promise.allSettled([
      agentsApi.list(),
      agentsApi.health(true),
      executionsApi.list(),
    ]);

    if (agRes.status === "fulfilled") {
      setErrorMsg(null);
      setAgentsData(agRes.value);
    } else {
      setErrorMsg(getApiErrorMessage(agRes.reason));
    }

    if (hlRes.status === "fulfilled") {
      setHealthData(hlRes.value);
    }

    if (exRes.status === "fulfilled") {
      setExecutions(exRes.value.executions ?? []);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadAgents();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadAgents]);

  const handleRefresh = () => {
    setLoading(true);
    setErrorMsg(null);
    void loadAgents();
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
                  <Cpu className="w-5 h-5 text-[#60A5FA]" />
                  <span>AI Agents Registry</span>
                </h1>
                <p className="text-xs sm:text-sm text-[#A9BBD1]">
                  Live backend architecture reported by /api/agents and
                  /api/health.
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
                <span>Refresh</span>
              </button>
              <UserSessionMenu />
            </div>
          </div>
        </header>

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {errorMsg && (
            <div className="rounded-xl border border-red-400/40 bg-red-950/35 px-4 py-3 text-xs text-red-200">
              {errorMsg}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">Total Registered</span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {agentsData?.total_agents ?? "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">Core Orchestration</span>
              <p className="mt-2 text-2xl font-bold text-[#60A5FA]">
                {agentsData?.total_core_agents ?? "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1]">College Domain</span>
              <p className="mt-2 text-2xl font-bold text-[#F8FAFC]">
                {agentsData?.total_domain_agents ?? "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5">
              <span className="text-xs text-[#A9BBD1] flex items-center gap-1.5">
                <Database className="w-3.5 h-3.5 text-[#60A5FA]" />
                MongoDB Atlas Status
              </span>
              <p className="mt-2 text-lg font-bold text-[#F8FAFC]">
                {healthData
                  ? healthData.database_connected
                    ? "Connected (Healthy)"
                    : String(healthData.status || "Degraded")
                  : "—"}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <section className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3">
              <h2 className="text-base font-semibold text-[#F8FAFC] flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-[#60A5FA]" />
                <span>Core Agents ({agentsData?.core_agents.length ?? 0})</span>
              </h2>
              <div className="space-y-2">
                {(agentsData?.core_agents ?? []).map((agent, idx) => (
                  <div
                    key={agent}
                    className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2.5 flex items-center justify-between text-xs"
                  >
                    <span className="font-medium text-[#F8FAFC]">
                      {idx + 1}. {agent}
                    </span>
                    <span className="rounded-full border border-[#3B82F6]/45 bg-[#142B49] px-2.5 py-0.5 font-mono text-[10px] text-[#93C5FD]">
                      ACTIVE
                    </span>
                  </div>
                ))}
              </div>
            </section>

            <section className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5 space-y-3">
              <h2 className="text-base font-semibold text-[#F8FAFC]">
                Domain Agents ({agentsData?.domain_agents.length ?? 0})
              </h2>
              <div className="space-y-2">
                {(agentsData?.domain_agents ?? []).map((agent) => {
                  const moduleKey = agent.replace(/ Agent$/, "");
                  const count = executions.filter(
                    (e) => e.module === moduleKey
                  ).length;
                  return (
                    <div
                      key={agent}
                      className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2.5 flex items-center justify-between text-xs"
                    >
                      <span className="font-medium text-[#F8FAFC]">
                        {agent}
                      </span>
                      <span className="font-mono text-[11px] text-[#60A5FA]">
                        {count} recorded runs
                      </span>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>
        </main>
      </div>
    </div>
  );
}

export function AgentsClient() {
  return (
    <AuthGuard>
      <AgentsContent />
    </AuthGuard>
  );
}
