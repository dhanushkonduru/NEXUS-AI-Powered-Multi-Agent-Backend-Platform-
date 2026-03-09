"use client";

import Link from "next/link";
import type { RunStatus } from "@/lib/types";
import { formatDuration, formatTokens, timeAgo } from "@/lib/utils";
import { StatusBadge } from "@/components/shared/StatusBadge";

interface RecentRun {
  id: string;
  topic?: string;
  pipeline?: string;
  status: RunStatus;
  agents?: string[];
  duration_ms: number;
  tokens: number;
  quality?: number;
  created_at: string;
}

interface RecentRunsTableProps {
  runs: RecentRun[];
}

function qualityColor(score: number) {
  if (score >= 0.8) return "#34D399";
  if (score >= 0.6) return "#FBBF24";
  return "#F87171";
}

export function RecentRunsTable({ runs }: RecentRunsTableProps) {
  return (
    <section
      style={{
        background: "var(--bg-surface)",
        border: "1px solid var(--border-default)",
        borderRadius: "12px",
        overflow: "hidden",
      }}
    >
      <div
        style={{
          padding: "12px 20px",
          borderBottom: "1px solid var(--border-subtle)",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
        }}
      >
        <span className="section-label">Recent Runs</span>
        <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>View all →</span>
      </div>

      <div
        style={{
          padding: "10px 20px",
          borderBottom: "1px solid var(--border-subtle)",
          display: "grid",
          gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 1fr",
          gap: "12px",
        }}
      >
        {[
          "Topic",
          "Status",
          "Duration",
          "Tokens",
          "Quality",
          "Time",
        ].map((header) => (
          <span key={header} className="section-label" style={{ color: "var(--text-dim)" }}>
            {header}
          </span>
        ))}
      </div>

      {runs.map((run) => {
        const score = run.quality ?? 0;
        const scoreColor = qualityColor(score);
        return (
          <Link
            key={run.id}
            href={`/runs/${run.id}`}
            style={{
              padding: "14px 20px",
              borderBottom: "1px solid var(--border-subtle)",
              height: "52px",
              display: "grid",
              alignItems: "center",
              gridTemplateColumns: "2fr 1fr 1fr 1fr 1fr 1fr",
              gap: "12px",
              transition: "background 150ms ease",
            }}
            onMouseEnter={(e) => {
              e.currentTarget.style.background = "var(--bg-elevated)";
            }}
            onMouseLeave={(e) => {
              e.currentTarget.style.background = "transparent";
            }}
          >
            <span
              style={{
                fontSize: "14px",
                color: "var(--text-primary)",
                overflow: "hidden",
                textOverflow: "ellipsis",
                whiteSpace: "nowrap",
                maxWidth: "300px",
              }}
            >
              {run.topic || "Untitled run"}
            </span>
            <StatusBadge status={run.status} size="sm" pulse={run.status === "RUNNING"} />
            <span className="mono" style={{ fontSize: "13px", color: "var(--text-secondary)" }}>
              {run.duration_ms > 0 ? formatDuration(run.duration_ms) : "--"}
            </span>
            <span className="mono" style={{ fontSize: "13px", color: "var(--text-secondary)" }}>
              {run.tokens > 0 ? formatTokens(run.tokens) : "--"}
            </span>
            <span>
              {run.quality != null ? (
                <span style={{ display: "inline-flex", flexDirection: "column", gap: "4px" }}>
                  <span className="mono" style={{ fontSize: "13px", color: scoreColor }}>
                    {run.quality.toFixed(2)}
                  </span>
                  <span style={{ width: "48px", height: "3px", borderRadius: "2px", background: "var(--bg-overlay)" }}>
                    <span
                      style={{
                        display: "block",
                        width: `${Math.max(3, score * 48)}px`,
                        height: "3px",
                        borderRadius: "2px",
                        background: scoreColor,
                      }}
                    />
                  </span>
                </span>
              ) : (
                <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>--</span>
              )}
            </span>
            <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>{timeAgo(run.created_at)}</span>
          </Link>
        );
      })}
    </section>
  );
}
