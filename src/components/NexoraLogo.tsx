import React from "react";

interface NexoraLogoProps {
  size?: "sm" | "md" | "lg";
  showText?: boolean;
  className?: string;
}

export function NexoraLogo({
  size = "md",
  showText = true,
  className = "",
}: NexoraLogoProps) {
  const iconDimensions =
    size === "sm" ? 28 : size === "lg" ? 40 : 34;

  const textSize =
    size === "sm"
      ? "text-base"
      : size === "lg"
        ? "text-xl"
        : "text-lg";

  return (
    <span className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <svg
        width={iconDimensions}
        height={iconDimensions}
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="shrink-0"
      >
        <defs>
          <linearGradient
            id="nexora-logo-grad"
            x1="4"
            y1="4"
            x2="32"
            y2="32"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stopColor="#60A5FA" />
            <stop offset="100%" stopColor="#2563EB" />
          </linearGradient>
        </defs>
        {/* Outer precision hex-frame */}
        <path
          d="M18 2.5L31.4 10.25V25.75L18 33.5L4.6 25.75V10.25L18 2.5Z"
          fill="#0B1B32"
          stroke="#1E3A5F"
          strokeWidth="1.5"
        />
        {/* Inner orbital ring */}
        <circle
          cx="18"
          cy="18"
          r="9.25"
          stroke="url(#nexora-logo-grad)"
          strokeOpacity="0.45"
          strokeWidth="1.2"
          strokeDasharray="3 2.5"
        />
        {/* Neural orchestration crossbar */}
        <path
          d="M12.5 23V13L23.5 23V13"
          stroke="url(#nexora-logo-grad)"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        {/* Endpoint & core nodes */}
        <circle cx="12.5" cy="13" r="1.7" fill="#60A5FA" />
        <circle cx="23.5" cy="23" r="1.7" fill="#60A5FA" />
        <circle cx="18" cy="18" r="2" fill="#F8FAFC" />
      </svg>

      {showText && (
        <span className={`font-bold tracking-tight text-[#F8FAFC] ${textSize}`}>
          NEXORA{" "}
          <span className="bg-gradient-to-r from-[#60A5FA] to-[#3B82F6] bg-clip-text text-transparent">
            AI
          </span>
        </span>
      )}
    </span>
  );
}
