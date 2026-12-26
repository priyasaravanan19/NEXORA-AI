"use client";

import React from "react";
import { Menu, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";

interface ApprovalsHeaderProps {
  searchQuery: string;
  onSearchChange: (val: string) => void;
  onRefresh: () => void;
  refreshing?: boolean;
  onOpenMobileSidebar: () => void;
}

export function ApprovalsHeader({
  searchQuery,
  onSearchChange,
  onRefresh,
  refreshing = false,
  onOpenMobileSidebar,
}: ApprovalsHeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-[#1E3A5F]/85 bg-[#071426]/90 backdrop-blur-xl">
      <div className="px-5 sm:px-7 py-4 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3.5 min-w-0">
          <button
            type="button"
            onClick={onOpenMobileSidebar}
            className="lg:hidden flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/60 transition-colors cursor-pointer"
            aria-label="Open navigation sidebar"
          >
            <Menu className="w-4 h-4" />
          </button>

          <div className="min-w-0">
            <div className="flex items-center gap-2.5 flex-wrap">
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#F8FAFC]">
                Human Approvals
              </h1>
              <span className="inline-flex items-center gap-1 rounded-md border border-[#1E3A5F] bg-[#102440] px-2 py-0.5 font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
                <ShieldCheck className="w-3 h-3" />
                Separation of Duties Enforced
              </span>
            </div>
            <p className="mt-0.5 text-xs sm:text-sm text-[#A9BBD1] truncate">
              Review bound high-risk workflow approvals, prevent self-approval,
              and audit decision history.
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2.5 sm:gap-3 flex-wrap sm:flex-nowrap ml-auto">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 w-3.5 h-3.5 text-[#60A5FA]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search ID, requester, command..."
              aria-label="Search approval requests"
              className="w-52 sm:w-64 rounded-xl border border-[#1E3A5F] bg-[#102440] pl-8 pr-3 py-2 text-xs text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none"
            />
          </div>

          <button
            type="button"
            onClick={onRefresh}
            disabled={refreshing}
            className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#102440] hover:border-[#3B82F6]/60 px-3 py-2 text-xs text-[#A9BBD1] hover:text-[#F8FAFC] disabled:opacity-50 transition-colors cursor-pointer"
          >
            <RefreshCw
              className={`w-3.5 h-3.5 text-[#60A5FA] ${
                refreshing ? "animate-spin" : ""
              }`}
            />
            <span className="hidden sm:inline">Refresh</span>
          </button>

          <UserSessionMenu />
        </div>
      </div>
    </header>
  );
}
