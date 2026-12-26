import React from "react";
import { HOW_IT_WORKS_STEPS } from "@/data/nexoraData";

export function HowItWorksSection() {
  return (
    <section
      id="how-it-works"
      className="relative py-22 lg:py-28 bg-[#0B1B32]/70 border-y border-[#1E3A5F]/75 scroll-mt-20"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-6 lg:px-8">
        {/* Heading */}
        <div className="max-w-2xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#102440] px-3.5 py-1">
            <span className="h-1.5 w-1.5 rounded-full bg-[#60A5FA]" />
            <span className="font-mono text-[11px] tracking-[0.14em] text-[#60A5FA] uppercase">
              Execution Lifecycle
            </span>
          </div>
          <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">
            How NEXORA AI Works
          </h2>
          <p className="mt-3 text-base text-[#A9BBD1]">
            A transparent six-stage lifecycle connecting natural language intent
            to verified, human-approved execution.
          </p>
        </div>

        {/* Connected 6-Step Grid with Architectural Lines */}
        <div className="relative mt-16">
          {/* Desktop Horizontal Connecting Lines across Row 1 & Row 2 */}
          <div
            aria-hidden="true"
            className="hidden lg:block pointer-events-none absolute top-[3.1rem] left-[16%] right-[16%] h-px bg-gradient-to-r from-[#1E3A5F] via-[#3B82F6]/70 to-[#1E3A5F]"
          />
          <div
            aria-hidden="true"
            className="hidden lg:block pointer-events-none absolute bottom-[9.25rem] left-[16%] right-[16%] h-px bg-gradient-to-r from-[#1E3A5F] via-[#3B82F6]/70 to-[#1E3A5F]"
          />

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 lg:gap-8">
            {HOW_IT_WORKS_STEPS.map((step, index) => (
              <div
                key={step.number}
                className="group relative rounded-2xl border border-[#1E3A5F] bg-[#102440]/90 p-6 sm:p-7 transition-all duration-300 hover:border-[#3B82F6]/75 hover:bg-[#142B49] hover:shadow-[0_12px_36px_-12px_rgba(59,130,246,0.28)]"
              >
                {/* Step Number Node & Connector Dot */}
                <div className="flex items-center justify-between gap-3">
                  <div className="relative flex h-12 w-12 items-center justify-center rounded-xl border border-[#3B82F6]/50 bg-[#071426] font-mono text-sm font-bold text-[#60A5FA] shadow-[0_0_20px_rgba(59,130,246,0.22)] group-hover:border-[#60A5FA] group-hover:text-[#F8FAFC] transition-colors">
                    {step.number}
                  </div>
                  <span className="font-mono text-[10px] tracking-wide text-[#A9BBD1] rounded-md border border-[#1E3A5F] bg-[#0B1B32] px-2.5 py-1">
                    {step.agentRef}
                  </span>
                </div>

                <h3 className="mt-6 text-lg font-semibold text-[#F8FAFC]">
                  {step.number}. {step.title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[#A9BBD1]">
                  {step.description}
                </p>

                {/* Subtle bottom stage progress bar */}
                <div className="mt-6 h-1 w-full rounded-full bg-[#071426] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#2563EB] to-[#60A5FA] transition-all duration-300"
                    style={{ width: `${((index + 1) / 6) * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
