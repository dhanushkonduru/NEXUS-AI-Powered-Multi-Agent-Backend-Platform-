"use client";

import { useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { runPipeline } from "@/lib/api";

const PAGE_TITLES: Record<string, string> = {
  "/dashboard": "Dashboard",
  "/pipelines": "Pipelines",
  "/runs": "Runs",
  "/agents": "Agents",
  "/settings": "Settings",
};

export function TopBar() {
  const pathname = usePathname() ?? "/dashboard";
  const router = useRouter();
  const [showQuickRun, setShowQuickRun] = useState(false);
  const [topic, setTopic] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [isConnected] = useState(true);

  const segments = pathname.split("/").filter(Boolean);
  const pageTitle =
    PAGE_TITLES[pathname] ||
    (segments[0] === "runs" && segments.length > 1
      ? "Run Details"
      : segments[0] === "pipelines" && segments.length > 1
        ? "Pipeline Details"
        : "NEXUS");

  async function handleQuickRun() {
    if (!topic.trim()) return;
    setIsRunning(true);
    try {
      const run = await runPipeline("default", { topic });
      setShowQuickRun(false);
      setTopic("");
      router.push(`/runs/${run.id}`);
    } catch {
      setShowQuickRun(false);
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <>
      <header
        style={{
          height: "56px",
          background: "var(--bg-canvas)",
          borderBottom: "1px solid var(--border-subtle)",
          padding: "0 32px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          position: "sticky",
          top: 0,
          zIndex: 50,
        }}
      >
        <div style={{ fontFamily: "Syne, sans-serif", fontSize: "15px", fontWeight: 600, color: "var(--text-primary)" }}>
          {pageTitle}
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "12px" }}>
          <button
            onClick={() => setShowQuickRun(true)}
            style={{
              background: "linear-gradient(135deg, #3B82F6 0%, #8B5CF6 100%)",
              border: "none",
              borderRadius: "8px",
              padding: "8px 16px",
              fontFamily: "Inter, sans-serif",
              fontSize: "13px",
              fontWeight: 600,
              color: "white",
              display: "flex",
              alignItems: "center",
              gap: "6px",
              cursor: "pointer",
              transition: "opacity 150ms, transform 150ms",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.opacity = "0.9";
              e.currentTarget.style.transform = "scale(1.02)";
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.opacity = "1";
              e.currentTarget.style.transform = "scale(1)";
            }}
          >
            <svg width="13" height="13" viewBox="0 0 24 24" fill="currentColor">
              <path d="M8 5v14l11-7z" />
            </svg>
            Run Pipeline
          </button>

          <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
            <span
              style={{
                width: "8px",
                height: "8px",
                borderRadius: "50%",
                background: isConnected ? "#10B981" : "#EF4444",
                position: "relative",
                display: "inline-block",
              }}
            >
              {isConnected && (
                <span
                  style={{
                    position: "absolute",
                    inset: 0,
                    borderRadius: "50%",
                    background: "#10B981",
                    animation: "ping 1.8s cubic-bezier(0,0,0.2,1) infinite",
                  }}
                />
              )}
            </span>
            <span className="mono" style={{ fontSize: "10px", color: isConnected ? "#34D399" : "#F87171" }}>
              {isConnected ? "LIVE" : "OFFLINE"}
            </span>
          </div>
        </div>
      </header>

      {showQuickRun && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 100,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            background: "rgba(0, 0, 0, 0.65)",
            backdropFilter: "blur(4px)",
          }}
        >
          <div
            style={{
              width: "100%",
              maxWidth: "460px",
              margin: "0 16px",
              borderRadius: "12px",
              border: "1px solid var(--border-default)",
              background: "var(--bg-surface)",
              padding: "18px",
            }}
          >
            <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "10px" }}>
              <h2 style={{ fontFamily: "Syne, sans-serif", fontSize: "16px", fontWeight: 700 }}>Quick Run</h2>
              <button
                onClick={() => setShowQuickRun(false)}
                style={{ background: "transparent", border: "none", color: "var(--text-muted)", cursor: "pointer" }}
              >
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75">
                  <path d="M18 6L6 18M6 6l12 12" strokeLinecap="round" strokeLinejoin="round" />
                </svg>
              </button>
            </div>
            <p style={{ fontSize: "12px", color: "var(--text-secondary)", marginBottom: "10px" }}>
              Run the default content pipeline (Research - Writer - SEO).
            </p>
            <input
              value={topic}
              onChange={(e) => setTopic(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleQuickRun()}
              placeholder="Enter a topic"
              autoFocus
              style={{
                width: "100%",
                borderRadius: "8px",
                border: "1px solid var(--border-default)",
                background: "var(--bg-base)",
                color: "var(--text-primary)",
                padding: "10px 12px",
                outline: "none",
                fontSize: "13px",
              }}
            />
            <div style={{ marginTop: "12px", display: "flex", gap: "10px" }}>
              <button
                onClick={() => setShowQuickRun(false)}
                style={{
                  flex: 1,
                  borderRadius: "8px",
                  border: "1px solid var(--border-default)",
                  background: "transparent",
                  color: "var(--text-secondary)",
                  padding: "8px 12px",
                  fontSize: "13px",
                  cursor: "pointer",
                }}
              >
                Cancel
              </button>
              <button
                onClick={handleQuickRun}
                disabled={!topic.trim() || isRunning}
                style={{
                  flex: 1,
                  borderRadius: "8px",
                  border: "none",
                  background: "linear-gradient(135deg, #3B82F6 0%, #8B5CF6 100%)",
                  color: "white",
                  padding: "8px 12px",
                  fontSize: "13px",
                  fontWeight: 600,
                  opacity: !topic.trim() || isRunning ? 0.45 : 1,
                  cursor: !topic.trim() || isRunning ? "not-allowed" : "pointer",
                }}
              >
                {isRunning ? "Starting..." : "Start Run"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
