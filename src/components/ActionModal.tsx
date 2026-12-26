"use client";

import React, { useEffect } from "react";
import { X, ArrowRight, ShieldCheck, Layers } from "lucide-react";
import { PlaceholderModalKind } from "./Navbar";

interface ActionModalProps {
  kind: PlaceholderModalKind;
  onClose: () => void;
}

export function ActionModal({ kind, onClose }: ActionModalProps) {
  useEffect(() => {
    if (!kind) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [kind, onClose]);

  if (!kind) return null;

  const isLogin = kind === "login";

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-[#071426]/80 backdrop-blur-md"
      role="dialog"
      aria-modal="true"
      aria-labelledby="nexora-modal-title"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-md rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-6 sm:p-7 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft"
        onClick={(e) => e.stopPropagation()}
      >
        <button
          type="button"
          onClick={onClose}
          className="absolute top-4 right-4 flex h-8 w-8 items-center justify-center rounded-lg border border-[#1E3A5F] bg-[#102440] text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/65 transition-colors cursor-pointer"
          aria-label="Close modal"
        >
          <X className="w-4 h-4" />
        </button>

        <div className="inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#102440] px-3 py-1">
          <span className="h-1.5 w-1.5 rounded-full bg-[#60A5FA]" />
          <span className="font-mono text-[10px] tracking-wider text-[#60A5FA] uppercase">
            {isLogin ? "Next-Step Placeholder · /login" : "Next-Step Placeholder · /workspace"}
          </span>
        </div>

        <div className="mt-5 flex items-center gap-3">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#142B49] text-[#60A5FA]">
            {isLogin ? (
              <ShieldCheck className="w-5 h-5" />
            ) : (
              <Layers className="w-5 h-5" />
            )}
          </div>
          <h3
            id="nexora-modal-title"
            className="text-xl font-bold text-[#F8FAFC]"
          >
            {isLogin ? "Authentication Portal" : "Launch NEXORA AI Workspace"}
          </h3>
        </div>

        <p className="mt-4 text-sm leading-relaxed text-[#A9BBD1]">
          {isLogin
            ? "The dedicated authentication portal and role-based approval sign-in will be introduced in the next phase of NEXORA AI. No mock authentication is simulated on the homepage."
            : "The interactive multi-agent command workspace and backend orchestration APIs will be connected in the upcoming build phase. You can preview the live workflow pipeline directly below."}
        </p>

        <div className="mt-6 flex flex-col sm:flex-row items-center gap-3">
          <a
            href="#live-preview"
            onClick={onClose}
            className="w-full sm:w-auto flex-1 inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] px-4 py-2.5 text-sm font-semibold text-[#F8FAFC] glow-blue-button transition-all"
          >
            Inspect Live Workflow Preview
            <ArrowRight className="w-4 h-4" />
          </a>
          <button
            type="button"
            onClick={onClose}
            className="w-full sm:w-auto rounded-xl border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] px-4 py-2.5 text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors cursor-pointer"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
