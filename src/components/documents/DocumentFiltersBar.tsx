"use client";

import React from "react";
import { Search, SlidersHorizontal, ArrowUpDown } from "lucide-react";

interface DocumentFiltersBarProps {
  searchQuery: string;
  onSearchChange: (val: string) => void;
  statusFilter: string;
  onStatusChange: (val: string) => void;
  typeFilter: string;
  onTypeChange: (val: string) => void;
  sortOrder: "newest" | "oldest";
  onSortChange: (val: "newest" | "oldest") => void;
}

export function DocumentFiltersBar({
  searchQuery,
  onSearchChange,
  statusFilter,
  onStatusChange,
  typeFilter,
  onTypeChange,
  sortOrder,
  onSortChange,
}: DocumentFiltersBarProps) {
  return (
    <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-4 flex flex-col lg:flex-row lg:items-center gap-3">
      <div className="relative flex-1 min-w-0">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
        <input
          type="text"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search by document ID, filename, owner ID, or category..."
          aria-label="Filter documents"
          className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426]/90 pl-10 pr-4 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/60 focus:border-[#3B82F6] focus:outline-none"
        />
      </div>

      <div className="flex flex-wrap items-center gap-2.5 shrink-0">
        <div className="relative flex items-center">
          <SlidersHorizontal className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
          <select
            value={statusFilter}
            onChange={(e) => onStatusChange(e.target.value)}
            aria-label="Filter by status"
            className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-6 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
          >
            <option value="ALL">All Statuses</option>
            <option value="UPLOADED">UPLOADED</option>
            <option value="PROCESSED">PROCESSED</option>
            <option value="OCR_UNAVAILABLE">OCR_UNAVAILABLE</option>
            <option value="UNREADABLE">UNREADABLE</option>
            <option value="NEEDS_REVIEW">NEEDS_REVIEW</option>
            <option value="VALID">VALID</option>
            <option value="INVALID">INVALID</option>
          </select>
        </div>

        <select
          value={typeFilter}
          onChange={(e) => onTypeChange(e.target.value)}
          aria-label="Filter by extension"
          className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
        >
          <option value="ALL">All Formats</option>
          <option value="pdf">PDF</option>
          <option value="docx">DOCX</option>
          <option value="txt">TXT</option>
          <option value="jpg">JPG / JPEG</option>
          <option value="png">PNG</option>
        </select>

        <div className="relative flex items-center">
          <ArrowUpDown className="pointer-events-none absolute left-3 w-3.5 h-3.5 text-[#60A5FA]" />
          <select
            value={sortOrder}
            onChange={(e) =>
              onSortChange(e.target.value as "newest" | "oldest")
            }
            aria-label="Sort order"
            className="rounded-xl border border-[#1E3A5F] bg-[#0B1B32] pl-8 pr-6 py-2.5 text-xs font-medium text-[#F8FAFC] focus:border-[#3B82F6] focus:outline-none"
          >
            <option value="newest">Newest Upload</option>
            <option value="oldest">Oldest Upload</option>
          </select>
        </div>
      </div>
    </div>
  );
}
