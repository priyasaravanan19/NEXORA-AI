"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { AlertCircle, CheckCircle2, Info, PlusCircle, X } from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { useAuth } from "@/components/auth/AuthContext";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import { ApprovalsHeader } from "./ApprovalsHeader";
import { ApprovalStatsGrid } from "./ApprovalStatsGrid";
import { PendingApprovalsTable } from "./PendingApprovalsTable";
import { ApprovalDetailsPanel } from "./ApprovalDetailsPanel";
import { ApprovalHistorySection } from "./ApprovalHistorySection";
import { approvalsApi, getApiErrorMessage } from "@/lib/apiClient";
import { ApprovalHistoryEntry, ApprovalRequestRecord } from "@/lib/types";

function ApprovalsContent() {
  const { user, hasPermission } = useAuth();
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const [pendingList, setPendingList] = useState<ApprovalRequestRecord[]>([]);
  const [historyList, setHistoryList] = useState<ApprovalHistoryEntry[]>([]);
  const [selectedRequest, setSelectedRequest] =
    useState<ApprovalRequestRecord | null>(null);

  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<{
    kind: "info" | "success" | "error";
    text: string;
  } | null>(null);

  const [newCommand, setNewCommand] = useState("");
  const [creatingRequest, setCreatingRequest] = useState(false);

  const canApprove = hasPermission("approval:grant");

  const loadApprovalsData = useCallback(async () => {
    try {
      const [pendingRes, historyRes] = await Promise.all([
        approvalsApi.listPending(),
        approvalsApi.listHistory(),
      ]);
      const approvals = pendingRes.approvals ?? [];
      setPendingList(approvals);
      setHistoryList(historyRes.history ?? []);

      setSelectedRequest((prev) => {
        if (!prev) return approvals[0] ?? null;
        return (
          approvals.find((a) => a.approval_id === prev.approval_id) ??
          approvals[0] ??
          null
        );
      });
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Failed loading approvals from backend."),
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadApprovalsData();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadApprovalsData]);

  const handleRefresh = () => {
    setLoading(true);
    void loadApprovalsData();
  };

  const filteredPending = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return pendingList;
    return pendingList.filter(
      (item) =>
        (item.approval_id || "").toLowerCase().includes(q) ||
        (item.command || item.requested_action || "").toLowerCase().includes(q) ||
        (item.module || "").toLowerCase().includes(q) ||
        (item.user_id || "").toLowerCase().includes(q)
    );
  }, [pendingList, searchQuery]);

  const stats = useMemo(() => {
    const approvedCount = historyList.filter(
      (h) => String(h.new_status || "").toUpperCase() === "APPROVED"
    ).length;
    const rejectedCount = historyList.filter((h) =>
      ["REJECTED", "REQUEST_CHANGES", "EXPIRED"].includes(
        String(h.new_status || "").toUpperCase()
      )
    ).length;
    return {
      totalTracked: historyList.length,
      pendingCount: pendingList.length,
      approvedCount,
      rejectedOrReturnedCount: rejectedCount,
    };
  }, [historyList, pendingList.length]);

  const handleDecision = async (
    kind: "approve" | "reject" | "changes",
    approval: ApprovalRequestRecord,
    comments: string
  ) => {
    setSubmitting(true);
    setNotice(null);
    try {
      let res;
      if (kind === "approve") {
        res = await approvalsApi.approve(approval.approval_id, {
          comments: comments || undefined,
          command: approval.command,
        });
      } else if (kind === "reject") {
        res = await approvalsApi.reject(approval.approval_id, {
          comments: comments || undefined,
          command: approval.command,
        });
      } else {
        res = await approvalsApi.requestChanges(approval.approval_id, {
          comments,
          command: approval.command,
        });
      }

      setNotice({
        kind: "success",
        text:
          res.approval?.message ||
          `Approval ${approval.approval_id} updated (${res.approval?.approval_status}).`,
      });
      await loadApprovalsData();
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Approval decision failed."),
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCreateApprovalRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    const cmd = newCommand.trim();
    if (!cmd) return;
    setCreatingRequest(true);
    setNotice(null);
    try {
      const res = await approvalsApi.create({ command: cmd });
      setNewCommand("");
      setNotice({
        kind: "success",
        text: `Created approval ${res.approval?.approval_id || ""} (${
          res.approval?.approval_status || "PENDING"
        }). ${res.approval?.message || ""}`,
      });
      await loadApprovalsData();
    } catch (err) {
      setNotice({
        kind: "error",
        text: getApiErrorMessage(err, "Failed to create approval request."),
      });
    } finally {
      setCreatingRequest(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={(label) =>
          setNotice({
            kind: "info",
            text: `"${label}" settings are managed by backend policy configuration.`,
          })
        }
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <ApprovalsHeader
          searchQuery={searchQuery}
          onSearchChange={setSearchQuery}
          onRefresh={handleRefresh}
          refreshing={loading}
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
        />

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {notice && (
            <div
              role={notice.kind === "error" ? "alert" : "status"}
              className={`flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-xs ${
                notice.kind === "error"
                  ? "border-red-400/40 bg-red-950/35 text-red-200"
                  : notice.kind === "success"
                  ? "border-[#3B82F6]/50 bg-[#142B49] text-[#DBEAFE]"
                  : "border-[#3B82F6]/45 bg-[#142B49] text-[#F8FAFC]"
              }`}
            >
              <div className="flex items-start gap-2.5">
                {notice.kind === "error" ? (
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-300 mt-0.5" />
                ) : notice.kind === "success" ? (
                  <CheckCircle2 className="w-4 h-4 shrink-0 text-[#60A5FA] mt-0.5" />
                ) : (
                  <Info className="w-4 h-4 shrink-0 text-[#60A5FA] mt-0.5" />
                )}
                <span>{notice.text}</span>
              </div>
              <button
                type="button"
                onClick={() => setNotice(null)}
                className="shrink-0 opacity-80 hover:opacity-100 cursor-pointer"
                aria-label="Dismiss message"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          <ApprovalStatsGrid {...stats} />

          {/* Create Bound Approval Request Form */}
          <form
            onSubmit={handleCreateApprovalRequest}
            className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-col sm:flex-row sm:items-center gap-3"
          >
            <input
              type="text"
              value={newCommand}
              onChange={(e) => setNewCommand(e.target.value)}
              placeholder="Create bound approval request via command (e.g. Delete faculty FAC101, Delete student STU1025)..."
              aria-label="Command for new approval request"
              className="flex-1 rounded-xl border border-[#1E3A5F] bg-[#071426] px-3.5 py-2.5 text-xs text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none"
            />
            <button
              type="submit"
              disabled={creatingRequest || !newCommand.trim()}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] disabled:opacity-50 px-4 py-2.5 text-xs font-semibold text-[#F8FAFC] shrink-0 cursor-pointer"
            >
              <PlusCircle className="w-3.5 h-3.5" />
              <span>
                {creatingRequest ? "Evaluating..." : "Request Approval"}
              </span>
            </button>
          </form>

          {/* Split Pending Queue + Details */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
            <div className="xl:col-span-7">
              <PendingApprovalsTable
                approvals={filteredPending}
                selectedId={selectedRequest?.approval_id ?? null}
                currentUserId={user?.user_id || ""}
                loading={loading}
                onSelect={setSelectedRequest}
              />
            </div>

            <div className="xl:col-span-5">
              <ApprovalDetailsPanel
                request={selectedRequest}
                currentUserId={user?.user_id || ""}
                currentUserRole={user?.role || ""}
                canApprove={canApprove}
                submitting={submitting}
                onApprove={(apr, cmt) => void handleDecision("approve", apr, cmt)}
                onReject={(apr, cmt) => void handleDecision("reject", apr, cmt)}
                onRequestChanges={(apr, cmt) =>
                  void handleDecision("changes", apr, cmt)
                }
              />
            </div>
          </div>

          <ApprovalHistorySection entries={historyList} loading={loading} />
        </main>
      </div>
    </div>
  );
}

export function ApprovalsClient() {
  return (
    <AuthGuard requiredAnyPermissions={["approval:read", "approval:grant", "system:admin"]}>
      <ApprovalsContent />
    </AuthGuard>
  );
}
