import React from "react";
import { Check } from "lucide-react";
import {
  APPROVAL_TIMELINE_STEPS,
  ApprovalRequestRecord,
} from "@/data/approvalsData";

interface ApprovalWorkflowTimelineProps {
  selectedRequest: ApprovalRequestRecord | null;
}

export function ApprovalWorkflowTimeline({
  selectedRequest,
}: ApprovalWorkflowTimelineProps) {
  const currentStep =
    selectedRequest?.status === "Approved"
      ? 6
      : (selectedRequest?.timelineCurrentStep ?? 5);

  return (
    <section
      aria-label="Approval Workflow Timeline"
      className="rounded-2xl border border-[#1E3A5F] bg-[#102440] p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 pb-4 border-b border-[#1E3A5F]/80">
        <div>
          <h2 className="text-base font-semibold text-[#F8FAFC]">
            Approval Workflow Timeline
          </h2>
          <p className="text-xs text-[#A9BBD1] mt-0.5">
            {selectedRequest
              ? `Tracking ${selectedRequest.id} · ${selectedRequest.workflowName}`
              : "Select any request below to highlight its current governance stage."}
          </p>
        </div>

        {selectedRequest && (
          <span className="font-mono text-[11px] text-[#60A5FA] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
            Stage {currentStep} / {APPROVAL_TIMELINE_STEPS.length}
          </span>
        )}
      </div>

      {/* 6-Step Horizontal/Responsive Timeline */}
      <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
        {APPROVAL_TIMELINE_STEPS.map((item) => {
          const isCompleted =
            item.step < currentStep ||
            (selectedRequest?.status === "Approved" && item.step <= 6);
          const isCurrent =
            item.step === currentStep && selectedRequest?.status !== "Approved";

          return (
            <div
              key={item.step}
              className={`relative rounded-xl border p-3.5 transition-all ${
                isCurrent
                  ? "border-[#60A5FA] bg-[#142B49] shadow-[0_0_20px_rgba(59,130,246,0.25)]"
                  : isCompleted
                    ? "border-[#3B82F6]/50 bg-[#0F2747]/90"
                    : "border-[#1E3A5F]/80 bg-[#0B1B32]/75"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`flex h-6 w-6 items-center justify-center rounded-lg border font-mono text-[11px] font-semibold ${
                    isCurrent
                      ? "border-[#93C5FD] bg-[#3B82F6] text-[#F8FAFC]"
                      : isCompleted
                        ? "border-[#3B82F6]/60 bg-[#142B49] text-[#60A5FA]"
                        : "border-[#1E3A5F] bg-[#09182B] text-[#A9BBD1]/70"
                  }`}
                >
                  {isCompleted ? (
                    <Check className="w-3.5 h-3.5" />
                  ) : (
                    item.step
                  )}
                </span>

                <span
                  className={`font-mono text-[10px] uppercase ${
                    isCurrent
                      ? "text-[#93C5FD]"
                      : isCompleted
                        ? "text-[#60A5FA]"
                        : "text-[#A9BBD1]/60"
                  }`}
                >
                  {isCurrent
                    ? "Current"
                    : isCompleted
                      ? "Completed"
                      : "Pending"}
                </span>
              </div>

              <p
                className={`mt-2.5 text-xs font-semibold leading-snug ${
                  isCurrent || isCompleted
                    ? "text-[#F8FAFC]"
                    : "text-[#A9BBD1]/75"
                }`}
              >
                {item.label}
              </p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
