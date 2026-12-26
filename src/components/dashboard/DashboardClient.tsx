"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Info,
  X,
  Users,
  GraduationCap,
  Award,
  ClipboardCheck,
  UserPlus,
  BookOpen,
  FlaskConical,
  FileText,
  AlertTriangle,
  ArrowRight,
} from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { useAuth } from "@/components/auth/AuthContext";
import { DashboardSidebar } from "./DashboardSidebar";
import { DashboardHeader } from "./DashboardHeader";
import { LiveStatCardItem, StatsGrid } from "./StatsGrid";
import { WorkflowActivityTable } from "./WorkflowActivityTable";
import { AgentStatusPanel } from "./AgentStatusPanel";
import { PendingApprovalsCard } from "./PendingApprovalsCard";
import {
  admissionsApi,
  agentsApi,
  approvalsApi,
  attendanceApi,
  documentsApi,
  examinationsApi,
  executionsApi,
  facultyApi,
  getApiErrorMessage,
  researchApi,
  scholarshipsApi,
  studentsApi,
  verificationsApi,
} from "@/lib/apiClient";
import {
  ApprovalRequestRecord,
  ExecutionRecord,
  VerificationRecord,
} from "@/lib/types";
import { NotificationItem } from "@/data/dashboardData";

interface ModuleMetricState {
  key: string;
  label: string;
  href: string;
  value: string;
  detail: string;
  restricted?: boolean;
  icon: React.ComponentType<{ className?: string }>;
}

