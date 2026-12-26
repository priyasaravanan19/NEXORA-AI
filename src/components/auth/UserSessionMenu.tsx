"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { LogOut, ShieldCheck, User, ChevronDown } from "lucide-react";
import { useAuth } from "./AuthContext";

export function UserSessionMenu() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const [open, setOpen] = useState(false);

  if (!user) {
    return (
      <Link
        href="/login"
        className="inline-flex items-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#102440] hover:border-[#3B82F6]/60 px-3 py-1.5 text-xs font-medium text-[#F8FAFC] transition-colors"
      >
        <User className="w-3.5 h-3.5 text-[#60A5FA]" />
        <span>Sign In</span>
      </Link>
    );
  }

  const handleLogout = () => {
    setOpen(false);
    logout();
    router.replace("/login");
  };

  const initials = (user.name || user.user_id || "NX")
    .split(/[\s-]+/)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() || "")
    .join("") || "NX";

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        className="flex items-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#102440] hover:border-[#3B82F6]/60 hover:bg-[#142B49] px-2.5 py-1.5 text-xs transition-colors cursor-pointer"
        aria-label="Account menu"
        aria-expanded={open}
      >
        <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-[#142B49] border border-[#3B82F6]/50 font-mono text-[10px] font-bold text-[#93C5FD]">
          {initials}
        </span>
        <div className="hidden sm:block text-left leading-tight">
          <div className="font-medium text-[#F8FAFC] max-w-[110px] truncate">
            {user.name || user.user_id}
          </div>
          <div className="font-mono text-[10px] text-[#60A5FA]">{user.role}</div>
        </div>
        <ChevronDown className="w-3.5 h-3.5 text-[#A9BBD1]" />
      </button>

      {open && (
        <div className="absolute right-0 mt-2 w-64 rounded-2xl border border-[#1E3A5F] bg-[#0B1B32] p-3.5 shadow-[0_20px_50px_rgba(7,20,38,0.95)] z-50 space-y-3">
          <div className="border-b border-[#1E3A5F]/80 pb-2.5">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-[#F8FAFC] truncate">
                {user.name || user.user_id}
              </span>
              <span className="rounded-full border border-[#3B82F6]/50 bg-[#142B49] px-2 py-0.5 font-mono text-[10px] text-[#60A5FA]">
                {user.role}
              </span>
            </div>
            <p className="mt-1 font-mono text-[11px] text-[#A9BBD1] truncate">
              ID: {user.user_id}
            </p>
            {user.email && (
              <p className="text-[11px] text-[#A9BBD1]/80 truncate">
                {user.email}
              </p>
            )}
          </div>

          <div className="flex items-center gap-1.5 text-[11px] text-[#A9BBD1]">
            <ShieldCheck className="w-3.5 h-3.5 text-[#60A5FA] shrink-0" />
            <span>
              {user.permissions.length} backend-verified permissions
            </span>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-[#1E3A5F] bg-[#102440] hover:border-[#3B82F6]/60 hover:bg-[#142B49] px-3 py-2 text-xs font-semibold text-[#F8FAFC] transition-colors cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5 text-[#60A5FA]" />
            <span>Sign Out</span>
          </button>
        </div>
      )}
    </div>
  );
}
