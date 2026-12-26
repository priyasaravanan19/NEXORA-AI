import React from "react";
import { Lock } from "lucide-react";
import { AUDIT_TRAIL_ENTRIES } from "@/data/historyData";

export function AuditTrailSection() {
  return (
    <section
      aria-label="Audit Trail"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden"
    >
      <div className="px-5 py-4 border-b border-[#1E3A5F]/85 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Audit Trail
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Read-only record of workflow changes, risk updates, approvals, and
            execution attempts.
          </p>
        </div>

        <span className="inline-flex items-center gap-1.5 rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1 font-mono text-[10px] uppercase tracking-wider text-[#60A5FA]">
          <Lock className="w-3 h-3" />
          Read-Only Log
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/65">
              <th className="py-3 px-5 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Event ID
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Action
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Actor
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Related Record
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Description
              </th>
              <th className="py-3 px-5 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Timestamp
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1E3A5F]/60">
            {AUDIT_TRAIL_ENTRIES.map((item) => (
              <tr key={item.eventId} className="bg-[#102440]">
                <td className="py-3.5 px-5">
                  <span className="font-mono text-xs font-semibold text-[#60A5FA] whitespace-nowrap">
                    {item.eventId}
                  </span>
                </td>
                <td className="py-3.5 px-4">
                  <span className="text-xs font-semibold text-[#F8FAFC] whitespace-nowrap">
                    {item.action}
                  </span>
                </td>
                <td className="py-3.5 px-4">
                  <span className="text-xs text-[#A9BBD1] whitespace-nowrap">
                    {item.actor}
                  </span>
                </td>
                <td className="py-3.5 px-4">
                  <span className="rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2 py-0.5 font-mono text-[11px] text-[#93C5FD] whitespace-nowrap">
                    {item.relatedRecord}
                  </span>
                </td>
                <td className="py-3.5 px-4 max-w-md">
                  <p className="text-xs text-[#A9BBD1] leading-relaxed">
                    {item.description}
                  </p>
                </td>
                <td className="py-3.5 px-5 text-right">
                  <span className="font-mono text-xs text-[#A9BBD1] whitespace-nowrap">
                    {item.timestamp}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
