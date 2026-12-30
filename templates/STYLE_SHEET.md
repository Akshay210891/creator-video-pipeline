# Short-Form Video Style Sheet & QA Standards (Generic Template)

Customize this playbook for your channel alongside `config.json`.

## 1. Presets
| Setting | Preset A (`story`) | Preset B (`guide`) |
|---|---|---|
| **Best For** | Mini-docs, history, storytelling, cinematic edits | Fast tips, explainers, listicles, breakdowns |
| **Frame Rate** | `24 fps` | `30 fps` |
| **Pacing** | `6–10s` holds with continuous Ken Burns motion | Hard cuts every `2.0–3.5s` |
| **Captions** | Optional / lower-third ID tags | On by default (`1–3` words, bold high contrast) |
| **Loudness** | `-11 LUFS` (`LRA 9`) dynamic | `-16 LUFS` (`LRA 3`) tight & consistent |

## 2. Pre-TTS Script Standards (Checked Automatically by `pipeline/script_checker.py`)
- [ ] **Tight length:** `45–64` words (`~20–26s` at natural `+4%` Edge TTS speed).
- [ ] **Zero filler openers:** Skip `"Hey guys"`, `"Welcome back"`, `"Did you know..."`. Open immediately with tension, a concrete number, or an open curiosity loop.
- [ ] **No self-resolving hooks:** Do not put `"because..."` inside sentence 1 — save the answer for Beat 2.
- [ ] **Speak the subject aloud:** Always say the key person/event/location out loud in narration.
- [ ] **Beat-2 cliff protection:** Never restart Beat 2 with a slow calendar reset (`"On January 5..."` / `"Born in 1920..."`). Lead with escalating action or stakes first.
- [ ] **Natural spoken English:** Write full spoken sentences — no choppy headline fragments.
- [ ] **TTS pronunciation safety:** Avoid words TTS engines garble (configure custom lists in `config.json`). Write multi-word phonetic brand spelling in TTS script if needed.
- [ ] **Topic-specific / binary closing question:** Avoid repeating the same generic sign-off across uploads.

## 3. Visuals, Safe Zones & Captions
- [ ] **9:16 vertical, zero black bars** (`720×1280` or `1080×1920`).
- [ ] **Single bright Frame 0:** Open directly on the hero visual at `0.0s` — no black fade-in, no blank title card.
- [ ] **Beat-2 hard cut `<= 3.8s`:** Break Shot 1 before the common `4–8s` retention cliff.
- [ ] **Continuous motion on stills:** Apply gentle Ken Burns zoom/pan or animated callouts so frames never feel frozen.
- [ ] **Mobile safe zones:** Keep key text clear of the top `15%`, bottom `20%`, and right-side icon rail.
- [ ] **Fixed caption baseline:** Anchor captions consistently (max `2` balanced lines, `<= 19–20` chars/line) with zero overlap between chunks.
- [ ] **No dead logo outro:** Keep live moving footage to the final frame and show a compact closing pill badge under your question.

## 4. Platform Safety & Anti-Repetition
- [ ] Avoid graphic violence / weapon trigger words in titles, cover frames, and the first 16 spoken words.
- [ ] Rotate hook wording (keep recurring opener formats like `"Today in [YEAR]..."` at `<= 20%`).
- [ ] Rotate thumbnail/cover styles (map, archival document, portrait, macro object) so your channel grid never looks cloned.
- [ ] Pair every title with complementary thumbnail text (lint with `pipeline/title.py` — zero repeated content words).
- [ ] Use **`3–5` specific topical hashtags** by default (test generic tags via a counterbalanced `AB / BA` experiment rather than assuming they help).

## 5. Mandatory Pre-Delivery QC Gate (All 5 Checks)
1. **Pre-TTS script check** (`pipeline/script_checker.py` — automatic in `style_script.py`): target `>= 75/100 STRONG`.
2. **Audio check:** Clean voiceover, zero background hiss/whine, audio onset `<= 100ms`, normalized loudness.
3. **Caption check:** Zero overlaps, `<= 2` lines, proofread against script (never ship raw Whisper typos).
4. **Media check:** `ffprobe` confirms `h264`, `yuv420p`, `aac 48 kHz`, correct duration and resolution.
5. **Post-render hook & Beat-2 cliff check** (`pipeline/hook_scorer.py` — automatic in `style_script.py`): require `>= 75/100 STRONG` + visual inspection of `build/hook_strips/<stem>_hook_strip.png`.
