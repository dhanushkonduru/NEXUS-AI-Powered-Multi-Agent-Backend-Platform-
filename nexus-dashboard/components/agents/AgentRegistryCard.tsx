"use client";

import type { Agent } from "@/lib/types";
import { AGENT_COLORS } from "@/lib/types";
import { formatDuration, formatTokens } from "@/lib/utils";

interface AgentRegistryCardProps {
  agent: Agent;
}

const AGENT_ICONS: Record<string, string> = {
  research: "🔬",
  writer: "✍",
  seo: "📈",
  publisher: "🚀",
};

export function AgentRegistryCard({ agent }: AgentRegistryCardProps) {
  const color = AGENT_COLORS[agent.name]?.color || "#3B82F6";
  const success = agent.success_rate ?? 0;
  const successColor = success >= 95 ? "#34D399" : success >= 80 ? "#FBBF24" : "#F87171";

  return (
    <article
      style={{
        background: "var(--bg-surface)",
        border: "1px solid var(--border-default)",
        borderTop: `3px solid ${color}`,
        borderRadius: "12px",
        overflow: "hidden",
        transition: "transform 200ms, box-shadow 200ms, border-color 200ms",
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.transform = "translateY(-3px)";
        e.currentTarget.style.boxShadow = `0 12px 40px rgba(0,0,0,0.4), 0 0 0 1px ${color}26`;
        e.currentTarget.style.borderColor = `${color}59`;
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.transform = "translateY(0)";
        e.currentTarget.style.boxShadow = "none";
        e.currentTarget.style.borderColor = "var(--border-default)";
      }}
    >
      <header style={{ padding: "20px", display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
        <div style={{ display: "flex", gap: "12px" }}>
          <div
            style={{
              width: "38px",
              height: "38px",
              background: `${color}1f`,
              border: `1px solid ${color}40`,
              borderRadius: "10px",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              fontSize: "18px",
              color,
              flexShrink: 0,
            }}
          >
            {AGENT_ICONS[agent.name] || "◈"}
          </div>
          <div>
            <h3 style={{ fontSize: "15px", fontFamily: "Syne, sans-serif", fontWeight: 700, color: "var(--text-primary)" }}>
              {agent.display_name}
            </h3>
            <p className="mono" style={{ fontSize: "10px", color: "var(--text-muted)", marginTop: "2px" }}>
              v{agent.version}
            </p>
          </div>
        </div>

        <span
          style={{
            background: "rgba(16,185,129,0.1)",
            color: "#34D399",
            border: "1px solid rgba(16,185,129,0.25)",
            padding: "4px 10px",
            borderRadius: "999px",
            fontFamily: "Syne, sans-serif",
            fontSize: "10px",
            fontWeight: 600,
            display: "inline-flex",
            alignItems: "center",
            gap: "5px",
          }}
        >
          <span style={{ width: "5px", height: "5px", background: "#34D399", borderRadius: "50%", display: "inline-block", position: "relative" }}>
            <span
              style={{
                position: "absolute",
                inset: 0,
                background: "#34D399",
                borderRadius: "50%",
                animation: "ping 1.8s cubic-bezier(0,0,0.2,1) infinite",
              }}
            />
          </span>
          READY
        </span>
      </header>

      <div style={{ padding: "0 20px 14px", fontSize: "13px", color: "var(--text-secondary)", lineHeight: 1.65 }}>
        {agent.description}
      </div>

      <div style={{ padding: "0 20px 16px", display: "flex", gap: "24px", flexWrap: "wrap" }}>
        <div>
          <p className="section-label">Model</p>
          <p className="mono" style={{ fontSize: "12px", color: "var(--text-secondary)", marginTop: "4px" }}>
            {agent.supported_models[0] || "none"}
          </p>
        </div>
        <div>
          <p className="section-label">Tools</p>
          <div style={{ marginTop: "4px", display: "flex", gap: "4px", flexWrap: "wrap" }}>
            {agent.tools.length === 0 && (
              <span className="mono" style={{ fontSize: "10px", color: "var(--text-muted)" }}>llm-only</span>
            )}
            {agent.tools.slice(0, 4).map((tool) => (
              <span
                key={tool}
                className="mono"
                style={{
                  background: "var(--bg-elevated)",
                  border: "1px solid var(--border-default)",
                  borderRadius: "4px",
                  fontSize: "10px",
                  color: "var(--text-muted)",
                  padding: "2px 6px",
                }}
              >
                {tool}
              </span>
            ))}
          </div>
        </div>
      </div>

      <div style={{ borderTop: "1px solid var(--border-subtle)" }} />

      <div style={{ padding: "16px 20px", display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", alignItems: "center", gap: "8px" }}>
        <Stat value={agent.avg_duration_ms ? formatDuration(agent.avg_duration_ms) : "--"} label="Avg Duration" />
        <Stat value={agent.avg_tokens ? formatTokens(agent.avg_tokens) : "--"} label="Avg Tokens" />
        <Stat value={agent.total_runs.toLocaleString()} label="Total Runs" />
        <Stat value={`${success.toFixed(1)}%`} label="Success Rate" color={successColor} />
      </div>
    </article>
  );
}

function Stat({ value, label, color }: { value: string; label: string; color?: string }) {
  return (
    <div style={{ textAlign: "center" }}>
      <div className="mono" style={{ fontSize: "20px", fontWeight: 500, color: color || "var(--text-primary)", fontVariantNumeric: "tabular-nums" }}>
        {value}
      </div>
      <div className="section-label" style={{ marginTop: "4px" }}>{label}</div>
    </div>
  );
}
