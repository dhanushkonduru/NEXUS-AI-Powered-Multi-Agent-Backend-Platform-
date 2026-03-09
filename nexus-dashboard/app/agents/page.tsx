"use client";

import { useEffect, useState } from "react";
import { getAgents } from "@/lib/api";
import type { Agent } from "@/lib/types";
import { AgentRegistryCard } from "@/components/agents/AgentRegistryCard";

const DEMO_AGENTS: Agent[] = [
  {
    name: "research",
    display_name: "Research Agent",
    description:
      "Searches and extracts relevant information from the web, then synthesizes findings into a structured research brief.",
    version: "1.0.0",
    input_schema: { topic: "string", depth: "string" },
    output_schema: { research_brief: "object", sources: "array" },
    tools: ["web_search", "content_extractor"],
    supported_models: ["gpt-4o"],
    avg_duration_ms: 12400,
    avg_tokens: 2341,
    total_runs: 1247,
    success_rate: 96.2,
  },
  {
    name: "writer",
    display_name: "Writer Agent",
    description:
      "Generates long-form structured content from research context with quality scoring and output consistency checks.",
    version: "1.0.0",
    input_schema: { research_brief: "object", style: "string" },
    output_schema: { article: "object", quality_score: "number" },
    tools: [],
    supported_models: ["gpt-4o"],
    avg_duration_ms: 28700,
    avg_tokens: 4218,
    total_runs: 1089,
    success_rate: 93.8,
  },
  {
    name: "seo",
    display_name: "SEO Agent",
    description:
      "Optimizes content for readability and search intent with keyword placement, metadata generation, and score validation.",
    version: "1.0.0",
    input_schema: { content: "string", target_keywords: "array" },
    output_schema: { optimized_content: "string", seo_score: "number" },
    tools: ["keyword_analyzer", "readability_scorer", "meta_tag_generator"],
    supported_models: ["gpt-4o"],
    avg_duration_ms: 8900,
    avg_tokens: 3102,
    total_runs: 1034,
    success_rate: 97.1,
  },
  {
    name: "publisher",
    display_name: "Publisher Agent",
    description:
      "Publishes finalized outputs to downstream systems through API, webhooks, or content storage integrations.",
    version: "1.0.0",
    input_schema: { content: "object", destination: "string" },
    output_schema: { published_url: "string", status: "string" },
    tools: ["notion_api", "webhook_client"],
    supported_models: [],
    avg_duration_ms: 2100,
    avg_tokens: 0,
    total_runs: 892,
    success_rate: 98.5,
  },
];

export default function AgentsPage() {
  const [agents, setAgents] = useState<Agent[]>(DEMO_AGENTS);

  useEffect(() => {
    async function fetchAgents() {
      try {
        const data = await getAgents();
        if (data.agents.length > 0) setAgents(data.agents);
      } catch {
        // Keep demo fallback.
      }
    }
    fetchAgents();
  }, []);

  return (
    <div>
      <div style={{ marginBottom: "24px" }}>
        <p className="section-label" style={{ marginBottom: "6px", fontSize: "10px" }}>Agent Registry</p>
        <h1 className="page-title">Agents</h1>
      </div>

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        {agents.map((agent) => (
          <AgentRegistryCard key={agent.name} agent={agent} />
        ))}
      </div>
    </div>
  );
}
