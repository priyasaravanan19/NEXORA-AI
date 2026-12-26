import React from "react";
import { NexoraLogo } from "./NexoraLogo";

const FOOTER_LINKS = [
  { label: "Home", href: "#home" },
  { label: "Live Preview", href: "#live-preview" },
  { label: "Features", href: "#features" },
  { label: "How It Works", href: "#how-it-works" },
  { label: "Technology", href: "#technology" },
];

export function Footer() {
  return (
    <footer className="bg-[#071426] border-t border-[#1E3A5F]/85">
      <div className="mx-auto max-w-7xl px-5 sm:px-6 lg:px-8 py-12 lg:py-14">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-8">
          {/* Brand & Short Description */}
          <div className="max-w-md">
            <a
              href="#home"
              className="inline-block focus:outline-none focus-visible:ring-2 focus-visible:ring-[#3B82F6] rounded-lg"
            >
              <NexoraLogo size="md" />
            </a>
            <p className="mt-3 text-sm leading-relaxed text-[#A9BBD1]">
              Transform Natural Language into Intelligent Autonomous Workflows.
              Coordinated multi-agent automation built with risk intelligence
              and human-in-the-loop control.
            </p>
          </div>

          {/* Navigation Links */}
          <nav
            className="flex flex-wrap items-center gap-x-6 gap-y-2"
            aria-label="Footer"
          >
            {FOOTER_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                className="text-sm font-medium text-[#A9BBD1] hover:text-[#60A5FA] transition-colors"
              >
                {link.label}
              </a>
            ))}
          </nav>
        </div>

        <div className="mt-10 pt-6 border-t border-[#1E3A5F]/65 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 text-xs text-[#A9BBD1]/85">
          <p>&copy; 2026 NEXORA AI. All rights reserved.</p>
          <p className="font-mono text-[11px] text-[#60A5FA]/80">
            TEXT-BASED MULTI-AGENT WORKFLOW PLATFORM
          </p>
        </div>
      </div>
    </footer>
  );
}
