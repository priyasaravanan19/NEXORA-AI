"use client";

import React from "react";
import {
  ACTIVITY_CATEGORIES,
  ActivityCategory,
} from "@/data/historyData";

export type ActivityFilterValue = "All Activities" | ActivityCategory;

interface ActivityFiltersBarProps {
  activeCategory: ActivityFilterValue;
  onSelectCategory: (cat: ActivityFilterValue) => void;
}

export function ActivityFiltersBar({
  activeCategory,
  onSelectCategory,
}: ActivityFiltersBarProps) {
  return (
    <div
      className="flex flex-wrap items-center gap-2"
      role="tablist"
      aria-label="Activity Event Filters"
    >
      {ACTIVITY_CATEGORIES.map((category) => {
        const isActive = activeCategory === category;
        return (
          <button
            key={category}
            type="button"
            role="tab"
            aria-selected={isActive}
            onClick={() => onSelectCategory(category)}
            className={`rounded-xl border px-3.5 py-2 text-xs font-medium transition-all cursor-pointer ${
              isActive
                ? "border-[#3B82F6] bg-[#142B49] text-[#F8FAFC] shadow-[0_0_16px_rgba(59,130,246,0.22)]"
                : "border-[#1E3A5F] bg-[#102440]/85 text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/50"
            }`}
          >
            {category}
          </button>
        );
      })}
    </div>
  );
}
