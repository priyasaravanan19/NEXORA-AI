"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Lock, Loader2, ShieldAlert, ArrowLeft } from "lucide-react";
import { useAuth } from "./AuthContext";

interface AuthGuardProps {
  children: React.ReactNode;
  requiredAnyPermissions?: string[];
}

export function AuthGuard({
  children,
  requiredAnyPermissions,
}: AuthGuardProps) {
  const { user, loading, hasAnyPermission, sessionNotice } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (!loading && !user) {
      const target = pathname && pathname !== "/login" ? pathname : "/dashboard";
      const reason = sessionNotice ? "&reason=expired" : "";
      router.replace(`/login?next=${encodeURIComponent(target)}${reason}`);
    }
  }, [loading, pathname, router, sessionNotice, user]);

  if (loading) {
    return (
      <div className="min-h-screen bg-[#071426] text-[#F8FAFC] flex items-center justify-center p-6">
        <div className="rounded-2xl border border-[#1E3A5F] bg-[#102440] px-7 py-6 flex items-center gap-3.5 shadow-[0_18px_50px_rgba(7,20,38,0.85)]">
          <Loader2 className="w-5 h-5 text-[#60A5FA] animate-spin shrink-0" />
          <div>
            <p className="text-sm font-semibold text-[#F8FAFC]">
              Verifying backend session...
            </p>
            <p className="text-xs text-[#A9BBD1] mt-0.5">
              Checking authoritative credentials via /api/auth/me
            </p>
          </div>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-[#071426] text-[#F8FAFC] flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-2xl border border-[#1E3A5F] bg-[#102440] p-6 text-center space-y-4">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-[#1E3A5F] bg-[#0B1B32] text-[#60A5FA]">
            <Lock className="w-5 h-5" />
          </div>
          <div>
            <h1 className="text-lg font-bold text-[#F8FAFC]">
              Authentication Required
            </h1>
            <p className="mt-1 text-xs text-[#A9BBD1]">
              {sessionNotice ||
                "Redirecting you to the NEXORA AI sign-in page..."}
            </p>
          </div>
          <Link
            href={`/login?next=${encodeURIComponent(pathname || "/dashboard")}`}
            className="inline-flex items-center justify-center rounded-xl bg-gradient-to-r from-[#3B82F6] to-[#2563EB] px-4 py-2 text-xs font-semibold text-[#F8FAFC]"
          >
            Go to Login
          </Link>
        </div>
      </div>
    );
  }

  if (
    requiredAnyPermissions &&
    requiredAnyPermissions.length > 0 &&
    !hasAnyPermission(requiredAnyPermissions)
  ) {
    return (
      <div className="min-h-screen bg-[#071426] text-[#F8FAFC] flex items-center justify-center p-6">
        <div className="max-w-lg w-full rounded-2xl border border-[#1E3A5F] bg-[#102440] p-6 sm:p-7 space-y-4">
          <div className="flex items-start gap-3.5">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[#3B82F6]/45 bg-[#142B49] text-[#60A5FA]">
              <ShieldAlert className="w-5 h-5" />
            </span>
            <div>
              <h1 className="text-lg font-bold text-[#F8FAFC]">
                Access Restricted by Backend RBAC
              </h1>
              <p className="mt-1 text-xs leading-relaxed text-[#A9BBD1]">
                Signed in as{" "}
                <span className="font-mono text-[#F8FAFC]">{user.user_id}</span>{" "}
                (<span className="font-mono text-[#60A5FA]">{user.role}</span>).
                Your account lacks the required backend permissions for this
                section ({requiredAnyPermissions.join(", ")}).
              </p>
            </div>
          </div>

          <div className="flex items-center justify-end gap-2.5 pt-2">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#0B1B32] hover:border-[#3B82F6]/60 px-4 py-2 text-xs font-medium text-[#F8FAFC] transition-colors"
            >
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Return to Dashboard</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return <>{children}</>;
}
