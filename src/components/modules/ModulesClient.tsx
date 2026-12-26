"use client";

import React, { useCallback, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  Award,
  BookOpen,
  CheckCircle2,
  ClipboardCheck,
  FileText,
  FlaskConical,
  GraduationCap,
  Info,
  Layers,
  Menu,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { AuthGuard } from "@/components/auth/AuthGuard";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";
import { DashboardSidebar } from "@/components/dashboard/DashboardSidebar";
import { ApprovalActionModal } from "./ApprovalActionModal";
import {
  AdmissionModulePanel,
  AttendanceModulePanel,
  ScholarshipModulePanel,
  StudentModulePanel,
} from "./ModulePanelsPrimary";
import {
  DocumentOverviewPanel,
  ExaminationModulePanel,
  FacultyModulePanel,
  ResearchModulePanel,
} from "./ModulePanelsSecondary";
import { ModuleNotice, PendingApprovalTarget } from "./shared";

type ModuleTabKey =
  | "students"
  | "scholarships"
  | "attendance"
  | "admissions"
  | "examinations"
  | "faculty"
  | "research"
  | "documents";

const MODULE_TABS: Array<{
  key: ModuleTabKey;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  { key: "students", label: "Student Management", icon: GraduationCap },
  { key: "scholarships", label: "Scholarship Management", icon: Award },
  { key: "attendance", label: "Attendance Management", icon: ClipboardCheck },
  { key: "admissions", label: "Admission Management", icon: UserPlus },
  { key: "examinations", label: "Examination Management", icon: BookOpen },
  { key: "faculty", label: "Faculty Management", icon: Users },
  { key: "research", label: "Research Management", icon: FlaskConical },
  { key: "documents", label: "Document Management", icon: FileText },
];

function ModulesContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const paramTab = searchParams.get("tab") as ModuleTabKey | null;

  const [selectedTab, setSelectedTab] = useState<ModuleTabKey>("students");
  const activeTab: ModuleTabKey =
    paramTab && MODULE_TABS.some((t) => t.key === paramTab)
      ? paramTab
      : selectedTab;

  const [mobileSidebarOpen, setMobileSidebarOpen] = useState(false);
  const [notice, setNotice] = useState<ModuleNotice | null>(null);
  const [approvalTarget, setApprovalTarget] =
    useState<PendingApprovalTarget | null>(null);

  const handleNotice = useCallback((next: ModuleNotice) => {
    setNotice(next);
  }, []);

  return (
    <div className="min-h-screen bg-[#071426] text-[#F8FAFC]">
      <DashboardSidebar
        mobileOpen={mobileSidebarOpen}
        onCloseMobile={() => setMobileSidebarOpen(false)}
        onPlaceholderClick={(label) =>
          setNotice({
            kind: "info",
            text: `"${label}" settings remain managed by backend policy.`,
          })
        }
      />

      <div className="lg:pl-64 flex min-h-screen flex-col">
        <header className="sticky top-0 z-30 border-b border-[#1E3A5F]/85 bg-[#071426]/90 backdrop-blur-xl">
          <div className="px-5 sm:px-7 py-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3.5 min-w-0">
              <button
                type="button"
                onClick={() => setMobileSidebarOpen(true)}
                className="lg:hidden flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
                aria-label="Open navigation sidebar"
              >
                <Menu className="w-4 h-4" />
              </button>

              <div className="min-w-0">
                <div className="flex items-center gap-2.5 flex-wrap">
                  <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#F8FAFC]">
                    Domain Modules Workspace
                  </h1>
                  <span className="inline-flex items-center gap-1 rounded-md border border-[#1E3A5F] bg-[#102440] px-2 py-0.5 font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
                    <Layers className="w-3 h-3" />
                    All 8 College Administration Agents
                  </span>
                </div>
                <p className="mt-0.5 text-xs sm:text-sm text-[#A9BBD1] truncate">
                  Authenticated CRUD, search, eligibility checks, status
                  transitions, and approval-gated operations.
                </p>
              </div>
            </div>

            <UserSessionMenu />
          </div>
        </header>

        <main className="flex-1 px-5 sm:px-7 py-5 space-y-5">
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
                className="cursor-pointer opacity-80 hover:opacity-100"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* Module Selector Tabs */}
          <div
            className="flex flex-wrap gap-2 rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-2.5"
            role="tablist"
            aria-label="College domain modules"
          >
            {MODULE_TABS.map((tab) => {
              const Icon = tab.icon;
              const isActive = activeTab === tab.key;
              return (
                <button
                  key={tab.key}
                  type="button"
                  role="tab"
                  aria-selected={isActive}
                  onClick={() => {
                    setSelectedTab(tab.key);
                    setNotice(null);
                    router.replace(`/modules?tab=${tab.key}`);
                  }}
                  className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-medium transition-all cursor-pointer ${
                    isActive
                      ? "bg-[#142B49] border border-[#3B82F6]/60 text-[#F8FAFC] shadow-[0_0_16px_rgba(59,130,246,0.18)]"
                      : "border border-transparent text-[#A9BBD1] hover:text-[#F8FAFC] hover:bg-[#102440]"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 text-[#60A5FA]" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          {/* Active Module Workspace */}
          {activeTab === "students" && (
            <StudentModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "scholarships" && (
            <ScholarshipModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "attendance" && (
            <AttendanceModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "admissions" && (
            <AdmissionModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "examinations" && (
            <ExaminationModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "faculty" && (
            <FacultyModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "research" && (
            <ResearchModulePanel
              onNotice={handleNotice}
              onRequestApprovalAction={setApprovalTarget}
            />
          )}
          {activeTab === "documents" && (
            <DocumentOverviewPanel onNotice={handleNotice} />
          )}
        </main>
      </div>

      <ApprovalActionModal
        key={approvalTarget?.defaultCommand ?? "none"}
        target={approvalTarget}
        onClose={() => setApprovalTarget(null)}
        onCreatedNotice={(msg) => setNotice({ kind: "info", text: msg })}
      />
    </div>
  );
}

export function ModulesClient() {
  return (
    <AuthGuard>
      <ModulesContent />
    </AuthGuard>
  );
}
