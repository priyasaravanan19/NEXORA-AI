"use client";

import React, { useState } from "react";
import { Bell, Calendar, Download, Menu } from "lucide-react";
import {
  ANALYTICS_NOTIFICATIONS,
  AnalyticsDateRange,
} from "@/data/analyticsData";

interface AnalyticsHeaderProps {
  dateRange: AnalyticsDateRange;
  onDateRangeChange: (val: AnalyticsDateRange) => void;
  onExportReport: () => void;
  onOpenMobileSidebar: () => void;
}

export function AnalyticsHeader({
  dateRange,
  onDateRangeChange,
  onExportReport,
  onOpenMobileSidebar,
}: AnalyticsHeaderProps) {
  const [notifOpen, setNotifOpen] = useState(false);

  return (
    <header className="sticky top-0 z-30 border-b border-[#1E3A5F]/85 bg-[#071426]/90 backdrop-blur-xl">
      <div className="px-5 sm:px-7 py-4 flex flex-wrap items-center justify-between gap-4">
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
            <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#F8FAFC]">
              Analytics
            </h1>
            <p className="mt-0.5 text-xs sm:text-sm text-[#A9BBD1] truncate">
              Understand workflow performance, agent efficiency, operational
              risks, and automation outcomes.
            </p>
          </div>
        </div>

        {/* Right: Date Range Selector, Export Report, Notifications, Avatar */}
        <div className="flex items-center gap-2.5 sm:gap-3 flex-wrap sm:flex-nowrap ml-auto">
          <div className="relative flex items-center">
            <Calendar className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
            <select
              value={dateRange}
              onChange={(e) =>
                onDateRangeChange(e.target.value as AnalyticsDateRange)
              }
              aria-label="Select analytics date range"
              className="rounded-xl border border-[#1E3A5F] bg-[#102440] pl-8 pr-6 py-2 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none cursor-pointer"
            >
              <option value="7d">Last 7 Days</option>
              <option value="30d">Last 30 Days</option>
              <option value="90d">Last 90 Days</option>
              <option value="year">This Year</option>
            </select>
          </div>

          <button
            type="button"
            onClick={onExportReport}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-3.5 py-2 text-xs font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Report</span>
          </button>

          {/* Notifications Bell */}
          <div className="relative">
            <button
              type="button"
              onClick={() => setNotifOpen((prev) => !prev)}
              className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 hover:bg-[#142B49] transition-all cursor-pointer"
              aria-label="Notifications"
              aria-expanded={notifOpen}
            >
              <Bell className="w-4 h-4" />
              <span className="absolute top-2 right-2 h-1.5 w-1.5 rounded-full bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]" />
            </button>

            {notifOpen && (
              <div className="absolute right-0 mt-2 w-72 rounded-xl border border-[#1E3A5F] bg-[#102440] p-3.5 shadow-[0_18px_48px_rgba(7,20,38,0.92)] z-50">
                <div className="flex items-center justify-between pb-2 border-b border-[#1E3A5F]">
                  <span className="text-xs font-semibold text-[#F8FAFC]">
                    Analytics Highlights
                  </span>
                  <span className="font-mono text-[10px] text-[#60A5FA]">
                    {ANALYTICS_NOTIFICATIONS.length} Notes
                  </span>
                </div>
                <div className="mt-2.5 space-y-2.5">
                  {ANALYTICS_NOTIFICATIONS.map((item) => (
                    <div
                      key={item.id}
                      className="rounded-lg border border-[#1E3A5F]/80 bg-[#0B1B32] p-2.5"
                    >
                      <p className="text-xs text-[#F8FAFC] leading-relaxed">
                        {item.message}
                      </p>
                      <p className="mt-1 font-mono text-[10px] text-[#A9BBD1]">
                        {item.time}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* Profile Avatar */}
          <div
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#3B82F6]/50 bg-[#142B49] font-mono text-xs font-semibold text-[#F8FAFC] shadow-[0_0_16px_rgba(59,130,246,0.2)]"
            title="Priya Sharma · Workflow Operator"
          >
            PS
          </div>
        </div>
      </div>
    </header>
  );
}
