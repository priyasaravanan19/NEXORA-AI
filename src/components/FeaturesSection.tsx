import React from "react";
import {
  Network,
  FileText,
  ShieldAlert,
  Scale,
  RefreshCw,
  UserCheck,
} from "lucide-react";
import { FEATURE_ITEMS, FeatureItem } from "@/data/nexoraData";

const FEATURE_ICONS: Record<
  FeatureItem["iconKey"],
  React.ComponentType<{ className?: string }>
> = {
  orchestration: Network,
  document: FileText,
  risk: ShieldAlert,
  decision: Scale,
  healing: RefreshCw,
  approval: UserCheck,
};

export function FeaturesSection() {
  return (
    <section
      id="features"
      className="relative py-22 lg:py-28 bg-[#071426] scroll-mt-20"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-6 lg:px-8">
        {/* Section Heading */}
        <div className="max-w-2xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#102440] px-3.5 py-1">
            <span className="h-1.5 w-1.5 rounded-full bg-[#3B82F6]" />
            <span className="font-mono text-[11px] tracking-[0.14em] text-[#60A5FA] uppercase">
              Platform Capabilities
            </span>
          </div>
          <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">
            Intelligence Behind Every Workflow
          </h2>
          <p className="mt-3 text-base text-[#A9BBD1]">
            Purpose-built multi-agent architecture designed for accuracy,
            resilience, and enterprise-grade oversight.
          </p>
        </div>

        {/* 6 Feature Cards */}
        <div className="mt-14 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {FEATURE_ITEMS.map((feature) => {
            const Icon = FEATURE_ICONS[feature.iconKey];
            return (
              <article
                key={feature.id}
                className="group relative rounded-2xl border border-[#1E3A5F] bg-[#102440]/85 p-7 transition-all duration-300 hover:-translate-y-1 hover:border-[#3B82F6]/70 hover:bg-[#142B49]/90 hover:shadow-[0_14px_40px_-12px_rgba(59,130,246,0.3)]"
              >
                {/* Subtle corner blue hover glow */}
                <div
                  className="pointer-events-none absolute inset-0 rounded-2xl opacity-0 group-hover:opacity-100 transition-opacity duration-300"
                  style={{
                    background:
                      "radial-gradient(circle at top right, rgba(59,130,246,0.14), transparent 60%)",
                  }}
                />

                <div className="relative z-10 flex items-center justify-between gap-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA] shadow-[0_0_20px_rgba(59,130,246,0.16)] group-hover:border-[#3B82F6]/60 group-hover:text-[#93C5FD] transition-colors">
                    <Icon className="w-5 h-5" />
                  </div>
                  <span className="font-mono text-[10px] tracking-wider text-[#60A5FA]/90 border border-[#1E3A5F] bg-[#0B1B32]/80 rounded-md px-2.5 py-1">
                    {feature.tag}
                  </span>
                </div>

                <h3 className="relative z-10 mt-6 text-lg font-semibold text-[#F8FAFC] group-hover:text-[#93C5FD] transition-colors">
                  {feature.title}
                </h3>
                <p className="relative z-10 mt-2.5 text-sm leading-relaxed text-[#A9BBD1]">
                  {feature.description}
                </p>
              </article>
            );
          })}
        </div>
      </div>
    </section>
  );
}
