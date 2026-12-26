"use client";

import React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";

export interface ModuleNotice {
  kind: "info" | "success" | "error";
  text: string;
}

export interface PendingApprovalTarget {
  title: string;
  description: string;
  defaultCommand: string;
  confirmLabel: string;
  onExecute: (approvalId: string, approvalCommand: string) => Promise<void>;
}

export const MODULE_PAGE_SIZE = 5;

export function PaginationControls({
  page,
  totalItems,
  pageSize = MODULE_PAGE_SIZE,
  onPageChange,
}: {
  page: number;
  totalItems: number;
  pageSize?: number;
  onPageChange: (nextPage: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
  if (totalItems <= pageSize) return null;

  return (
    <div className="flex items-center justify-between px-4 py-3 border-t border-[#1E3A5F] text-xs text-[#A9BBD1]">
      <span>
        Page {page} of {totalPages} · {totalItems} records
      </span>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] disabled:opacity-40 px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
        >
          <ChevronLeft className="w-3.5 h-3.5" />
          <span>Prev</span>
        </button>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          className="inline-flex items-center gap-1 rounded-lg border border-[#1E3A5F] bg-[#0B1B32] disabled:opacity-40 px-2.5 py-1 text-[11px] text-[#F8FAFC] cursor-pointer"
        >
          <span>Next</span>
          <ChevronRight className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
