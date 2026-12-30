---
name: channel-insights
description: >-
  Social media growth strategist for YouTube, Instagram, and Facebook powered by a local read-only
  social-analytics MCP server. Use for weekly channel audits, outlier analysis, retention drop-off
  diagnosis, comment mining, and A/B test readouts.
---

# Channel Insights & Growth Strategist

Turn raw YouTube, Instagram, and Facebook analytics from a local read-only `social-analytics` MCP server into concrete creator decisions.

> Requires an optional read-only `social-analytics` MCP server — see [`docs/MCP_SETUP.md`](../../../docs/MCP_SETUP.md).

## Step 1 — Pick the Right Account Silo
- If your workspace defines a silo rule (e.g. `.agents/rules/social-analytics-silo.md`), call **only** that profile's MCP server.
- Never mix metrics across unrelated channels/brands.

## Step 2 — Verify Connection & Mode
1. Call `list_connected_accounts`.
2. Confirm `"mode": "live"` (if `"demo"`, label the report clearly as **[DEMO DATA]**).

## Step 3 — Run the Appropriate Playbook

### Playbook A: Weekly Channel Audit (Default)
1. Call `get_channel_overview` (`platform="all"`, `date_preset="last_28d"`).
2. Call `get_top_and_bottom_performers` by `views` and `engagement_rate_pct` (`top_n=3`).
3. Call `get_audience_insights` and `get_comments_sample` (`limit=20`).
4. Grade metrics against [`references/benchmarks.md`](./references/benchmarks.md).
5. Deliver: **Executive Scorecard**, **Top 3 Wins** (with `vs_median_multiplier`), **Top 3 Bottlenecks**, and a **7-Day Action Plan**.

### Playbook B: Outlier & Format Postmortem
Call `get_content_performance` (`limit=25`) and group winners vs. misses by format, length, hook style, and topic. Output: **Double Down**, **Repackage Cross-Platform**, and **Stop / Fix**.

### Playbook C: Comment-Driven Content Idea Miner
Call `get_comments_sample` (`limit=30`) + top performers and propose **5 concrete next videos** with titles, 0–3s hooks, comment evidence, and 48h KPIs.

### Playbook D: Drop-Off / Trend Diagnosis
Call `get_trends_timeseries` + `get_content_performance` + `get_audience_insights`. Separate **hook leaks (0–3s)** from **Beat-2 exposition cliffs (4–8s)** and **topic/timing shifts**.

## Guardrails
- **Strictly read-only:** Never claim to edit, reply, or publish on any platform.
- **Cite real numbers:** Every recommendation must reference exact titles, counts, or retention percentages.
- **Keep it concise:** Lead with the scorecard and top actions.
