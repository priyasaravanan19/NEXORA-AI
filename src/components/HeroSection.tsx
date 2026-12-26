"use client";

import React from "react";
import { ArrowRight, Layers, ShieldCheck, UserCheck } from "lucide-react";
import { HeroWorkflowVisual } from "./HeroWorkflowVisual";
import { PlaceholderModalKind } from "./Navbar";

interface HeroSectionProps {
  onOpenActionModal: (kind: Exclude<PlaceholderModalKind, null>) => void;
}

const TRUST_INDICATORS = [
  {
    label: "Multi-Agent Intelligence",
    icon: Layers,
  },
  {
    label: "Risk-Aware Decisions",
    icon: ShieldCheck,
  },
  {
    label: "Human-Controlled Execution",
    icon: UserCheck,
  },
];

export function HeroSection({ onOpenActionModal }: HeroSectionProps) {
  return (
    <section
      id="home"
      className="relative pt-28 pb-20 lg:pt-34 lg:pb-24 overflow-hidden bg-navy-grid"
    >
      {/* Subtle Blue Radial Atmosphere */}
      <div
        className="pointer-events-none absolute -top-32 left-1/4 h-[520px] w-[520px] -translate-x-1/2 rounded-full opacity-35 blur-[130px]"
        style={{
          background:
            "radial-gradient(circle, rgba(59,130,246,0.42) 0%, rgba(7,20,38,0) 70%)",
        }}
      />
      <div
        className="pointer-events-none absolute top-24 right-0 h-[460px] w-[460px] rounded-full opacity-30 blur-[140px]"
        style={{
          background:
            "radial-gradient(circle, rgba(96,165,250,0.34) 0%, rgba(7,20,38,0) 72%)",
        }}
      />

      <div className="relative mx-auto max-w-7xl px-5 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-10 items-center">
          {/* Left Column: Core Positioning */}
          <div className="lg:col-span-6 animate-fade-up">
            <div className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#102440]/85 px-3.5 py-1.5 backdrop-blur-md">
              <span className="h-1.5 w-1.5 rounded-full bg-[#60A5FA] shadow-[0_0_8px_#60A5FA]" />
              <span className="font-mono text-[11px] font-medium tracking-[0.14em] text-[#60A5FA] uppercase">
                NEXT-GENERATION MULTI-AGENT INTELLIGENCE
              </span>
            </div>

            <h1 className="mt-6 text-4xl sm:text-5xl lg:text-[3.4rem] font-extrabold tracking-tight leading-[1.1] text-[#F8FAFC]">
              From Human Instructions to{" "}
              <span className="bg-gradient-to-r from-[#93C5FD] via-[#60A5FA] to-[#3B82F6] bg-clip-text text-transparent">
                Intelligent Execution.
              </span>
            </h1>

            <p className="mt-6 max-w-xl text-base sm:text-lg leading-relaxed text-[#A9BBD1]">
              An intelligent workflow automation platform that transforms natural
              language commands into coordinated, risk-aware autonomous
              execution.
            </p>

            {/* Primary & Secondary CTAs */}
            <div className="mt-8 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={() => onOpenActionModal("get-started")}
                className="group inline-flex items-center justify-center gap-2.5 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-6 py-3.5 text-sm sm:text-base font-semibold text-[#F8FAFC] glow-blue-button transition-all duration-200 cursor-pointer"
              >
                Get Started
                <ArrowRight className="w-4 h-4 transition-transform duration-200 group-hover:translate-x-1" />
              </button>

              <a
                href="#features"
                className="inline-flex items-center justify-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#102440]/80 hover:bg-[#142B49] hover:border-[#3B82F6]/65 px-6 py-3.5 text-sm sm:text-base font-semibold text-[#F8FAFC] transition-all duration-200"
              >
                Explore Features
              </a>
            </div>

            {/* Trust Indicators */}
            <div className="mt-10 pt-7 border-t border-[#1E3A5F]/75 grid grid-cols-1 sm:grid-cols-3 gap-4">
              {TRUST_INDICATORS.map(({ label, icon: Icon }) => (
                <div
                  key={label}
                  className="flex items-center gap-2.5 text-xs sm:text-sm font-medium text-[#A9BBD1]"
                >
                  <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#60A5FA]">
                    <Icon className="w-3.5 h-3.5" />
                  </span>
                  <span>{label}</span>
                </div>
              ))}
            </div>
          </div>

          {/* Right Column: Animated Multi-Agent Orchestration Visual */}
          <div className="lg:col-span-6 animate-fade-up">
            <HeroWorkflowVisual />
          </div>
        </div>
      </div>
    </section>
  );
}
