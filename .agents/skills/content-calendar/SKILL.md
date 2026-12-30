---
name: content-calendar
description: >-
  Creator content calendar scheduler powered by any compatible google-calendar MCP server.
  Use when scheduling videos/posts, adding 15-minute publishing slots with full Social Media Kits,
  rescheduling uploads, or checking upcoming publishing slots across channels.
---

# Content Calendar & Social Media Kit Scheduler

Schedule conflict-free **15-minute publishing slots** packed with ready-to-paste **Social Media Kits** on Google Calendar across your channels.

> Requires an optional `google-calendar` MCP server — see [`docs/MCP_SETUP.md`](../../../docs/MCP_SETUP.md).

## Step 1 — Check Connection & Upcoming Conflicts
1. Call `gcal_status` on your `google-calendar` MCP server.
   - If `connected` is `false`, follow your MCP server's local OAuth onboarding flow.
2. Call `gcal_list_schedule` (`days_ahead=14`) to inspect upcoming slots across every channel so you never double-book the same window.
3. If choosing a slot dynamically, call `gcal_find_free_slots(date="YYYY-MM-DD", duration_minutes=15)`.
   - If a `social-analytics` MCP server is connected, check `get_audience_insights` for peak active hours first.

## Step 2 — Assemble the Complete Social Media Kit
Prepare every field (see `templates/social_kit.example.md`):
- `channel`: Brand / channel name
- `platforms`: e.g. `["YouTube", "Instagram", "Facebook"]`
- `content_format`: e.g. `"Short"`, `"Reel"`, `"Long-form Video"`, `"Carousel"`
- `title`: Final title (linted via `pipeline/title.py`)
- `hook`: First 0–3 second hook line
- `caption`: Ready-to-paste caption / description
- `hashtags`: Clean list of `3–5` topical + brand hashtags
- `asset_path` / `thumbnail_path`: Paths inside `export/`
- `pinned_comment`: Easy-to-answer binary/topic question
- `duration_minutes`: Default **`15`**

## Step 3 — Book (or Reschedule) & Return Link
- Call `gcal_schedule_content_slot` (or `gcal_update_or_reschedule_slot` / `gcal_delete_slot`).
- Flag any `overlap_warnings` immediately and offer to reschedule.
- Return the clickable `html_link` for instant review.
