"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Navbar, PlaceholderModalKind } from "./Navbar";
import { HeroSection } from "./HeroSection";
import { LiveWorkflowPreview } from "./LiveWorkflowPreview";
import { FeaturesSection } from "./FeaturesSection";
import { HowItWorksSection } from "./HowItWorksSection";
import { TechnologySection } from "./TechnologySection";
import { CtaSection } from "./CtaSection";
import { Footer } from "./Footer";
import { ActionModal } from "./ActionModal";
import { useAuth } from "./auth/AuthContext";

export function HomePageClient() {
  const [modalKind, setModalKind] = useState<PlaceholderModalKind>(null);
  const router = useRouter();
  const { user } = useAuth();

  const handleOpenAction = (kind: PlaceholderModalKind) => {
    if (kind === "login") {
      router.push(user ? "/dashboard" : "/login");
      return;
    }
    if (kind === "get-started") {
      router.push(user ? "/dashboard" : "/login?next=%2Fdashboard");
      return;
    }
    setModalKind(kind);
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#071426] text-[#F8FAFC]">
      <Navbar onOpenActionModal={handleOpenAction} />

      <main className="flex-1">
        <HeroSection onOpenActionModal={handleOpenAction} />
        <LiveWorkflowPreview />
        <FeaturesSection />
        <HowItWorksSection />
        <TechnologySection />
        <CtaSection onOpenActionModal={handleOpenAction} />
      </main>

      <Footer />

      <ActionModal kind={modalKind} onClose={() => setModalKind(null)} />
    </div>
  );
}
