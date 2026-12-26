"use client";

import React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  LayoutDashboard,
  Terminal,
  Layers,
  GitBranch,
  Cpu,
  ShieldAlert,
  FileText,
  UserCheck,
  History,
  BarChart3,
  Settings,
  LogOut,
  X,
} from "lucide-react";
import { NexoraLogo } from "@/components/NexoraLogo";
import { useAuth } from "@/components/auth/AuthContext";
import { SIDEBAR_NAV_ITEMS, SidebarNavItem } from "@/data/dashboardData";

interface DashboardSidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
  onPlaceholderClick: (label: string) => void;
}

const NAV_ICONS: Record<
  SidebarNavItem["iconKey"],
  React.ComponentType<{ className?: string }>
> = {
  dashboard: LayoutDashboard,
  "command-center": Terminal,
  modules: Layers,
  workflows: GitBranch,
  "ai-agents": Cpu,
  "risk-decisions": ShieldAlert,
  documents: FileText,
  approvals: UserCheck,
  history: History,
  analytics: BarChart3,
  settings: Settings,
};

const IMPLEMENTED_ROUTES = new Set([
  "/dashboard",
  "/command-center",
  "/modules",
  "/workflows",
  "/ai-agents",
  "/risk-decisions",
  "/documents",
  "/approvals",
  "/history",
  "/analytics",
]);

export function DashboardSidebar({
  mobileOpen,
  onCloseMobile,
  onPlaceholderClick,
}: DashboardSidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, logout } = useAuth();

  const initials =
    (user?.name || user?.user_id || "NX")
      .split(/[\s-]+/)
      .slice(0, 2)
      .map((p) => p[0]?.toUpperCase() || "")
      .join("") || "NX";

  const handleSignOut = () => {
    logout();
    onCloseMobile();
    router.replace("/login");
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#09182B] border-r border-[#1E3A5F]">
      {/* Brand Logo */}
      <div className="flex h-16 items-center justify-between px-5 border-b border-[#1E3A5F]/80 shrink-0">
        <Link
          href="/dashboard"
          className="focus:outline-none focus-visible:ring-2 focus-visible:ring-[#3B82F6] rounded-lg"
          aria-label="NEXORA AI Dashboard"
        >
          <NexoraLogo size="sm" />
        </Link>

        <button
          type="button"
          onClick={onCloseMobile}
          className="lg:hidden flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] cursor-pointer"
          aria-label="Close sidebar"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* 10 Navigation Items */}
      <nav
        className="flex-1 overflow-y-auto px-3 py-4 space-y-1"
        aria-label="Dashboard Sidebar"
      >
        {SIDEBAR_NAV_ITEMS.map((item) => {
          const Icon = NAV_ICONS[item.iconKey];
          const isImplemented = IMPLEMENTED_ROUTES.has(item.href);
          const isActive =
            isImplemented &&
            (pathname === item.href ||
              (item.href === "/dashboard" && pathname === "/dashboard"));

          if (isActive) {
            return (
              <Link
                key={item.id}
                href={item.href}
                aria-current="page"
                onClick={onCloseMobile}
                className="group relative flex items-center gap-3 rounded-xl border border-[#3B82F6]/45 bg-[#142B49] px-3.5 py-2.5 text-sm font-semibold text-[#F8FAFC] shadow-[0_0_20px_rgba(59,130,246,0.16)] transition-all"
              >
                <span className="absolute left-0 top-1/2 -translate-y-1/2 h-5 w-1 rounded-r-full bg-[#3B82F6]" />
                <Icon className="w-4 h-4 shrink-0 text-[#60A5FA]" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          }

          if (isImplemented) {
            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={onCloseMobile}
                className="group w-full flex items-center justify-between gap-3 rounded-xl border border-transparent px-3.5 py-2.5 text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] hover:bg-[#102440] hover:border-[#1E3A5F]/80 transition-all duration-150 text-left"
              >
                <span className="flex items-center gap-3 min-w-0">
                  <Icon className="w-4 h-4 shrink-0 text-[#A9BBD1]/80 group-hover:text-[#60A5FA] transition-colors" />
                  <span className="truncate">{item.label}</span>
                </span>
              </Link>
            );
          }

          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onPlaceholderClick(item.label);
                onCloseMobile();
              }}
              className="group w-full flex items-center justify-between gap-3 rounded-xl border border-transparent px-3.5 py-2.5 text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] hover:bg-[#102440] hover:border-[#1E3A5F]/80 transition-all duration-150 cursor-pointer text-left"
            >
              <span className="flex items-center gap-3 min-w-0">
                <Icon className="w-4 h-4 shrink-0 text-[#A9BBD1]/80 group-hover:text-[#60A5FA] transition-colors" />
                <span className="truncate">{item.label}</span>
              </span>
            </button>
          );
        })}
      </nav>

      {/* Bottom User Profile Section */}
      <div className="p-3.5 border-t border-[#1E3A5F]/80 shrink-0">
        <div className="flex items-center gap-3 rounded-xl border border-[#1E3A5F] bg-[#102440]/85 px-3 py-2.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-[#3B82F6]/50 bg-[#142B49] font-mono text-xs font-semibold text-[#60A5FA]">
            {initials}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-semibold text-[#F8FAFC]">
              {user?.name || user?.user_id || "Guest"}
            </p>
            <p className="truncate font-mono text-[10px] text-[#60A5FA]">
              {user ? `${user.role} · ${user.user_id}` : "Unauthenticated"}
            </p>
          </div>
          <button
            type="button"
            onClick={handleSignOut}
            title="Sign out"
            aria-label="Sign out"
            className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#0B1B32] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/60 transition-colors cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Fixed Desktop Sidebar */}
      <aside className="hidden lg:fixed lg:inset-y-0 lg:left-0 lg:z-40 lg:block lg:w-64">
        {sidebarContent}
      </aside>

      {/* Mobile Slide-Over Sidebar */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-[#071426]/80 backdrop-blur-sm"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[80vw] h-full">
            {sidebarContent}
          </aside>
        </div>
      )}
    </>
  );
}
