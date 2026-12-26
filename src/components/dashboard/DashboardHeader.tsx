"use client";

import React, { useState, useSyncExternalStore } from "react";
import { Bell, Calendar, Menu, RefreshCw } from "lucide-react";
import { UserSessionMenu } from "@/components/auth/UserSessionMenu";
import { NotificationItem } from "@/data/dashboardData";

interface DashboardHeaderProps {
  onOpenMobileSidebar: () => void;
  notifications?: NotificationItem[];
  onRefresh?: () => void;
  refreshing?: boolean;
}

const emptySubscribe = () => () => {};

function getFormattedClientDate() {
  return new Intl.DateTimeFormat("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  }).format(new Date());
}

export function DashboardHeader({
  onOpenMobileSidebar,
  notifications = [],
  onRefresh,
  refreshing = false,
}: DashboardHeaderProps) {
  const [notifOpen, setNotifOpen] = useState(false);
  const currentDate = useSyncExternalStore(
    emptySubscribe,
    getFormattedClientDate,
    () => "Loading date"
  );

  return (
    <header className="sticky top-0 z-30 border-b border-[#1E3A5F]/85 bg-[#071426]/90 backdrop-blur-xl">
      <div className="px-5 sm:px-7 py-4 flex items-center justify-between gap-4">
        {/* Left: Mobile Trigger + Title & Subtitle */}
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
                Dashboard
              </h1>
              <span className="rounded-md border border-[#1E3A5F] bg-[#102440] px-2 py-0.5 font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
                Live Multi-Agent Telemetry
              </span>
            </div>
            <p className="mt-0.5 text-xs sm:text-sm text-[#A9BBD1] truncate">
              Monitor all eight college domain modules, pending approvals, executions, and verifications.
            </p>
          </div>
        </div>

        {/* Right: Refresh, Current Date, Notifications, User Menu */}
        <div className="flex items-center gap-2.5 sm:gap-3 shrink-0">
          {onRefresh && (
            <button
              type="button"
              onClick={onRefresh}
              disabled={refreshing}
              className="inline-flex items-center gap-1.5 rounded-xl border border-[#1E3A5F] bg-[#102440] hover:border-[#3B82F6]/60 px-2.5 py-2 text-xs text-[#A9BBD1] hover:text-[#F8FAFC] disabled:opacity-50 transition-colors cursor-pointer"
              aria-label="Refresh live dashboard data"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-[#60A5FA] ${refreshing ? "animate-spin" : ""}`} />
              <span className="hidden sm:inline">Refresh</span>
            </button>
          )}
          <div className="hidden md:flex items-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#102440]/85 px-3 py-2 text-xs text-[#A9BBD1]">
            <Calendar className="w-3.5 h-3.5 text-[#60A5FA]" />
            <span>{currentDate}</span>
          </div>

          {/* Notification Bell */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((prev) => !prev)}
              className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 hover:bg-[#142B49] transition-all cursor-pointer"
              aria-label="Notifications"
              aria-expanded={notifOpen}
            >
              <Bell className="w-4 h-4" />
              {notifications.length > 0 && (
                <span className="absolute top-2 right-2 h-1.5 w-1.5 rounded-full bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]" />
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 mt-2 w-72 rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5 shadow-[0_18px_48px_rgba(7,20,38,0.92)] z-50">
                <div className="flex items-center justify-between pb-2 border-b border-[#1E3A5F]">
                  <span className="text-xs font-semibold text-[#F8FAFC]">
                    Backend Activity
                  </span>
                  <span className="font-mono text-[10px] text-[#60A5FA]">
                    {notifications.length} Events
                  </span>
                </div>
                <div className="mt-2.5 space-y-2.5 max-h-64 overflow-y-auto">
                  {notifications.length === 0 ? (
                    <p className="text-xs text-[#A9BBD1] py-2">
                      No new backend alerts.
                    </p>
                  ) : (
                    notifications.map((item) => (
                      <div
                        key={item.id}
                        className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] p-2.5"
                      >
                        <p className="text-xs text-[#F8FAFC] leading-relaxed">
                          {item.title}
                        </p>
                        <p className="mt-1 font-mono text-[10px] text-[#A9BBD1]">
                          {item.time}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
          </div>

          <UserSessionMenu />
        </div>
      </div>
    </header>
  );
}
