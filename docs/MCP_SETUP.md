# Optional MCP Setup — Calendar & Social Analytics Skills

The core 3-folder video pipeline (`reference/`, `input/`, `export/` + script/hook checkers) works **100% standalone** with zero external accounts.

If you use an MCP-compatible AI coding assistant (e.g., Antigravity, Claude Code, Claude Desktop), the three skills under [`.agents/skills/`](../.agents/skills) automate the full post-render workflow:

| Skill | Works Standalone? | Optional MCP Server |
|---|---|---|
| [`hook-check`](../.agents/skills/hook-check/SKILL.md) | **Yes** (`pipeline/hook_scorer.py` + FFmpeg) | None required |
| [`content-calendar`](../.agents/skills/content-calendar/SKILL.md) | Template works manually | Local `google-calendar` MCP (`gcal_status`, `gcal_list_schedule`, `gcal_find_free_slots`, `gcal_schedule_content_slot`, `gcal_update_or_reschedule_slot`, `gcal_delete_slot`) |
| [`channel-insights`](../.agents/skills/channel-insights/SKILL.md) | Rubrics work manually | Local read-only `social-analytics` MCP (`list_connected_accounts`, `get_channel_overview`, `get_content_performance`, `get_top_and_bottom_performers`, `get_audience_insights`, `get_trends_timeseries`, `get_comments_sample`) |

---

## Security Rules When Connecting Your Own MCPs
- **Never commit OAuth tokens, client secrets, `.env` files, or calendar/account IDs** to Git.
- Store credentials locally inside your MCP server's encrypted vault or ignored `.env`.
- If you manage multiple brands/channels, configure **separate read-only silos** and add a workspace rule (e.g., `.agents/rules/social-analytics-silo.md`) telling your agent which single MCP profile belongs to this repo.

## Minimum Google Calendar MCP Tool Contract (`content-calendar` skill)
To wire any Google Calendar MCP server to `.agents/skills/content-calendar/SKILL.md`, expose:
- `gcal_status`
- `gcal_list_calendars`
- `gcal_list_schedule` (`days_ahead`, `start_time`, `end_time`, `channel`)
- `gcal_find_free_slots` (`date`, `duration_minutes`)
- `gcal_schedule_content_slot` (`channel`, `platforms`, `content_format`, `title`, `hook`, `caption`, `hashtags`, `asset_path`, `thumbnail_path`, `pinned_comment`, `start_time`, `duration_minutes`)
- `gcal_update_or_reschedule_slot` (`event_id`, ...)
- `gcal_delete_slot` (`event_id`)

## Minimum Social Analytics MCP Tool Contract (`channel-insights` skill)
Expose read-only endpoints returning JSON:
- `list_connected_accounts`
- `get_channel_overview`
- `get_content_performance`
- `get_top_and_bottom_performers`
- `get_audience_insights`
- `get_trends_timeseries`
- `get_comments_sample`
