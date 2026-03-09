"use client";

interface StatCardProps {
  label: string;
  value: string;
  trendText: string;
  trend: "up" | "down" | "bad";
  color: string;
  sparkData: number[];
}

function Sparkline({ data, color }: { data: number[]; color: string }) {
  if (data.length < 2) return null;

  const width = 72;
  const height = 32;
  const min = Math.min(...data);
  const max = Math.max(...data);
  const range = max - min || 1;

  const points = data
    .map((value, i) => {
      const x = (i / (data.length - 1)) * width;
      const y = height - ((value - min) / range) * (height - 4) - 2;
      return `${x},${y}`;
    })
    .join(" ");

  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`}>
      <polyline fill="none" stroke={color} strokeWidth="1.75" points={points} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function StatCard({ label, value, trendText, trend, color, sparkData }: StatCardProps) {
  const trendColor = trend === "bad" ? "#F87171" : "#34D399";
  const trendIcon = trend === "bad" ? "↓" : trend === "down" ? "↓" : "↑";

  return (
    <div
      style={{
        background: "var(--bg-surface)",
        border: "1px solid var(--border-default)",
        borderRadius: "12px",
        padding: "20px",
        position: "relative",
        overflow: "hidden",
        width: "100%",
      }}
    >
      <div
        style={{
          position: "absolute",
          top: "-20px",
          right: "-20px",
          width: "80px",
          height: "80px",
          borderRadius: "50%",
          background: color,
          filter: "blur(40px)",
          opacity: 0.06,
          pointerEvents: "none",
        }}
      />

      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <p className="section-label" style={{ margin: 0 }}>{label}</p>
        <Sparkline data={sparkData} color={color} />
      </div>

      <p
        className="mono"
        style={{
          marginTop: "12px",
          marginBottom: "4px",
          fontFamily: "Syne, sans-serif",
          fontSize: "30px",
          fontWeight: 700,
          color: "var(--text-primary)",
          fontVariantNumeric: "tabular-nums",
        }}
      >
        {value}
      </p>

      <div style={{ display: "flex", alignItems: "center", gap: "6px", fontSize: "12px", color: trendColor }}>
        <span className="mono">{trendIcon}</span>
        <span>{trendText}</span>
      </div>
    </div>
  );
}
