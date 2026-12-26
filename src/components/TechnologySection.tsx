import React from "react";
import { TECHNOLOGY_ITEMS } from "@/data/nexoraData";

export function TechnologySection() {
  return (
    <section
      id="technology"
      className="relative py-22 lg:py-26 bg-[#071426] scroll-mt-20"
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-6 lg:px-8">
        <div className="max-w-2xl mx-auto text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#102440] px-3.5 py-1">
            <span className="h-1.5 w-1.5 rounded-full bg-[#3B82F6]" />
            <span className="font-mono text-[11px] tracking-[0.14em] text-[#60A5FA] uppercase">
              Architecture Foundation
            </span>
          </div>
          <h2 className="mt-4 text-3xl sm:text-4xl font-bold tracking-tight text-[#F8FAFC]">
            Built on Proven Modern AI &amp; Web Foundations
          </h2>
          <p className="mt-3 text-base text-[#A9BBD1]">
            A clean, modular stack engineered for stateful multi-agent reasoning,
            structured persistence, and responsive operational visibility.
          </p>
        </div>

        <div className="mt-14 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
          {TECHNOLOGY_ITEMS.map((tech) => (
            <div
              key={tech.name}
              className="group rounded-2xl border border-[#1E3A5F] bg-[#102440]/80 p-5 sm:p-6 flex items-start gap-4 transition-all duration-200 hover:border-[#3B82F6]/70 hover:bg-[#142B49]"
            >
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] font-mono text-xs font-bold tracking-wider text-[#60A5FA] group-hover:border-[#60A5FA]/60 group-hover:text-[#F8FAFC] transition-colors">
                {tech.code}
              </div>
              <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <h3 className="text-base font-semibold text-[#F8FAFC]">
                    {tech.name}
                  </h3>
                  <span className="font-mono text-[10px] text-[#60A5FA] rounded border border-[#1E3A5F] bg-[#0B1B32] px-2 py-0.5">
                    {tech.category}
                  </span>
                </div>
                <p className="mt-1.5 text-sm text-[#A9BBD1] leading-relaxed">
                  {tech.description}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
