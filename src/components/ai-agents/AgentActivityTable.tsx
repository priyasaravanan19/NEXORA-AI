import React from "react";
import { AGENT_ACTIVITY_RECORDS } from "@/data/aiAgentsData";
import { AGENT_STATUS_BADGE } from "./agentIcons";

export function AgentActivityTable() {
  return (
    <section
      aria-label="Recent Agent Activity"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] overflow-hidden"
    >
      <div className="px-5 py-4 border-b border-[#1E3A5F]/85 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Recent Agent Activity
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            Illustrative simulated activity log (no live backend connected)
          </p>
        </div>

        <span className="rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1 font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
          Demo Records
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-[#1E3A5F]/80 bg-[#0B1B32]/60">
              <th className="py-3 px-5 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Agent Name
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Current Task
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Workflow
              </th>
              <th className="py-3 px-4 text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Status
              </th>
              <th className="py-3 px-5 text-right text-[11px] font-semibold uppercase tracking-wider text-[#A9BBD1]">
                Last Active
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1E3A5F]/60">
            {AGENT_ACTIVITY_RECORDS.map((row) => {
              const statusStyle = AGENT_STATUS_BADGE[row.status];
              return (
                <tr
                  key={row.id}
                  className="hover:bg-[#142B49]/70 transition-colors"
                >
                  <td className="py-3.5 px-5">
                    <span className="text-sm font-medium text-[#F8FAFC] whitespace-nowrap">
                      {row.agentName}
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span className="text-xs text-[#A9BBD1]">
                      {row.currentTask}
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span className="inline-block rounded-lg border border-[#1E3A5F] bg-[#0B1B32]/85 px-2.5 py-1 text-xs text-[#A9BBD1] whitespace-nowrap">
                      {row.workflow}
                    </span>
                  </td>
                  <td className="py-3.5 px-4">
                    <span
                      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium whitespace-nowrap ${statusStyle.badge}`}
                    >
                      <span
                        className={`h-1.5 w-1.5 rounded-full ${statusStyle.dot}`}
                      />
                      {row.status}
                    </span>
                  </td>
                  <td className="py-3.5 px-5 text-right">
                    <span className="font-mono text-xs text-[#A9BBD1] whitespace-nowrap">
                      {row.lastActive}
                    </span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
