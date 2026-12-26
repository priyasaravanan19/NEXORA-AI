"use client";

import React, { useEffect, useState } from "react";
import { Menu, X, ArrowRight } from "lucide-react";
import { NexoraLogo } from "./NexoraLogo";

export type PlaceholderModalKind = "login" | "get-started" | null;

interface NavbarProps {
  onOpenActionModal: (kind: Exclude<PlaceholderModalKind, null>) => void;
}

const NAV_LINKS = [
  { label: "Home", href: "#home" },
  { label: "Features", href: "#features" },
  { label: "How It Works", href: "#how-it-works" },
  { label: "Technology", href: "#technology" },
];

export function Navbar({ onOpenActionModal }: NavbarProps) {
  const [scrolled, setScrolled] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [activeSection, setActiveSection] = useState<string>("#home");

  useEffect(() => {
    const handleScroll = () => {
      setScrolled(window.scrollY > 18);

      const offsets = NAV_LINKS.map((link) => {
        const el = document.querySelector(link.href);
        if (!el) return { href: link.href, top: Infinity };
        const rect = el.getBoundingClientRect();
        return { href: link.href, top: Math.abs(rect.top - 120) };
      });
      offsets.sort((a, b) => a.top - b.top);
      if (offsets[0]) {
        setActiveSection(offsets[0].href);
      }
    };

    handleScroll();
    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  const handleLinkClick = () => {
    setMobileOpen(false);
  };

  return (
    <header
      className={`fixed top-0 inset-x-0 z-50 transition-all duration-300 ${
        scrolled
          ? "bg-[#071426]/88 backdrop-blur-xl border-b border-[#1E3A5F]/90 shadow-[0_8px_32px_rgba(7,20,38,0.65)]"
          : "bg-[#071426]/65 backdrop-blur-md border-b border-[#1E3A5F]/50"
      }`}
    >
      <div className="mx-auto max-w-7xl px-5 sm:px-6 lg:px-8">
        <div className="flex h-18 items-center justify-between">
          {/* Logo */}
          <a
            href="#home"
            className="group focus:outline-none focus-visible:ring-2 focus-visible:ring-[#3B82F6] rounded-lg py-1"
            aria-label="NEXORA AI Home"
          >
            <NexoraLogo className="transition-transform duration-200 group-hover:scale-[1.02]" />
          </a>

          {/* Desktop Navigation Links */}
          <nav className="hidden md:flex items-center gap-1" aria-label="Primary">
            {NAV_LINKS.map((link) => {
              const isActive = activeSection === link.href;
              return (
                <a
                  key={link.href}
                  href={link.href}
                  className={`relative px-4 py-2 text-sm font-medium rounded-lg transition-all duration-200 ${
                    isActive
                      ? "text-[#F8FAFC] bg-[#102440]/85 border border-[#1E3A5F]"
                      : "text-[#A9BBD1] hover:text-[#F8FAFC] hover:bg-[#102440]/50 border border-transparent"
                  }`}
                >
                  {link.label}
                  {isActive && (
                    <span className="absolute bottom-1 left-1/2 -translate-x-1/2 h-[2px] w-5 rounded-full bg-[#3B82F6]" />
                  )}
                </a>
              );
            })}
          </nav>

          {/* Desktop Right Actions */}
          <div className="hidden md:flex items-center gap-3">
            <button
              type="button"
              onClick={() => onOpenActionModal("login")}
              className="px-4 py-2 text-sm font-medium text-[#A9BBD1] hover:text-[#F8FAFC] rounded-lg border border-transparent hover:border-[#1E3A5F] hover:bg-[#102440]/70 transition-all duration-200 cursor-pointer"
            >
              Login
            </button>
            <button
              type="button"
              onClick={() => onOpenActionModal("get-started")}
              className="group inline-flex items-center gap-2 px-4.5 py-2 text-sm font-semibold text-[#F8FAFC] rounded-lg bg-gradient-to-r from-[#3B82F6] to-[#2563EB] hover:from-[#60A5FA] hover:to-[#3B82F6] glow-blue-button transition-all duration-200 cursor-pointer"
            >
              Get Started
              <ArrowRight className="w-3.5 h-3.5 transition-transform duration-200 group-hover:translate-x-0.5" />
            </button>
          </div>

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            className="md:hidden inline-flex items-center justify-center p-2 rounded-lg border border-[#1E3A5F] bg-[#102440]/70 text-[#A9BBD1] hover:text-[#F8FAFC] hover:border-[#3B82F6]/60 transition-colors cursor-pointer"
            aria-label={mobileOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileOpen}
          >
            {mobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="md:hidden border-t border-[#1E3A5F] bg-[#0B1B32]/98 backdrop-blur-xl px-5 py-5 space-y-4">
          <nav className="flex flex-col space-y-1.5" aria-label="Mobile">
            {NAV_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                onClick={handleLinkClick}
                className={`px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                  activeSection === link.href
                    ? "bg-[#142B49] text-[#F8FAFC] border border-[#1E3A5F]"
                    : "text-[#A9BBD1] hover:text-[#F8FAFC] hover:bg-[#102440]"
                }`}
              >
                {link.label}
              </a>
            ))}
          </nav>

          <div className="pt-3 border-t border-[#1E3A5F] flex flex-col gap-2.5">
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                onOpenActionModal("login");
              }}
              className="w-full py-2.5 text-sm font-medium text-[#F8FAFC] rounded-lg border border-[#1E3A5F] bg-[#102440] hover:bg-[#142B49] transition-colors cursor-pointer"
            >
              Login
            </button>
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                onOpenActionModal("get-started");
              }}
              className="w-full py-2.5 text-sm font-semibold text-[#F8FAFC] rounded-lg bg-gradient-to-r from-[#3B82F6] to-[#2563EB] glow-blue-button transition-all cursor-pointer"
            >
              Get Started
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
