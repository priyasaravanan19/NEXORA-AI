"use client";

import React, { useEffect, useState } from "react";
import {
  Terminal,
  RotateCcw,
  CheckCircle2,
  Clock,
  ChevronRight,
  UserCheck,
  ShieldCheck,
} from "lucide-react";
import {
  SAMPLE_WORKFLOW_COMMAND,
  WORKFLOW_TIMELINE_STAGES,
} from "@/data/nexoraData";

export function LiveWorkflowPreview() {
  const [selectedStep, setSelectedStep] = useState<number>(8);
  const [isReplaying, setIsReplaying] = useState<boolean>(false);

  useEffect(() => {
    if (!isReplaying) return;

    const timer = setInterval(() => {
      setSelectedStep((prev) => {
        if (prev >= WORKFLOW_TIMELINE_STAGES.length) {
          setIsReplaying(false);
          return WORKFLOW_TIMELINE_STAGES.length;
        }
        return prev + 1;
      });
    }, 750);

    return () => clearInterval(timer);
  }, [isReplaying]);

  const handleReplay = () => {
    setSelectedStep(1);
    setIsReplaying(true);
  };

  const activeStage =
    WORKFLOW_TIMELINE_STAGES.find((s) => s.step === selectedStep) ||
    WORKFLOW_TIMELINE_STAGES[WORKFLOW_TIMELINE_STAGES.length - 1];

  return (
    <section
      id="live-preview"
      className="relative py-20 lg:py-26 bg-[#0B1B32]/65 border-y border-[#1E3A5F]/70 scroll-mt-20"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-6 lg:px-8">
        {/* Section Header */}
        <div className="max-w-2xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#102440] px-3.5 py-1">
            <span className="h-1.5 w-1.5 rounded-full bg-[#60A5FA]" />
            <span className="font-mono text-[11px] tracking-[0.14em] text-[#60A5FA] uppercase">
              Live Workflow Preview
            </span>
          </div>
          <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">
            Watch Natural Language Become Structured Execution
          </h2>
          <p className="mt-3 text-base text-[#A9BBD1]">
            Inspect how NEXORA AI decomposes a single text instruction across
            specialized agents, risk checks, and human governance gates.
          </p>
        </div>

        {/* Enterprise Application Preview Window */}
        <div className="mt-12 rounded-2xl border border-[#1E3A5F] bg-[#071426] shadow-[0_24px_80px_rgba(7,20,38,0.9)] glow-blue-soft overflow-hidden">
          {/* Application Window Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-3.5 bg-[#0B1B32] border-b border-[#1E3A5F]">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-1.5" aria-hidden="true">
                <span className="h-2.5 w-2.5 rounded-full bg-[#1E3A5F]" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#2563EB]/60" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#60A5FA]/80" />
              </div>
              <span className="h-4 w-px bg-[#1E3A5F]" />
              <span className="font-mono text-xs text-[#A9BBD1]">
                NEXORA AI · Autonomous Orchestration Console
              </span>
            </div>

            <div className="flex items-center gap-3">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#3B82F6]/45 bg-[#142B49] px-3 py-1 font-mono text-[11px] text-[#93C5FD]">
                <Clock className="w-3 h-3 text-[#60A5FA]" />
                {selectedStep === 8
                  ? "STAGE 8/8 · WAITING FOR HUMAN APPROVAL"
                  : `EXECUTING STAGE ${selectedStep}/8`}
              </span>
              <button
                type="button"
                onClick={handleReplay}
                className="inline-flex items-center gap-1.5 rounded-lg border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors cursor-pointer"
              >
                <RotateCcw
                  className={`w-3.5 h-3.5 text-[#60A5FA] ${
                    isReplaying ? "animate-spin" : ""
                  }`}
                />
                Replay Sequence
              </button>
            </div>
          </div>

          {/* Text Command Prompt Bar */}
          <div className="p-5 sm:p-6 border-b border-[#1E3A5F]/80 bg-[#0B1B32]/50">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-2.5">
              <div className="flex items-center gap-2 font-mono text-[11px] tracking-wider text-[#60A5FA] uppercase">
                <Terminal className="w-3.5 h-3.5" />
                <span>Natural Language Command Input (Text)</span>
              </div>
              <span className="font-mono text-[11px] text-[#A9BBD1]">
                SESSION · NXR-2026-8419
              </span>
            </div>

            <div className="rounded-xl border border-[#1E3A5F] bg-[#102440] px-4 py-3.5 flex items-start gap-3">
              <ChevronRight className="w-4 h-4 text-[#60A5FA] mt-1 shrink-0" />
              <p className="text-sm sm:text-base font-medium text-[#F8FAFC] leading-relaxed">
                {SAMPLE_WORKFLOW_COMMAND}
              </p>
            </div>
          </div>

          {/* Main Dashboard Grid: 8-Stage Timeline + Telemetry Inspector */}
          <div className="grid grid-cols-1 lg:grid-cols-12">
            {/* Left: 8-Stage Blue-Shaded Workflow Timeline */}
            <div className="lg:col-span-7 p-5 sm:p-6 border-b lg:border-b-0 lg:border-r border-[#1E3A5F]/80">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-sm font-semibold tracking-wide text-[#F8FAFC] uppercase">
                  Workflow Execution Timeline
                </h3>
                <span className="font-mono text-[11px] text-[#A9BBD1]">
                  Click any stage to inspect
                </span>
              </div>

              <div className="space-y-2.5">
                {WORKFLOW_TIMELINE_STAGES.map((stage) => {
                  const isCurrent = stage.step === selectedStep;
                  const isReached = stage.step <= selectedStep;
                  const isApprovalGate = stage.step === 8;

                  return (
                    <button
                      key={stage.step}
                      type="button"
                      onClick={() => {
                        setIsReplaying(false);
                        setSelectedStep(stage.step);
                      }}
                      className={`w-full text-left rounded-xl border px-4 py-3 transition-all duration-200 flex items-center justify-between gap-3 cursor-pointer ${
                        isCurrent
                          ? `${stage.shadeBg} ${stage.shadeBorder} shadow-[0_0_24px_rgba(59,130,246,0.22)]`
                          : isReached
                            ? `${stage.shadeBg} ${stage.shadeBorder} opacity-90 hover:opacity-100`
                            : "bg-[#0B1B32]/55 border-[#1E3A5F]/55 opacity-55 hover:opacity-85"
                      }`}
                    >
                      <div className="flex items-center gap-3.5 min-w-0">
                        <span
                          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border font-mono text-xs font-semibold ${
                            isCurrent
                              ? "border-[#93C5FD] bg-[#3B82F6]/30 text-[#F8FAFC]"
                              : isReached
                                ? "border-[#3B82F6]/45 bg-[#102440] text-[#93C5FD]"
                                : "border-[#1E3A5F] bg-[#071426] text-[#A9BBD1]"
                          }`}
                        >
                          {String(stage.step).padStart(2, "0")}
                        </span>

                        <div className="min-w-0">
                          <div className="flex items-center gap-2">
                            <span
                              className={`h-2 w-2 rounded-full shrink-0 ${stage.shadeDot}`}
                            />
                            <p className="truncate text-sm font-semibold text-[#F8FAFC]">
                              {stage.title}
                            </p>
                          </div>
                          <p className="truncate text-xs text-[#A9BBD1] mt-0.5">
                            {stage.agent}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-2.5 shrink-0">
                        <span
                          className={`hidden sm:inline-block rounded-md border border-[#1E3A5F] bg-[#071426]/65 px-2 py-0.5 font-mono text-[10px] ${stage.shadeText}`}
                        >
                          {stage.badgeLabel}
                        </span>
                        {isApprovalGate ? (
                          <UserCheck
                            className={`w-4 h-4 ${
                              isCurrent ? "text-[#93C5FD]" : "text-[#60A5FA]"
                            }`}
                          />
                        ) : (
                          <CheckCircle2
                            className={`w-4 h-4 ${
                              isReached ? "text-[#60A5FA]" : "text-[#1E3A5F]"
                            }`}
                          />
                        )}
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Right: Stage Inspector & Governance Detail */}
            <div className="lg:col-span-5 p-5 sm:p-6 bg-[#0B1B32]/40 flex flex-col justify-between gap-6">
              <div>
                <div className="flex items-center justify-between gap-2 pb-4 border-b border-[#1E3A5F]/80">
                  <div>
                    <span className="font-mono text-[11px] text-[#60A5FA] uppercase">
                      Stage {String(activeStage.step).padStart(2, "0")} Inspector
                    </span>
                    <h4 className="mt-1 text-lg font-bold text-[#F8FAFC]">
                      {activeStage.title}
                    </h4>
                  </div>
                  <span className="rounded-lg border border-[#1E3A5F] bg-[#102440] px-2.5 py-1 font-mono text-[11px] text-[#93C5FD]">
                    {activeStage.duration}
                  </span>
                </div>

                {/* Progress Bar Across Blue Shades */}
                <div className="mt-5">
                  <div className="flex items-center justify-between text-xs text-[#A9BBD1] mb-2">
                    <span>Pipeline Stage Progression</span>
                    <span className="font-mono text-[#60A5FA]">
                      {Math.round(
                        (activeStage.step / WORKFLOW_TIMELINE_STAGES.length) *
                          100
                      )}
                      %
                    </span>
                  </div>
                  <div className="grid grid-cols-8 gap-1.5">
                    {WORKFLOW_TIMELINE_STAGES.map((s) => (
                      <div
                        key={s.step}
                        className={`h-2 rounded-full transition-all duration-300 ${
                          s.step <= activeStage.step
                            ? s.step === 8
                              ? "bg-[#93C5FD]"
                              : s.step >= 6
                                ? "bg-[#60A5FA]"
                                : s.step >= 4
                                  ? "bg-[#3B82F6]"
                                  : "bg-[#2563EB]"
                            : "bg-[#142B49]"
                        }`}
                      />
                    ))}
                  </div>
                </div>

                {/* Assigned Agent & Summary */}
                <div className="mt-5 rounded-xl border border-[#1E3A5F] bg-[#102440] p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] text-[#60A5FA] uppercase">
                      Assigned Module
                    </span>
                    <span className="font-mono text-[10px] text-[#A9BBD1]">
                      {activeStage.badgeLabel}
                    </span>
                  </div>
                  <p className="mt-1 text-sm font-semibold text-[#F8FAFC]">
                    {activeStage.agent}
                  </p>
                  <p className="mt-2 text-xs sm:text-sm leading-relaxed text-[#A9BBD1]">
                    {activeStage.summary}
                  </p>
                </div>

                {/* Structured Telemetry Metrics */}
                <div className="mt-4 grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-1 xl:grid-cols-3 gap-2.5">
                  {activeStage.metrics.map((metric) => (
                    <div
                      key={metric.label}
                      className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-3"
                    >
                      <p className="font-mono text-[10px] uppercase tracking-wide text-[#A9BBD1]">
                        {metric.label}
                      </p>
                      <p className="mt-1 text-xs font-semibold text-[#F8FAFC]">
                        {metric.value}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {/* Governance Gate Notice */}
              <div className="rounded-xl border border-[#3B82F6]/40 bg-[#142B49]/75 p-4 flex items-start gap-3">
                <ShieldCheck className="w-5 h-5 text-[#60A5FA] shrink-0 mt-0.5" />
                <div>
                  <p className="text-xs font-semibold text-[#F8FAFC]">
                    Human-in-the-Loop Control Enforced
                  </p>
                  <p className="mt-1 text-xs leading-relaxed text-[#A9BBD1]">
                    Downstream scholarship disbursements remain paused until an
                    authorized reviewer approves the verified batch.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
