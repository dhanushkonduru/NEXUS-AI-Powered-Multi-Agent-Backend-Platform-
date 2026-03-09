"use client";

import { useEffect, useState } from "react";

export function StatusBar() {
  const [clock, setClock] = useState("");
  const [isConnected] = useState(true);

  useEffect(() => {
    const tick = () => {
      setClock(
        new Date().toLocaleTimeString("en-US", {
          hour12: false,
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
        })
      );
    };

    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, []);

  return (
    <footer
      className="mono"
      style={{
        height: "32px",
        background: "var(--bg-canvas)",
        borderTop: "1px solid var(--border-subtle)",
        padding: "0 24px",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        fontSize: "11px",
        color: "var(--text-muted)",
        flexShrink: 0,
      }}
    >
      <span>{isConnected ? "● Connected to nexus-api" : "✕ Disconnected"}</span>
      <span style={{ color: "var(--text-dim)" }}>⚡ 1 active run | ✦ 4 workers | NEXUS v2.0</span>
      <span>{clock}</span>
    </footer>
  );
}
