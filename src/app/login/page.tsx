import React, { Suspense } from "react";
import { LoginClient } from "@/components/auth/LoginClient";

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#071426] text-[#F8FAFC] flex items-center justify-center p-6 text-xs text-[#A9BBD1]">
          Loading sign-in form...
        </div>
      }
    >
      <LoginClient />
    </Suspense>
  );
}