function DashboardContent() {
  const { user } = useAuth();
  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [placeholderNotice, setPlaceholderNotice] = useState<string | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [moduleMetrics, setModuleMetrics] = useState<ModuleMetricState[]>([]);
  const [pendingApprovals, setPendingApprovals] = useState<
    ApprovalRequestRecord[]
  >([]);
  const [approvalsUnavailable, setApprovalsUnavailable] = useState<
    string | null
  >(null);
  const [executions, setExecutions] = useState<ExecutionRecord[]>([]);
  const [executionsUnavailable, setExecutionsUnavailable] = useState<
    string | null
  >(null);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [verificationsUnavailable, setVerificationsUnavailable] = useState<
    string | null
  >(null);
  const [coreAgents, setCoreAgents] = useState<string[]>([]);
  const [domainAgents, setDomainAgents] = useState<string[]>([]);
  const [agentsUnavailable, setAgentsUnavailable] = useState<string | null>(
    null
  );

  const loadDashboard = useCallback(async () => {
    const settled = await Promise.allSettled([
      studentsApi.list(),
      facultyApi.list(),
      scholarshipsApi.list(),
      scholarshipsApi.listApplications(),
      attendanceApi.summary(),
      admissionsApi.list(),
      examinationsApi.list(),
      researchApi.list(),
      documentsApi.list(),
      approvalsApi.listPending(),
      executionsApi.list(),
      verificationsApi.list(),
      agentsApi.list(),
    ]);

    const [
      studentsRes,
      facultyRes,
      scholarshipsRes,
      schAppsRes,
      attendanceRes,
      admissionsRes,
      examsRes,
      researchRes,
      docsRes,
      pendingAprRes,
      execRes,
      verRes,
      agentsRes,
    ] = settled;

    const formatMetric = <T,>(
      res: PromiseSettledResult<T>,
      label: string,
      key: string,
      href: string,
      icon: React.ComponentType<{ className?: string }>,
      extract: (data: T) => { value: string; detail: string }
    ): ModuleMetricState => {
      if (res.status === "fulfilled") {
        const parsed = extract(res.value);
        return { key, label, href, icon, ...parsed };
      }
      const reasonMsg = getApiErrorMessage(res.reason, "Unavailable");
      return {
        key,
        label,
        href,
        icon,
        value: "Restricted",
        detail: reasonMsg,
        restricted: true,
      };
    };

    const nextModules: ModuleMetricState[] = [
      formatMetric(
        studentsRes,
        "Student Management",
        "students",
        "/modules?tab=students",
        GraduationCap,
        (d) => ({
          value: String(d.total ?? d.students?.length ?? 0),
          detail: "Registered student profiles in Atlas",
        })
      ),
      formatMetric(
        facultyRes,
        "Faculty Management",
        "faculty",
        "/modules?tab=faculty",
        Users,
        (d) => ({
          value: String(d.count ?? d.faculty?.length ?? 0),
          detail: "Faculty directory records",
        })
      ),
      formatMetric(
        scholarshipsRes,
        "Scholarship Management",
        "scholarships",
        "/modules?tab=scholarships",
        Award,
        (d) => {
          const appsCount =
            schAppsRes.status === "fulfilled"
              ? schAppsRes.value.applications?.length ?? 0
              : null;
          return {
            value: String(d.total ?? d.scholarships?.length ?? 0),
            detail:
              appsCount !== null
                ? `${appsCount} scholarship applications tracked`
                : "Active & archived programs",
          };
        }
      ),
      formatMetric(
        attendanceRes,
        "Attendance Management",
        "attendance",
        "/modules?tab=attendance",
        ClipboardCheck,
        (d) => ({
          value: `${d.average_attendance_percentage ?? 0}%`,
          detail: `${d.total_students ?? 0} tracked · ${
            d.low_attendance_count ?? 0
          } below ${d.threshold ?? 75}%`,
        })
      ),
      formatMetric(
        admissionsRes,
        "Admission Management",
        "admissions",
        "/modules?tab=admissions",
        UserPlus,
        (d) => {
          const pending = (d.applications ?? []).filter((a) =>
            ["SUBMITTED", "UNDER_REVIEW", "PENDING"].includes(
              String(a.status || "").toUpperCase()
            )
          ).length;
          return {
            value: String(d.total ?? d.applications?.length ?? 0),
            detail: `${pending} pending admission review`,
          };
        }
      ),
      formatMetric(
        examsRes,
        "Examination Management",
        "examinations",
        "/modules?tab=examinations",
        BookOpen,
        (d) => {
          const publishedCount = (d.examinations ?? []).filter(
            (e) => e.published || e.status === "PUBLISHED"
          ).length;
          return {
            value: String(
              d.total ?? d.count ?? d.examinations?.length ?? 0
            ),
            detail: `${publishedCount} published exam schedules`,
          };
        }
      ),
      formatMetric(
        researchRes,
        "Research Management",
        "research",
        "/modules?tab=research",
        FlaskConical,
        (d) => ({
          value: String(d.count ?? d.projects?.length ?? 0),
          detail: "Research projects in registry",
        })
      ),
      formatMetric(
        docsRes,
        "Document Intelligence",
        "documents",
        "/documents",
        FileText,
        (d) => {
          const needsRev = (d.documents ?? []).filter(
            (doc) =>
              doc.human_review_required ||
              doc.validation_status === "NEEDS_REVIEW"
          ).length;
          return {
            value: String(d.count ?? d.documents?.length ?? 0),
            detail: `${needsRev} needing human review`,
          };
        }
      ),
    ];

    setModuleMetrics(nextModules);

    if (pendingAprRes.status === "fulfilled") {
      setPendingApprovals(pendingAprRes.value.approvals ?? []);
      setApprovalsUnavailable(null);
    } else {
      setPendingApprovals([]);
      setApprovalsUnavailable(
        getApiErrorMessage(pendingAprRes.reason, "Pending approvals unavailable.")
      );
    }

    if (execRes.status === "fulfilled") {
      setExecutions(execRes.value.executions ?? []);
      setExecutionsUnavailable(null);
    } else {
      setExecutions([]);
      setExecutionsUnavailable(
        getApiErrorMessage(execRes.reason, "Execution log unavailable.")
      );
    }

    if (verRes.status === "fulfilled") {
      setVerifications(verRes.value.verifications ?? []);
      setVerificationsUnavailable(null);
    } else {
      setVerifications([]);
      setVerificationsUnavailable(
        getApiErrorMessage(verRes.reason, "Verification records unavailable.")
      );
    }

    if (agentsRes.status === "fulfilled") {
      setCoreAgents(agentsRes.value.core_agents ?? []);
      setDomainAgents(agentsRes.value.domain_agents ?? []);
      setAgentsUnavailable(null);
    } else {
      setAgentsUnavailable(
        getApiErrorMessage(agentsRes.reason, "Agent registry unavailable.")
      );
    }

    setLoading(false);
  }, []);

  useEffect(() => {
    const t = window.setTimeout(() => {
      void loadDashboard();
    }, 0);
    return () => window.clearTimeout(t);
  }, [loadDashboard]);

  const handleRefreshDashboard = () => {
    setLoading(true);
    setLoadError(null);
    void loadDashboard();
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

  const summaryStats: LiveStatCardItem[] = useMemo(() => {
    const verifiedCount = verifications.filter(
      (v) => v.verification_status === "VERIFIED"
    ).length;

    return [
      {
        id: "executions",
        label: "Recorded Executions",
        value: executionsUnavailable
          ? "Restricted"
          : String(executions.length),
        supportingLabel:
          executionsUnavailable || "Audited executions visible to role",
        iconKey: "total",
      },
      {
        id: "verifications",
        label: "Verified Outcomes",
        value: verificationsUnavailable
          ? "Restricted"
          : `${verifiedCount}/${verifications.length}`,
        supportingLabel:
          verificationsUnavailable ||
          "Independent MongoDB & audit checks passed",
        iconKey: "completed",
      },
      {
        id: "pending-approvals",
        label: "Pending Approvals",
        value: approvalsUnavailable
          ? "Restricted"
          : String(pendingApprovals.length),
        supportingLabel:
          approvalsUnavailable || "Awaiting human separation-of-duties decision",
        iconKey: "approvals",
      },
      {
        id: "agents-online",
        label: "Registered Agents",
        value: agentsUnavailable
          ? "Unavailable"
          : String(coreAgents.length + domainAgents.length),
        supportingLabel:
          agentsUnavailable ||
          `${coreAgents.length} core + ${domainAgents.length} domain agents`,
        iconKey: "active",
      },
    ];
  }, [
    agentsUnavailable,
    approvalsUnavailable,
    coreAgents.length,
    domainAgents.length,
    executions.length,
    executionsUnavailable,
    pendingApprovals.length,
    verifications,
    verificationsUnavailable,
  ]);

  const headerNotifications: NotificationItem[] = useMemo(() => {
    const items: NotificationItem[] = [];
    for (const apr of pendingApprovals.slice(0, 3)) {
      items.push({
        id: `apr-${apr.approval_id}`,
        title: `Approval pending (${apr.module || "General"}): ${
          apr.command || apr.requested_action || apr.action_type
        }`,
        time:
          apr.created_at || apr.requested_at
            ? new Date(
                (apr.created_at || apr.requested_at) as string
              ).toLocaleString()
            : apr.risk_level,
      });
    }
    for (const ver of verifications
      .filter((v) => v.verification_status !== "VERIFIED")
      .slice(0, 2)) {
      items.push({
        id: `ver-${ver.verification_id}`,
        title: `Verification ${ver.verification_status} (${ver.execution_id}): ${
          ver.failure_reason || ver.module || "Check discrepancies"
        }`,
        time: ver.verified_at
          ? new Date(ver.verified_at).toLocaleString()
          : "Verification Agent",
      });
    }
    return items;
  }, [pendingApprovals, verifications]);

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={(label) =>
          setPlaceholderNotice(
            `"${label}" settings remain managed through backend policies in this release.`
          )
        }
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <DashboardHeader
          onOpenMobileSidebar={() => setMobileSidebarOpen(true)}
          notifications={headerNotifications}
          onRefresh={handleRefreshDashboard}
          refreshing={loading}
        />

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-6">
          {placeholderNotice && (
            <div
              role="status"
              className="flex items-center justify-between gap-3 rounded-xl border border-[#3B82F6]/45 bg-[#142B49] px-4 py-2.5 text-xs text-[#F8FAFC]"
            >
              <div className="flex items-center gap-2.5 min-w-0">
                <Info className="w-4 h-4 shrink-0 text-[#60A5FA]" />
                <span className="truncate">{placeholderNotice}</span>
              </div>
              <button
                type="button"
                onClick={() => setPlaceholderNotice(null)}
                className="shrink-0 text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
                aria-label="Dismiss notice"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {loadError && (
            <div
              role="alert"
              className="flex items-center gap-2.5 rounded-xl border border-red-400/40 bg-red-950/35 px-4 py-3 text-xs text-red-200"
            >
              <AlertTriangle className="w-4 h-4 shrink-0 text-red-300" />
              <span>{loadError}</span>
            </div>
          )}

          {/* Signed-in Principal Context */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] px-4 py-3 text-xs">
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="font-mono text-[#60A5FA] uppercase">
                ACTIVE SESSION
              </span>
              <span className="text-[#F8FAFC] font-medium">
                {user?.name || user?.user_id}
              </span>
              <span className="rounded-full border border-[#3B82F6]/45 bg-[#142B49] px-2 py-0.5 font-mono text-[10px] text-[#93C5FD]">
                {user?.role}
              </span>
            </div>
            <div className="flex items-center gap-3">
              <Link
                href="/command-center"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD]"
              >
                <span>Open Command Center</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>

          {/* 4 Operational KPI Cards */}
          <StatsGrid stats={summaryStats} />

          {/* Live 8-Module College Administration Statistics */}
          <section aria-label="Eight Domain Module Statistics" className="space-y-3">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-semibold text-[#F8FAFC]">
                  College Administration Modules (Live Atlas Data)
                </h2>
                <p className="text-xs text-[#A9BBD1]">
                  Live metrics across all 8 NEXORA AI domain modules scoped by
                  your backend permissions.
                </p>
              </div>
              <Link
                href="/modules"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-[#60A5FA] hover:text-[#93C5FD]"
              >
                <span>Manage Modules</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              {moduleMetrics.map((mod) => {
                const Icon = mod.icon;
                return (
                  <Link
                    key={mod.key}
                    href={mod.href}
                    className="group rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 transition-all hover:-translate-y-0.5 hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-[#A9BBD1] group-hover:text-[#F8FAFC] transition-colors">
                        {mod.label}
                      </span>
                      <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA]">
                        <Icon className="w-4 h-4" />
                      </span>
                    </div>
                    <p
                      className={`mt-2.5 font-bold tracking-tight ${
                        mod.restricted
                          ? "text-sm text-[#93C5FD]"
                          : "text-2xl text-[#F8FAFC]"
                      }`}
                    >
                      {loading ? "..." : mod.value}
                    </p>
                    <p className="mt-1 text-[11px] text-[#A9BBD1] line-clamp-2">
                      {loading ? "Querying backend..." : mod.detail}
                    </p>
                  </Link>
                );
              })}
            </div>
          </section>

          {/* Bottom Split: Executions+Verification + Agents & Approvals */}
          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
            <div className="xl:col-span-7">
              <WorkflowActivityTable
                executions={executions}
                verificationsByExecId={verificationsByExecId}
                unavailableReason={executionsUnavailable}
                loading={loading}
              />
            </div>

            <div className="xl:col-span-5 space-y-5">
              <PendingApprovalsCard
                pendingCount={
                  approvalsUnavailable ? null : pendingApprovals.length
                }
                recentApprovals={pendingApprovals}
                unavailableReason={approvalsUnavailable}
              />
              <AgentStatusPanel
                coreAgents={coreAgents}
                domainAgents={domainAgents}
                unavailableReason={agentsUnavailable}
              />
            </div>
          </div>
        </main>
      </div>
    </div>
  );
}

export function DashboardClient() {
  return (
    <AuthGuard>
      <DashboardContent />
    </AuthGuard>
  );
}
