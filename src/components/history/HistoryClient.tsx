"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, Info, X } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import { HistoryHeader } from "./HistoryHeader";
import { HistoryStatsGrid } from "./HistoryStatsGrid";
import { ExecutionHistoryTable } from "./ExecutionHistoryTable";
import { ExecutionDetailsPanel } from "./ExecutionDetailsPanel";
import {
  executionsApi,
  getApiErrorMessage,
  verificationsApi,
} from "@/lib/apiClient";
import { ExecutionRecord, VerificationRecord } from "@/lib/types";

function csvCell(val: string | number | boolean | null | undefined): string {
  return `"${String(val ?? "").replaceAll('"', '""')}"`;
}

function HistoryContent() {
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [moduleFilter, setModuleFilter] = useState("ALL");

  const [executions, setExecutions] = useState<ExecutionRecord[]>([]);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [selectedExec, setSelectedExec] = useState<ExecutionRecord | null>(
    null
  );
  const [selectedVer, setSelectedVer] = useState<VerificationRecord | null>(
    null
  );
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const loadHistory = useCallback(async () => {
    const [execRes, verRes] = await Promise.allSettled([
      executionsApi.list(),
      verificationsApi.list(),
    ]);

    if (execRes.status === "fulfilled") {
      setErrorMsg(null);
      const sorted = [...(execRes.value.executions ?? [])].sort((a, b) =>
        String(b.executed_at || b.created_at || "").localeCompare(
          String(a.executed_at || a.created_at || "")
        )
      );
      setExecutions(sorted);
      setSelectedExec((prev) =>
        prev
          ? sorted.find((e) => e.execution_id === prev.execution_id) ??
            sorted[0] ??
            null
          : sorted[0] ?? null
      );
    } else {
      setErrorMsg(
        getApiErrorMessage(execRes.reason, "Failed loading execution history.")
      );
    }

    if (verRes.status === "fulfilled") {
      setVerifications(verRes.value.verifications ?? []);
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadHistory();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadHistory]);

  const handleRefresh = () => {
    setLoading(true);
    setErrorMsg(null);
    void loadHistory();
  };

  const verificationsByExecId = useMemo(() => {
    const map: Record<string, VerificationRecord> = {};
    for (const v of verifications) {
      if (v.execution_id) {
        map[v.execution_id] = v;
      }
    }
    return map;
  }, [verifications]);

  const inspectExecutionDetails = useCallback(
    async (exec: ExecutionRecord) => {
      setSelectedExec(exec);
      setDetailLoading(true);
      setDetailError(null);
      setSelectedVer(verificationsByExecId[exec.execution_id] ?? null);

      const [execDetailRes, verDetailRes] = await Promise.allSettled([
        executionsApi.getById(exec.execution_id),
        verificationsApi.getByExecutionId(exec.execution_id),
      ]);

      if (
        execDetailRes.status === "fulfilled" &&
        execDetailRes.value.execution
      ) {
        setSelectedExec(execDetailRes.value.execution);
      }

      if (
        verDetailRes.status === "fulfilled" &&
        verDetailRes.value.verification
      ) {
        setSelectedVer(verDetailRes.value.verification);
      } else if (verDetailRes.status === "rejected") {
        setDetailError(
          getApiErrorMessage(
            verDetailRes.reason,
            "Verification record could not be fetched for this execution."
          )
        );
      }

      setDetailLoading(false);
    },
    [verificationsByExecId]
  );

  const effectiveVerification =
    selectedVer ??
    (selectedExec ? verificationsByExecId[selectedExec.execution_id] ?? null : null);

  const moduleOptions = useMemo(() => {
    const set = new Set<string>();
    executions.forEach((e) => {
      if (e.module) set.add(e.module);
    });
    return Array.from(set).sort();
  }, [executions]);

  const filteredExecutions = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return executions.filter((exec) => {
      const ver = verificationsByExecId[exec.execution_id];
      const verStatus = String(
        ver?.verification_status || "UNVERIFIED"
      ).toUpperCase();

      const matchesSearch =
        !q ||
        exec.execution_id.toLowerCase().includes(q) ||
        (exec.command || "").toLowerCase().includes(q) ||
        (exec.module || "").toLowerCase().includes(q) ||
        (ver?.verification_id || "").toLowerCase().includes(q);

      const matchesStatus =
        statusFilter === "ALL" || verStatus === statusFilter;

      const matchesModule =
        moduleFilter === "ALL" || exec.module === moduleFilter;

      return matchesSearch && matchesStatus && matchesModule;
    });
  }, [executions, moduleFilter, searchQuery, statusFilter, verificationsByExecId]);

  const stats = useMemo(() => {
    const verifiedCount = verifications.filter(
      (v) => v.verification_status === "VERIFIED"
    ).length;
    const needsReviewOrPartialCount = verifications.filter((v) =>
      ["NEEDS_REVIEW", "PARTIALLY_VERIFIED"].includes(
        String(v.verification_status || "").toUpperCase()
      )
    ).length;
    const failedCount = verifications.filter(
      (v) => v.verification_status === "FAILED"
    ).length;
    return {
      totalExecutions: executions.length,
      verifiedCount,
      needsReviewOrPartialCount,
      failedCount,
    };
  }, [executions.length, verifications]);

  const handleExportCsv = () => {
    const header = [
      "execution_id",
      "module",
      "action_type",
      "command",
      "execution_status",
      "audit_status",
      "verification_id",
      "verification_status",
      "database_verified",
      "audit_verified",
      "executed_at",
    ]
      .map(csvCell)
      .join(",");

    const rows = filteredExecutions.map((e) => {
      const v = verificationsByExecId[e.execution_id];
      return [
        e.execution_id,
        e.module,
        e.action_type,
        e.command,
        e.status,
        e.audit_status,
        v?.verification_id,
        v?.verification_status,
        v?.database_verified,
        v?.audit_verified,
        e.executed_at,
      ]
        .map(csvCell)
        .join(",");
    });

    const blob = new Blob([[header, ...rows].join("\n")], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "nexora-executions-verifications.csv";
    a.click();
    URL.revokeObjectURL(url);
    setNotice(
      `Exported ${filteredExecutions.length} execution & verification records.`
    );
  };

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={(label) =>
          setNotice(
            `"${label}" settings remain managed by backend policy configuration.`
          )
        }
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <HistoryHeader
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onRefresh={handleRefresh}
          refreshing={loading}
          onExportCsv={handleExportCsv}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
        />

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {notice && (
            <div
              role="status"
              className="flex items-center justify-between gap-3 rounded-xl border border-[#3B82F6]/45 bg-[#142B49] px-4 py-2.5 text-xs text-[#F8FAFC]"
            >
              <div className="flex items-center gap-2.5">
                <Info className="w-4 h-4 shrink-0 text-[#60A5FA]" />
                <span>{notice}</span>
              </div>
              <button
                type="button"
                onClick={() => setNotice(null)}
                className="cursor-pointer text-[#A9BBD1] hover:text-[#F8FAFC]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              className="flex items-center gap-2.5 rounded-xl border border-red-400/40 bg-red-950/35 px-4 py-3 text-xs text-red-200"
            >
              <AlertCircle className="w-4 h-4 shrink-0 text-red-300" />
              <span>{errorMsg}</span>
            </div>
          )}

          <HistoryStatsGrid {...stats} />

          {/* Filter Bar */}
          <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-wrap items-center gap-3">
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              aria-label="Filter by verification status"
              className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2 text-xs text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
            >
              <option value="ALL">All Verification Statuses</option>
              <option value="VERIFIED">VERIFIED</option>
              <option value="PARTIALLY_VERIFIED">PARTIALLY_VERIFIED</option>
              <option value="NEEDS_REVIEW">NEEDS_REVIEW</option>
              <option value="FAILED">FAILED</option>
              <option value="UNVERIFIED">UNVERIFIED</option>
            </select>

            <select
              value={moduleFilter}
              onChange={(e) => setModuleFilter(e.target.value)}
              aria-label="Filter by domain module"
              className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2 text-xs text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
            >
              <option value="ALL">All Domain Modules</option>
              {moduleOptions.map((mod) => (
                <option key={mod} value={mod}>
                  {mod}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
            <div className="xl:col-span-7">
              <ExecutionHistoryTable
                executions={filteredExecutions}
                verificationsByExecId={verificationsByExecId}
                selectedExecutionId={selectedExec?.execution_id ?? null}
                loading={loading}
                onSelect={(exec) => void inspectExecutionDetails(exec)}
              />
            </div>

            <div className="xl:col-span-5">
              <ExecutionDetailsPanel
                execution={selectedExec}
                verification={effectiveVerification}
                detailLoading={detailLoading}
                detailError={detailError}
              />
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}

export function HistoryClient() {
  return (
    <AuthGuard>
      <HistoryContent />
    </AuthGuard>
  );
}
