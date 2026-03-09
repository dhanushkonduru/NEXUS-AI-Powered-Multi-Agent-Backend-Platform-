"use client";

import { useEffect, useState } from "react";
import { AGENT_COLORS, AGENT_DISPLAY_NAMES, type AgentState } from "@/lib/types";
import { formatDuration, formatTokens } from "@/lib/utils";
import { StatusBadge } from "@/components/shared/StatusBadge";

interface AgentCardProps {
  agentName: string;
  state: AgentState;
  className?: string;
}

const AGENT_ICONS: Record<string, string> = {
  research: "🔬",
  writer: "✍",
  seo: "📈",
  publisher: "🚀",
};

function LogLevelColor(level: string): string {
  if (level === "success") return "#34D399";
  if (level === "warning") return "#FCD34D";
  if (level === "error") return "#F87171";
  return "var(--text-secondary)";
}

export function AgentCard({ agentName, state, className }: AgentCardProps) {
  const colors = AGENT_COLORS[agentName] || AGENT_COLORS.orchestrator;
  const name = AGENT_DISPLAY_NAMES[agentName] || agentName;
  const status = state.status;

  const [elapsed, setElapsed] = useState("00:00");

  useEffect(() => {
    if (status !== "running" || !state.startedAt) return;

    const tick = () => {
      const ms = Date.now() - new Date(state.startedAt as string).getTime();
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
  }, [status, state.startedAt]);

  const outputText = JSON.stringify(state.output || {}).slice(0, 260);

  if (status === "pending") {
    return (
      <article
        className={className}
        style={{
          background: "var(--bg-surface)",
          border: "1px solid var(--border-subtle)",
          borderRadius: "12px",
          opacity: 0.45,
          padding: "18px 20px",
          display: "flex",
          gap: "12px",
          alignItems: "center",
        }}
      >
        <span style={{ color: "var(--text-dim)" }}>{AGENT_ICONS[agentName] || "◈"}</span>
        <span style={{ fontSize: "14px", color: "var(--text-muted)" }}>{name}</span>
        <StatusBadge status="PENDING" size="sm" className="mono" />
      </article>
    );
  }

  if (status === "running" || status === "retrying") {
    return (
      <article
        className={className}
        style={{
          background: "var(--bg-surface)",
          borderRadius: "12px",
          border: `1px solid ${colors.color}59`,
          overflow: "hidden",
          position: "relative",
          animation: "glow-pulse 2.5s ease-in-out infinite",
          boxShadow: `0 0 24px ${colors.color}2a`,
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
            height: "2px",
            background: `linear-gradient(90deg, transparent, ${colors.color}, transparent)`,
            animation: "slide-x 1.5s ease-in-out infinite",
          }}
        />

        <div
          style={{
            padding: "14px 18px",
            background: "var(--bg-elevated)",
            borderBottom: "1px solid var(--border-subtle)",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <span style={{ color: colors.color, fontSize: "16px" }}>{AGENT_ICONS[agentName] || "◈"}</span>
            <span style={{ fontSize: "14px", fontFamily: "Syne, sans-serif", fontWeight: 600 }}>{name}</span>
            <span
              style={{
                background: "rgba(59,130,246,0.15)",
                color: "#60A5FA",
                border: "1px solid rgba(59,130,246,0.3)",
                padding: "2px 8px",
                borderRadius: "999px",
                fontSize: "10px",
                fontFamily: "Syne, sans-serif",
                fontWeight: 600,
                animation: "shimmer 1.8s infinite",
              }}
            >
              RUNNING
            </span>
          </div>

          <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
            <span className="mono" style={{ fontSize: "13px", color: "var(--text-secondary)" }}>
              {elapsed}
            </span>
            <span
              style={{
                width: "14px",
                height: "14px",
                border: `2px solid ${colors.color}66`,
                borderTopColor: colors.color,
                borderRadius: "50%",
                animation: "spin 1s linear infinite",
              }}
            />
          </div>
        </div>

        <div style={{ padding: "14px 18px" }}>
          <div>
            <p className="section-label" style={{ color: "var(--text-dim)", marginBottom: "4px" }}>INPUT</p>
            <p
              style={{
                fontSize: "12px",
                color: "var(--text-secondary)",
                display: "-webkit-box",
                WebkitLineClamp: 2,
                WebkitBoxOrient: "vertical",
                overflow: "hidden",
              }}
            >
              {typeof state.output?.input_topic === "string" ? state.output.input_topic : "Processing upstream agent output..."}
            </p>
          </div>

          <div style={{ marginTop: "8px", display: "flex", justifyContent: "space-between" }}>
            <span className="section-label" style={{ color: "var(--text-dim)" }}>TOKENS</span>
            <span className="mono" style={{ fontSize: "13px", color: "var(--text-secondary)" }}>
              {formatTokens(state.tokens_used || 0)}
            </span>
          </div>

          <div
            style={{
              marginTop: "10px",
              background: "var(--bg-canvas)",
              borderRadius: "8px",
              padding: "10px 12px",
              height: "148px",
              overflowY: "auto",
              fontFamily: "JetBrains Mono, monospace",
              fontSize: "11px",
              lineHeight: 1.7,
            }}
          >
            {state.logs.map((log, idx) => {
              const time = new Date(log.timestamp).toLocaleTimeString("en-US", {
                hour12: false,
                hour: "2-digit",
                minute: "2-digit",
                second: "2-digit",
              });
              return (
                <div key={`${log.timestamp}-${idx}`} className="log-line" style={{ display: "flex", gap: "10px" }}>
                  <span style={{ color: "var(--text-dim)", minWidth: "68px" }}>{time}</span>
                  <span style={{ color: LogLevelColor(log.level) }}>{log.message}</span>
                </div>
              );
            })}
          </div>
        </div>
      </article>
    );
  }

  if (status === "failed") {
    return (
      <article
        className={className}
        style={{
          border: "1px solid rgba(239,68,68,0.4)",
          borderRadius: "12px",
          background: "var(--bg-surface)",
          boxShadow: "0 0 20px rgba(239,68,68,0.08)",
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
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <span style={{ color: colors.color }}>{AGENT_ICONS[agentName] || "◈"}</span>
            <span style={{ fontFamily: "Syne, sans-serif", fontWeight: 600, fontSize: "14px" }}>{name}</span>
            <StatusBadge status="FAILED" size="sm" />
          </div>
        </header>

        <div style={{ padding: "14px 18px" }}>
          <div
            style={{
              background: "rgba(239,68,68,0.08)",
              border: "1px solid rgba(239,68,68,0.2)",
              borderRadius: "8px",
              padding: "12px",
              display: "flex",
              alignItems: "flex-start",
              gap: "8px",
            }}
          >
            <span style={{ color: "#F87171", fontSize: "14px" }}>⚠</span>
            <span style={{ fontSize: "12px", color: "#FCA5A5" }}>{state.error || "Agent failed to complete."}</span>
          </div>
        </div>
      </article>
    );
  }

  return (
    <article
      className={className}
      style={{
        border: `1px solid ${colors.color}40`,
        borderRadius: "12px",
        background: "var(--bg-surface)",
        overflow: "hidden",
      }}
    >
      <header
        style={{
          padding: "14px 18px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
          <span style={{ color: colors.color }}>{AGENT_ICONS[agentName] || "◈"}</span>
          <span style={{ fontFamily: "Syne, sans-serif", fontWeight: 600, fontSize: "14px" }}>{name}</span>
          <StatusBadge status="COMPLETED" size="sm" pulse={false} />
        </div>
        <div style={{ display: "flex", gap: "12px" }}>
          <span className="mono" style={{ fontSize: "12px", color: "var(--text-secondary)" }}>
            {formatDuration(state.duration_ms || 0)}
          </span>
          <span className="mono" style={{ fontSize: "12px", color: "var(--text-secondary)" }}>
            {formatTokens(state.tokens_used || 0)} tok
          </span>
        </div>
      </header>

      <div
        style={{
          borderTop: "1px solid var(--border-subtle)",
          borderBottom: "1px solid var(--border-subtle)",
          padding: "12px 18px",
          display: "grid",
          gridTemplateColumns: "repeat(3, minmax(0, 1fr))",
          gap: "12px",
        }}
      >
        <Metric label="Quality Score" value={(state.quality_score ?? 0).toFixed(2)} color={(state.quality_score ?? 0) >= 0.8 ? "#34D399" : (state.quality_score ?? 0) >= 0.6 ? "#FBBF24" : "#F87171"} />
        <Metric label="Input Tokens" value={formatTokens(Math.floor((state.tokens_used || 0) * 0.45))} />
        <Metric label="Output Tokens" value={formatTokens(Math.floor((state.tokens_used || 0) * 0.55))} />
      </div>

      <div style={{ padding: "14px 18px" }}>
        <p className="section-label" style={{ color: "var(--text-dim)", marginBottom: "6px" }}>OUTPUT</p>
        <p
          style={{
            fontSize: "12px",
            color: "var(--text-secondary)",
            lineHeight: 1.6,
            display: "-webkit-box",
            WebkitLineClamp: 3,
            WebkitBoxOrient: "vertical",
            overflow: "hidden",
          }}
        >
          {outputText || "No output preview available."}
        </p>
        <span style={{ fontSize: "11px", color: colors.color }}>View full output →</span>
      </div>

      <div
        style={{
          borderTop: "1px solid var(--border-subtle)",
          padding: "10px 18px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <span style={{ fontSize: "11px", color: "var(--text-dim)" }}>LOGS {state.logs.length} entries</span>
        <span style={{ color: "var(--text-muted)", fontSize: "12px" }}>▾</span>
      </div>
    </article>
  );
}

function Metric({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div style={{ textAlign: "center" }}>
      <div className="mono" style={{ fontSize: "18px", fontWeight: 500, color: color || "var(--text-primary)" }}>
        {value}
      </div>
      <div className="section-label" style={{ marginTop: "4px" }}>{label}</div>
    </div>
  );
}
