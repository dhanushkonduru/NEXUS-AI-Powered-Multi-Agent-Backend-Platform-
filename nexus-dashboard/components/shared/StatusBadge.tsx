"use client";

import { cn } from "@/lib/utils";

type BadgeStatus = string;

interface StatusBadgeProps {
  status: BadgeStatus;
  size?: "sm" | "md" | "lg";
  pulse?: boolean;
  className?: string;
}

const STYLE_MAP: Record<string, { bg: string; text: string; border: string }> = {
  RUNNING: {
    bg: "rgba(59,130,246,0.12)",
    text: "#60A5FA",
    border: "rgba(59,130,246,0.25)",
  },
  COMPLETED: {
    bg: "rgba(16,185,129,0.12)",
    text: "#34D399",
    border: "rgba(16,185,129,0.25)",
  },
  FAILED: {
    bg: "rgba(239,68,68,0.12)",
    text: "#F87171",
    border: "rgba(239,68,68,0.25)",
  },
  QUEUED: {
    bg: "rgba(100,116,139,0.12)",
    text: "#94A3B8",
    border: "rgba(100,116,139,0.25)",
  },
  PENDING: {
    bg: "rgba(100,116,139,0.12)",
    text: "#94A3B8",
    border: "rgba(100,116,139,0.25)",
  },
};

const SIZE_MAP = {
  sm: { fontSize: "9px", padding: "2px 8px", dot: "5px" },
  md: { fontSize: "10px", padding: "3px 10px", dot: "6px" },
  lg: { fontSize: "11px", padding: "4px 12px", dot: "6px" },
};

export function StatusBadge({ status, size = "md", pulse, className }: StatusBadgeProps) {
  const upper = status.toUpperCase();
  const style = STYLE_MAP[upper] ?? STYLE_MAP.QUEUED;
  const sz = SIZE_MAP[size];
  const showPulse = pulse ?? upper === "RUNNING";

  return (
    <span
      className={cn("mono", className)}
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: "6px",
        borderRadius: "999px",
        border: `1px solid ${style.border}`,
        background: style.bg,
        color: style.text,
        fontFamily: "Syne, sans-serif",
        fontSize: sz.fontSize,
        fontWeight: 600,
        letterSpacing: "0.08em",
        textTransform: "uppercase",
        padding: sz.padding,
        lineHeight: 1,
      }}
    >
      <span
        style={{
          width: sz.dot,
          height: sz.dot,
          borderRadius: "50%",
          background: style.text,
          position: "relative",
          display: "inline-block",
        }}
      >
        {showPulse && (
          <span
            style={{
              position: "absolute",
              inset: 0,
              borderRadius: "50%",
              background: style.text,
              animation: "ping 1.6s cubic-bezier(0,0,0.2,1) infinite",
            }}
          />
        )}
      </span>
      {upper}
    </span>
  );
}
