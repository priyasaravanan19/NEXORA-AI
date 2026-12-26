import React, { Suspense } from "react";
import { ModulesClient } from "@/components/modules/ModulesClient";

export default function ModulesPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#071426] text-[#F8FAFC] flex items-center justify-center p-6 text-xs text-[#A9BBD1]">
          Loading domain modules workspace...
        </div>
      }
    >
      <ModulesClient />
    </Suspense>
  );
}
