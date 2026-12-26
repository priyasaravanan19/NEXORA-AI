import React from "react";
import { History } from "lucide-react";
import { ApprovalHistoryEntry } from "@/lib/types";

interface ApprovalHistorySectionProps {
  entries: ApprovalHistoryEntry[];
  loading?: boolean;
}

export function ApprovalHistorySection({
  entries,
  loading = false,
}: ApprovalHistorySectionProps) {
  return (
    <section
      aria-label="Approval Audit History"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden"
    >
      <div className="px-5 py-4 border-b border-[#1E3A5F] flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <History className="w-4 h-4 text-[#60A5FA]" />
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Approval Audit History
          </h2>
        </div>
        <span className="font-mono text-[11px] text-[#A9BBD1]">
          /api/approvals/history · {entries.length} entries
        </span>
      </div>

      {loading ? (
        <div className="p-5 text-xs text-[#A9BBD1]">
          Loading approval history...
        </div>
      ) : entries.length === 0 ? (
        <div className="p-5 text-xs text-[#A9BBD1]">
          No approval audit entries recorded yet.
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/85 text-[11px] font-mono uppercase tracking-wider text-[#A9BBD1]">
                <th className="py-3 px-4 font-medium">Approval ID</th>
                <th className="py-3 px-4 font-medium">Transition</th>
                <th className="py-3 px-4 font-medium">Actor</th>
                <th className="py-3 px-4 font-medium">Comments</th>
                <th className="py-3 px-4 font-medium text-right">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E3A5F]/65 text-xs">
              {entries.slice(0, 20).map((item, idx) => (
                <tr
                  key={
                    item.history_id ||
                    `${item.approval_id}-${item.timestamp || idx}`
                  }
                  className="hover:bg-[#142B49]/45"
                >
                  <td className="py-3 px-4 font-mono text-[#60A5FA] whitespace-nowrap">
                    {item.approval_id}
                  </td>
                  <td className="py-3 px-4 whitespace-nowrap">
                    <span className="rounded-full border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-0.5 font-mono text-[10px] text-[#93C5FD]">
                      {item.previous_status
                        ? `${item.previous_status} -> ${item.new_status}`
                        : item.new_status || item.event_type || "EVENT"}
                    </span>
                  </td>
                  <td className="py-3 px-4 font-mono text-[#F8FAFC] whitespace-nowrap">
                    {item.actor_id || "—"} ({item.actor_role || "—"})
                  </td>
                  <td className="py-3 px-4 text-[#A9BBD1] max-w-[260px] truncate">
                    {item.comments || "—"}
                  </td>
                  <td className="py-3 px-4 text-right font-mono text-[11px] text-[#A9BBD1] whitespace-nowrap">
                    {item.timestamp
                      ? new Date(item.timestamp).toLocaleString()
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
