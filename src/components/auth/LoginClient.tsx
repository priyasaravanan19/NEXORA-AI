"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Lock,
  User,
  ArrowRight,
  AlertCircle,
  Loader2,
  ShieldCheck,
  ArrowLeft,
} from "lucide-react";
import { NexoraLogo } from "@/components/NexoraLogo";
import { useAuth } from "./AuthContext";
import { API_BASE_URL, getApiErrorMessage } from "@/lib/apiClient";

function resolveSafeRedirect(nextParam: string | null): string {
  if (!nextParam) return "/dashboard";
  const trimmed = nextParam.trim();
  if (trimmed.startsWith("/") && !trimmed.startsWith("//") && trimmed !== "/login") {
    return trimmed;
  }
  return "/dashboard";
}

export function LoginClient() {
  const { user, loading, login, sessionNotice, clearSessionNotice } = useAuth();
  const router = useRouter();
  const searchParams = useSearchParams();

  const nextPath = resolveSafeRedirect(searchParams.get("next"));
  const reasonParam = searchParams.get("reason");

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && user) {
      router.replace(nextPath);
    }
  }, [loading, nextPath, router, user]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    clearSessionNotice();

    if (!username.trim() || !password) {
      setErrorMsg("Enter both your username (or email) and password.");
      return;
    }

    setSubmitting(true);
    try {
      await login(username, password);
      router.replace(nextPath);
    } catch (err) {
      setErrorMsg(
        getApiErrorMessage(err, "Authentication failed. Check your credentials.")
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#071426] bg-navy-grid text-[#F8FAFC] flex flex-col justify-between p-5 sm:p-8">
      <div className="mx-auto w-full max-w-6xl flex items-center justify-between">
        <Link
          href="/"
          className="inline-flex items-center gap-2 text-xs text-[#A9BBD1] hover:text-[#F8FAFC] transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Back to Overview</span>
        </Link>
        <span className="hidden sm:inline-flex items-center gap-2 rounded-full border border-[#1E3A5F] bg-[#0B1B32] px-3 py-1 font-mono text-[11px] text-[#A9BBD1]">
          <ShieldCheck className="w-3.5 h-3.5 text-[#60A5FA]" />
          <span>Backend API: {API_BASE_URL}</span>
        </span>
      </div>

      <main className="mx-auto w-full max-w-md my-auto py-8">
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#0B1B32]/95 p-6 sm:p-8 shadow-[0_24px_80px_rgba(7,20,38,0.95)] glow-blue-soft space-y-6">
          <div className="space-y-3 text-center">
            <div className="flex justify-center">
              <NexoraLogo size="md" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-[#F8FAFC]">
                Sign in to NEXORA AI
              </h1>
              <p className="mt-1 text-xs sm:text-sm text-[#A9BBD1]">
                Authenticate with your FastAPI backend credentials to access
                orchestration, domain modules, approvals, and verification.
              </p>
            </div>
          </div>

          {(reasonParam === "expired" || sessionNotice) && !errorMsg && (
            <div
              role="status"
              className="flex items-start gap-2.5 rounded-xl border border-[#3B82F6]/45 bg-[#142B49] px-3.5 py-2.5 text-xs text-[#DBEAFE]"
            >
              <AlertCircle className="w-4 h-4 shrink-0 text-[#60A5FA] mt-0.5" />
              <span>
                {sessionNotice ||
                  "Your session expired or became invalid. Please authenticate again."}
              </span>
            </div>
          )}

          {errorMsg && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-red-400/40 bg-red-950/35 px-3.5 py-2.5 text-xs text-red-200"
            >
              <AlertCircle className="w-4 h-4 shrink-0 text-red-300 mt-0.5" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <label
                htmlFor="nexora-username"
                className="block text-xs font-medium text-[#A9BBD1]"
              >
                User ID or Institutional Email
              </label>
              <div className="relative">
                <User className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
                <input
                  id="nexora-username"
                  name="username"
                  type="text"
                  autoComplete="username"
                  required
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="e.g. coord-01 or registrar-01"
                  className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] pl-10 pr-4 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none transition-colors"
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="nexora-password"
                className="block text-xs font-medium text-[#A9BBD1]"
              >
                Password
              </label>
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-[#60A5FA]" />
                <input
                  id="nexora-password"
                  name="password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your backend password"
                  className="w-full rounded-xl border border-[#1E3A5F] bg-[#071426] pl-10 pr-4 py-2.5 text-sm text-[#F8FAFC] placeholder:text-[#A9BBD1]/55 focus:border-[#3B82F6] focus:outline-none transition-colors"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] disabled:opacity-60 px-4 py-2.5 text-sm font-semibold text-[#F8FAFC] glow-blue-button transition-all cursor-pointer"
            >
              {submitting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Authenticating...</span>
                </>
              ) : (
                <>
                  <span>Sign In</span>
                  <ArrowRight className="w-4 h-4" />
                </>
              )}
            </button>
          </form>

          <div className="rounded-xl border border-[#1E3A5F] bg-[#102440]/80 p-3.5 space-y-1.5 text-[11px] text-[#A9BBD1]">
            <div className="font-semibold text-[#F8FAFC] flex items-center gap-1.5">
              <ShieldCheck className="w-3.5 h-3.5 text-[#60A5FA]" />
              <span>Server-Authoritative RBAC</span>
            </div>
            <p className="leading-relaxed">
              Roles and permissions are issued by{" "}
              <code className="text-[#93C5FD]">/api/auth/login</code> and verified
              via <code className="text-[#93C5FD]">/api/auth/me</code>. Supported
              directory roles: STUDENT, FACULTY, COORDINATOR, ADMIN, REGISTRAR, DEAN.
            </p>
          </div>
        </div>
      </main>

      <footer className="text-center text-[11px] text-[#A9BBD1]/70">
        NEXORA AI Multi-Agent Institutional Platform · Bearer JWT Authentication
      </footer>
    </div>
  );
}
