"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AGENT_COLORS } from "@/lib/types";

interface ActiveRun {
  id: string;
  topic: string;
  currentAgent: string;
  agents: string[];
  startedAt: string;
}

interface ActiveRunsPanelProps {
  runs: ActiveRun[];
}

function Elapsed({ startedAt }: { startedAt: string }) {
  const [elapsed, setElapsed] = useState("00:00");

  useEffect(() => {
    const tick = () => {
      const ms = Date.now() - new Date(startedAt).getTime();
      const s = Math.max(0, Math.floor(ms / 1000));
      const m = Math.floor(s / 60)
        .toString()
        .padStart(2, "0");
      const sec = (s % 60).toString().padStart(2, "0");
      setElapsed(`${m}:${sec}`);
    };

    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [startedAt]);

  return (
    <span className="mono" style={{ fontSize: "12px", color: "var(--text-secondary)" }}>
      {elapsed}
    </span>
  );
}

export function ActiveRunsPanel({ runs }: ActiveRunsPanelProps) {
  return (
    <section
      style={{
        background: "var(--bg-surface)",
        border: "1px solid var(--border-default)",
        borderRadius: "12px",
        padding: 0,
        overflow: "hidden",
      }}
    >
      <header
        style={{
          padding: "14px 18px",
          borderBottom: "1px solid var(--border-subtle)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <span className="section-label">Active Runs</span>
          <span
            className="mono"
            style={{
              background: "rgba(59,130,246,0.12)",
              color: "#60A5FA",
              border: "1px solid rgba(59,130,246,0.25)",
              borderRadius: "999px",
              padding: "2px 8px",
              fontSize: "10px",
            }}
          >
            {runs.length} runs
          </span>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: "6px" }}>
          <span
            style={{
              width: "7px",
              height: "7px",
              borderRadius: "50%",
              background: "#10B981",
              boxShadow: "0 0 8px rgba(16,185,129,0.55)",
              position: "relative",
              display: "inline-block",
            }}
          >
            <span
              style={{
                position: "absolute",
                inset: 0,
                borderRadius: "50%",
                background: "#10B981",
                animation: "ping 1.8s cubic-bezier(0,0,0.2,1) infinite",
              }}
            />
          </span>
          <span className="mono" style={{ fontSize: "10px", color: "#34D399" }}>
            LIVE
          </span>
        </div>
      </header>

      <div style={{ padding: "12px" }}>
        {runs.length === 0 ? (
          <div style={{ padding: "40px 0", textAlign: "center" }}>
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75" style={{ color: "var(--text-muted)", marginBottom: "8px" }}>
              <path d="M22 12h-4l-3 9L9 3l-3 9H2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
            <div style={{ fontSize: "13px", color: "var(--text-secondary)" }}>No active runs</div>
            <div style={{ fontSize: "11px", color: "var(--text-muted)", marginTop: "4px" }}>Trigger a pipeline →</div>
          </div>
        ) : (
          runs.map((run) => {
            const currentIndex = Math.max(0, run.agents.indexOf(run.currentAgent));
            return (
              <Link
                key={run.id}
                href={`/runs/${run.id}`}
                style={{
                  display: "block",
                  padding: "10px 12px",
                  borderRadius: "8px",
                  border: "1px solid var(--border-subtle)",
                  marginBottom: "8px",
                  cursor: "pointer",
                  transition: "all 150ms",
                }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.borderColor = "var(--border-default)";
                  e.currentTarget.style.background = "var(--bg-elevated)";
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.borderColor = "var(--border-subtle)";
                  e.currentTarget.style.background = "transparent";
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", gap: "10px" }}>
                  <span
                    style={{
                      fontSize: "13px",
                      color: "var(--text-primary)",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                      maxWidth: "40ch",
                    }}
                  >
                    {run.topic}
                  </span>
                  <Elapsed startedAt={run.startedAt} />
                </div>

                <div style={{ marginTop: "8px", display: "flex", gap: "6px" }}>
                  {run.agents.map((agent, index) => {
                    const color = AGENT_COLORS[agent]?.color ?? "var(--blue)";
                    const isComplete = index < currentIndex;
                    const isActive = index === currentIndex;

                    return (
                      <span
                        key={agent}
                        style={{
                          height: "4px",
                          borderRadius: "2px",
                          flex: 1,
                          background: isComplete || isActive ? color : "var(--bg-overlay)",
                          animation: isActive ? "shimmer 1.8s infinite" : undefined,
                        }}
                      />
                    );
                  })}
                </div>

                <div style={{ marginTop: "6px", display: "flex", gap: "6px" }}>
                  {run.agents.map((agent) => (
                    <span key={agent} style={{ flex: 1, fontSize: "9px", color: "var(--text-dim)", textTransform: "uppercase" }}>
                      {agent}
                    </span>
                  ))}
                </div>
              </Link>
            );
          })
        )}
      </div>
    </section>
  );
}
