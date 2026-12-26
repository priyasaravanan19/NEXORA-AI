"use client";

import React from "react";
import { ArrowUpRight } from "lucide-react";
import { EXAMPLE_COMMANDS } from "@/data/commandCenterData";

interface ExampleCommandsGridProps {
  activeCommand: string;
  onSelectExample: (command: string) => void;
}

export function ExampleCommandsGrid({
  activeCommand,
  onSelectExample,
}: ExampleCommandsGridProps) {
  return (
    <section aria-label="Example Commands">
      <div className="flex items-center justify-between gap-2 mb-3">
        <h2 className="text-sm font-semibold text-[#F8FAFC]">
          Example Commands
        </h2>
        <span className="text-xs text-[#A9BBD1]">
          Select an example to populate the command input
        </span>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {EXAMPLE_COMMANDS.map((example) => {
          const isSelected = activeCommand.trim() === example.command;
          return (
            <button
              key={example.id}
              type="button"
              onClick={() => onSelectExample(example.command)}
              className={`group rounded-2xl border p-4 text-left transition-all duration-200 cursor-pointer flex flex-col justify-between gap-3 ${
                isSelected
                  ? "border-[#60A5FA]/80 bg-[#142B49] shadow-[0_0_24px_rgba(59,130,246,0.22)]"
                  : "border-[#1E3A5F] bg-[#102440]/85 hover:border-[#3B82F6]/65 hover:bg-[#142B49]/90 hover:-translate-y-0.5"
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-[#F8FAFC] group-hover:text-[#93C5FD] transition-colors">
                    {example.title}
                  </span>
                  <ArrowUpRight className="w-3.5 h-3.5 shrink-0 text-[#60A5FA] opacity-75 group-hover:opacity-100 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform" />
                </div>
                <p className="mt-2 text-xs leading-relaxed text-[#A9BBD1]">
                  &ldquo;{example.command}&rdquo;
                </p>
              </div>

              <span className="font-mono text-[10px] text-[#60A5FA]/90">
                {example.category}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
