# Creator Video Pipeline

**Automated, $0 local short-form video production pipeline for YouTube Shorts, Instagram Reels, and Facebook Reels** — with built-in **pre-TTS script hook scoring**, **post-render video hook & Beat-2 cliff auditing**, **Google Calendar scheduling**, and **social analytics playbooks**.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9+-blue.svg)](https://www.python.org/)
[![Cost: $0 Local](https://img.shields.io/badge/Cost-%240%20Local-brightgreen.svg)](#prerequisites)
[![Formats: 9:16 Vertical](https://img.shields.io/badge/Format-9%3A16%20Reels%20%26%20Shorts-ff69b4.svg)](#the-3-folder-workflow)

> **Why this repo exists:** Most AI video scripts generate pretty videos that still lose 40% of viewers in the first 5 seconds. This pipeline wraps **Edge TTS + Whisper + HyperFrames + FFmpeg** between **two automated, data-calibrated quality gates** so weak hooks, slow Beat-2 cuts, black Frame-0 intros, and safety triggers are caught **before** you publish.

---

## Pipeline Overview

```mermaid
flowchart LR
    A["input/<br/>script.txt + media"] --> B["1. Script Hook Gate<br/>(script_checker.py)"]
    B -- "PASS >= 60<br/>(STRONG >= 75)" --> C["2. Voiceover<br/>(Edge TTS / Custom Audio)"]
    B -- "FIX < 60" --> X["Stop & Revise Script"]
    C --> D["3. Captions<br/>(Whisper word timestamps)"]
    D --> E["4. Render & Normalize<br/>(HyperFrames + FFmpeg LUFS)"]
    E --> F["5. Video Hook & Cliff Gate<br/>(hook_scorer.py)"]
    F -- "STRONG >= 75" --> G["export/<br/>video.mp4 + hook_strip.png"]
    F -- "WARN / FAIL" --> Y["Inspect 5-Panel Strip & Fix"]
    G --> H["6. Schedule & Analyze<br/>(content-calendar + channel-insights skills)"]
```

---

## The 3-Folder Workflow

Everything stays organized in **three simple folders**:

| Folder | What Goes In | Git Tracked? |
|---|---|---|
| [`reference/`](./reference) | Inspiration videos, style frames, brand moodboards, or reference fonts | Ignored *(empty `.gitkeep`)* |
| [`input/`](./input) | Your raw video clips, images, optional custom voiceovers, and `script.txt` | Ignored *(except `script.example.txt`)* |
| [`export/`](./export) | Final loudness-normalized MP4s ready to upload | Ignored *(empty `.gitkeep`)* |

*(Temporary build projects, Whisper JSONs, and 5-panel hook audit PNGs go automatically into `build/`, which is also gitignored.)*

---

## What's Inside

### Automated Pipeline (`pipeline/`)
- **[`pipeline/script_checker.py`](./pipeline/script_checker.py)** — Runs **before TTS** ($0, zero extra installs):
  - Length & duration band (`45–64` words / `~20–26s`, configurable)
  - History/story-friendly open-loop hook check *(no forced `"you"` required; supports punchy 2-sentence openers)*
  - Beat-2 date-reset check *(prevents `"On Jan 5..."` slow resets that cause 4–8s drop-offs)*
  - Platform safety trigger words & TTS mispronunciation check
  - Closing binary/topic question check & banned repetitive sign-off check
  - Sentence rhythm / run-on check
- **[`pipeline/style_script.py`](./pipeline/style_script.py)** — End-to-end orchestrator:
  - Runs `script_checker.py` → Edge TTS (or custom `--voice-audio`) → Whisper word-level captions → HyperFrames 9:16 HTML composition & render → FFmpeg LUFS loudness normalization → `hook_scorer.py` automatically!
- **[`pipeline/hook_scorer.py`](./pipeline/hook_scorer.py)** — Runs **after render** ($0, FFmpeg + Python stdlib only):
  - **Frame-0 Safety (`25%`):** Strict black/blank fade-in cap + settled `0.2s` contrast *(never punishes clean dark-navy maps or gets fooled by `0.0s` white flashes)*
  - **Audio Onset (`30%`):** Millisecond voice/SFX onset check (`<= 100ms` full marks) + first-1s loudness
  - **Localized Active-Tile Motion (`25%`):** Flash-excluded (`0.2s → 3.4s`) **`6×8` top-6 tile velocity** so pulsing map pins, radar cones, and animated captions count as real motion
  - **Beat-2 Cliff Safety (`20%`):** Detects the first real hard cut within `0.2s → 6.6s` (target **`<= 3.8s`**)
  - Exports a **5-panel opening strip PNG (`0.0s | 0.8s | 1.6s | 2.4s | 3.2s`)** for fast visual/Vision AI inspection
- **[`pipeline/title.py`](./pipeline/title.py)** — Lints **YouTube title + thumbnail text** pairs (`<= 60` desktop / `<= 40` mobile cut, vague-word check, zero duplicated thumbnail words).

### Reusable AI Agent Skills (`.agents/skills/`)
Works out of the box with Antigravity / Claude / MCP-enabled coding agents:
- **[`hook-check`](./.agents/skills/hook-check/SKILL.md)** — Rendered video hook telemetry + 5-panel Vision AI audit playbook.
- **[`content-calendar`](./.agents/skills/content-calendar/SKILL.md)** — Conflict-free 15-minute Google Calendar slot & full Social Media Kit scheduler.
- **[`channel-insights`](./.agents/skills/channel-insights/SKILL.md)** — Read-only YouTube / Instagram / Facebook audit playbooks + [`benchmarks.md`](./.agents/skills/channel-insights/references/benchmarks.md).

### Templates & Guides
- **[`templates/config.example.json`](./templates/config.example.json)** — Customize your brand name, target word band, Beat-2 cut target, voices, and safety word lists in **one file**.
- **[`templates/STYLE_SHEET.md`](./templates/STYLE_SHEET.md)** — Production presets, safe-zone rules, caption guidelines, monetization-safety rules, and QC checklist.
- **[`templates/social_kit.example.md`](./templates/social_kit.example.md)** — Consistent IG / FB / YT posting kit template + counterbalanced A/B testing template.
- **[`docs/SETUP.md`](./docs/SETUP.md)** — Full installation guide for FFmpeg, Edge TTS, Whisper, and HyperFrames.
- **[`docs/MCP_SETUP.md`](./docs/MCP_SETUP.md)** — Optional guide to connect your own Google Calendar and Social Analytics MCP servers securely.

---

## Quickstart (5 Minutes)

### 1. Clone & Configure
```bash
git clone https://github.com/<your-username>/creator-video-pipeline.git
cd creator-video-pipeline
cp templates/config.example.json config.json
```

Edit `config.json` with your channel name, target word count, voice, and preferred safety/TTS words.

### 2. Prerequisites
You only need Python 3.9+ and FFmpeg to run both **hook checkers**. To render full videos, also install Edge TTS, Whisper, and HyperFrames — see [`docs/SETUP.md`](./docs/SETUP.md).

```bash
python3 -m pip install edge-tts openai-whisper
# Plus FFmpeg (brew install ffmpeg on macOS) and HyperFrames (see docs/SETUP.md)
```

### 3. Check a Script *Before* Recording or Generating TTS
```bash
python3 pipeline/script_checker.py input/script.example.txt
```

### 4. Lint Your Title + Thumbnail Pair
```bash
python3 pipeline/title.py \
  --title "The 1957 Jet That Cut Ocean Flights in Half" \
  --thumb "NO MORE 14 HOURS"
```

### 5. Build & Render a Complete Short / Reel (Both Gates Run Automatically!)
Put your clips/images in `input/` and your narration in `input/script.txt`, then run:

```bash
python3 pipeline/style_script.py \
  --preset guide \
  --script input/script.txt \
  --output my_first_short.mp4
```

Output lands in `export/my_first_short.mp4` and its 5-panel hook strip lands in `build/hook_strips/my_first_short_hook_strip.png`.

### 6. Audit Any Already-Rendered Video
```bash
python3 pipeline/hook_scorer.py export/my_first_short.mp4 --strip-dir build/hook_strips
```

---

## Real-World Design Notes (Why These Gates Work)

The default thresholds in `config.example.json` are modeled on real short-form retention debugging:
- **Script word count matters more than hype words.** Generic hook scorers often over-reward `"you"` or `"Did you know..."`, which hurts storytelling niches. Keeping scripts tight (`45–64` words / `~20–26s`) consistently outperformed `90–120` word scripts.
- **Viewers often leave at `4–8s`, not `0–3s`.** A strong hard cut into Beat 2 by **`<= 3.8s`** and avoiding `"On [Date]..."` exposition resets directly protects early retention.
- **Global pixel-diff lies on clean dark maps & motion graphics.** Measuring **localized active-tile motion (`6×8` grid, top 6 tiles)** after excluding `0.0s` flash frames stops false-flagging calm map animations, pulsing pins, and radar sweeps.
- **Audio onset `<= 100ms` matters.** Eliminating dead air before the first syllable/SFX hit lifts stop-scroll consistency across feeds.
- **Test hashtags instead of guessing.** Use `templates/social_kit.example.md` to run a clean counterbalanced `AB / BA` test with your own analytics before adding generic tags like `#viral` or `#fyp`.

---

## Suggested CLI Flags

```bash
# Preview HTML composition without rendering MP4
python3 pipeline/style_script.py --preset guide --script input/script.txt --build-only

# Use your own recorded or ElevenLabs voiceover instead of Edge TTS
python3 pipeline/style_script.py --preset story --voice-audio input/voice.mp3 --output story.mp4

# Override gates only when intentionally testing drafts
python3 pipeline/style_script.py --preset guide --script input/script.txt --skip-script-check --skip-hook-check

# Machine-readable JSON output for CI or scripts
python3 pipeline/script_checker.py input/script.example.txt --json
python3 pipeline/hook_scorer.py export/my_first_short.mp4 --json
```

---

## FAQ

**Do I need paid APIs or ElevenLabs?**
No. Everything runs 100% locally at `$0` using FFmpeg, Edge TTS, Whisper, and HyperFrames. You can optionally drop custom/ElevenLabs audio into `input/` via `--voice-audio`.

**Do I have to connect Google Calendar or YouTube Analytics?**
No. The core 3-folder video & hook pipeline works completely standalone. MCP calendar and analytics integrations are optional — see [`docs/MCP_SETUP.md`](./docs/MCP_SETUP.md).

**Can I use this for non-history niches (finance, travel, tech, coding, fitness)?**
Yes. Edit `config.json` to set your niche's word-count band, safety words, voices, and Beat-2 cut target.

---

## Suggested GitHub Repo Settings (For Discoverability)

When creating the repo on GitHub:
- **Short description:** `Automated $0 local pipeline for YouTube Shorts & Instagram Reels — pre-TTS script hook checker, post-render video hook & Beat-2 cliff scorer, Edge TTS, Whisper captions, HyperFrames, and calendar/analytics skills.`
- **Topics:** `youtube-shorts`, `instagram-reels`, `video-automation`, `hook-analyzer`, `ffmpeg`, `whisper`, `edge-tts`, `short-form-video`, `content-creator`, `python`, `agent-skills`, `mcp`, `retention`

---

## License

MIT License — see [`LICENSE`](./LICENSE). Free to fork, adapt, and share!
