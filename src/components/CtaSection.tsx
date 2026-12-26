"use client";

import React from "react";
import { ArrowRight } from "lucide-react";
import { PlaceholderModalKind } from "./Navbar";

interface CtaSectionProps {
  onOpenActionModal: (kind: Exclude<PlaceholderModalKind, null>) => void;
}

export function CtaSection({ onOpenActionModal }: CtaSectionProps) {
  return (
    <section className="relative py-20 lg:py-24 bg-[#0B1B32]/65 border-t border-[#1E3A5F]/75">
      <div className="mx-auto max-w-5xl px-5 sm:px-6 lg:px-8">
        <div className="relative rounded-3xl border border-[#1E3A5F] bg-[#102440] px-6 py-14 sm:px-12 sm:py-16 text-center overflow-hidden glow-blue-soft">
          {/* Subtle Ambient Blue Glow */}
          <div
            className="pointer-events-none absolute -top-24 left-1/2 -translate-x-1/2 h-64 w-96 rounded-full opacity-40 blur-[110px]"
            style={{
              background:
                "radial-gradient(circle, rgba(59,130,246,0.5) 0%, rgba(16,36,64,0) 70%)",
            }}
          />

          <div className="relative z-10 max-w-2xl mx-auto">
            <span className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#0B1B32] px-3.5 py-1 font-mono text-[11px] tracking-[0.14em] text-[#60A5FA] uppercase">
              Autonomous Orchestration
            </span>

            <h2 className="mt-5 text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">
              Ready to Rethink Workflow Automation
            </h2>

            <p className="mt-4 text-base sm:text-lg text-[#A9BBD1]">
              Experience a smarter way to plan, coordinate, and execute complex
              workflows.
            </p>

            <div className="mt-8 flex justify-center">
              <button
                type="button"
                onClick={() => onOpenActionModal("get-started")}
                className="group inline-flex items-center gap-2.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-7 py-3.5 text-base font-semibold text-[#F8FAFC] glow-blue-button transition-all duration-200 cursor-pointer"
              >
                Get Started
                <ArrowRight className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-1" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
