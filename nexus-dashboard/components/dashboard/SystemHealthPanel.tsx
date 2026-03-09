"use client";

interface HealthItem {
  name: string;
  status: "online" | "degraded" | "offline";
  detail: string;
}

interface SystemHealthPanelProps {
  items: HealthItem[];
}

const dotStyles = {
  online: { color: "var(--emerald)", shadow: "0 0 6px rgba(16,185,129,0.5)" },
  degraded: { color: "var(--amber)", shadow: "0 0 6px rgba(245,158,11,0.45)" },
  offline: { color: "var(--red)", shadow: "0 0 6px rgba(239,68,68,0.5)" },
};

export function SystemHealthPanel({ items }: SystemHealthPanelProps) {
  const allHealthy = items.every((item) => item.status === "online");
  const splitIndex = Math.min(4, items.length);
  const serviceItems = items.slice(0, splitIndex);
  const agentItems = items.slice(splitIndex);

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
        <span className="section-label">System Health</span>
        <span
          style={{
            background: "rgba(16,185,129,0.12)",
            color: "#34D399",
            border: "1px solid rgba(16,185,129,0.25)",
            borderRadius: "999px",
            padding: "2px 8px",
            fontFamily: "Syne, sans-serif",
            fontWeight: 600,
            fontSize: "10px",
            letterSpacing: "0.08em",
          }}
        >
          {allHealthy ? "ALL OK" : "CHECK"}
        </span>
      </header>

      <div style={{ padding: "8px 0" }}>
        {serviceItems.map((item) => (
          <HealthRow key={item.name} item={item} />
        ))}

        {agentItems.length > 0 && (
          <>
            <div style={{ borderTop: "1px solid var(--border-subtle)", margin: "4px 16px" }} />
            <div className="section-label" style={{ color: "var(--text-dim)", padding: "4px 16px" }}>
              Agents
            </div>
            {agentItems.map((item) => (
              <HealthRow key={item.name} item={item} />
            ))}
          </>
        )}
      </div>
    </section>
  );
}

function HealthRow({ item }: { item: HealthItem }) {
  const dot = dotStyles[item.status];

  return (
    <div
      style={{
        height: "36px",
        padding: "0 18px",
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        transition: "background 150ms ease",
      }}
      onMouseEnter={(e) => {
        e.currentTarget.style.background = "var(--bg-elevated)";
      }}
      onMouseLeave={(e) => {
        e.currentTarget.style.background = "transparent";
      }}
    >
      <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
        <span
          style={{
            width: "7px",
            height: "7px",
            borderRadius: "50%",
            background: dot.color,
            boxShadow: dot.shadow,
            animation: item.status === "offline" ? "ping 1.6s cubic-bezier(0,0,0.2,1) infinite" : undefined,
          }}
        />
        <span style={{ fontSize: "13px", color: "var(--text-secondary)" }}>{item.name}</span>
      </div>
      <span className="mono" style={{ fontSize: "12px", color: "var(--text-muted)" }}>
        {item.detail}
      </span>
    </div>
  );
}
