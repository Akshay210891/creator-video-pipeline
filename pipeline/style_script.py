#!/usr/bin/env python3
"""
Video Studio — Detailed Style Script
------------------------------------
Automates the two presets documented in STYLE_SHEET.md using the 4 installed tools:
  1. Edge TTS    — voiceover generation (optional if you supply --voice-audio)
  2. Whisper     — word-level timestamps (--fp16 False for Intel CPU)
  3. HyperFrames — 9:16 HTML composition & MP4 render (--workers 1 for 8 GB RAM)
  4. FFmpeg      — clip trimming/vertical crop + LUFS loudness normalization

Presets:
  story  (Preset A — Gulshan reference):
         24 fps · 6–10s animated holds · slow push-in/pan motion ·
         black-to-scene horizontal marquee intro · optional top-center ID tags ·
         captions off by default · -11 LUFS (LRA 9) dynamic audio

  guide  (Preset B — Prague reference):
         30 fps · ~2.3s hard-cut B-roll pacing · continuous 1–3 word center-mid
         captions (Montserrat Black Italic, white fill, 7px black stroke) ·
         -16 LUFS (LRA 3) tight balanced audio

Examples:
  # Preset B — Fast-paced travel/tips Short from input/ + script.txt
  python3 pipeline/style_script.py --preset guide --script input/script.txt --output short.mp4

  # Preset A — Cinematic story with marquee intro & ID tags
  python3 pipeline/style_script.py --preset story --script input/script.txt \\
    --title "10 AM" --subtitle "City Name" --intro-tag "CHAPTER 1" \\
    --labels templates/labels.example.json --output story_short.mp4

  # Build the HyperFrames HTML project only (skip render to preview/edit first)
  python3 pipeline/style_script.py --preset guide --script input/script.txt --build-only

labels.json format (optional, Preset A):
  [
    { "text": "Key Location", "start": 4.0, "duration": 2.8 }
  ]
"""

import argparse
import html
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

STUDIO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR_DEFAULT = STUDIO_ROOT / "input"
EXPORT_DIR_DEFAULT = STUDIO_ROOT / "export"
BUILD_ROOT_DEFAULT = STUDIO_ROOT / "build"

LOCAL_BIN = Path.home() / ".local" / "bin"
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm", ".mkv"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

PRESETS: Dict[str, Dict] = {
    "story": {
        "label": "Preset A — Cinematic Story / Documentary",
        "fps": 24,
        "shot_duration": 7.5,
        "voice_en": "en-US-ChristopherNeural",
        "voice_hi": "hi-IN-MadhurNeural",
        "voice_rate": "-4%",
        "whisper_model": "base",
        "captions_on": False,
        "target_lufs": -11,
        "target_lra": 9,
        "intro_card_dur": 0.0,
        "intro_marquee_dur": 3.5,
        "palette": {
            "void": "#0C0C0C",
            "charcoal": "#242424",
            "slate": "#3C3C3C",
            "accent": "#3C2424",
            "olive": "#3C3C24",
            "sepia": "#6C543C",
            "dim_title": "#B4B4B4",
            "white": "#FFFFFF",
        },
    },
    "guide": {
        "label": "Preset B — Fast-Paced Guide / Listicle",
        "fps": 30,
        "shot_duration": 2.3,
        "voice_en": "en-US-AriaNeural",
        "voice_hi": "hi-IN-SwaraNeural",
        "voice_rate": "+6%",
        "whisper_model": "tiny.en",
        "captions_on": True,
        "target_lufs": -16,
        "target_lra": 3,
        "intro_card_dur": 0.0,
        "intro_marquee_dur": 0.0,
        "palette": {
            "void": "#000000",
            "charcoal": "#242424",
            "slate": "#545454",
            "frost": "#E4E4E4",
            "white": "#FFFFFF",
        },
    },
}


def tool_env() -> Dict[str, str]:
    env = os.environ.copy()
    local_node_bin = Path.home() / ".local" / "node" / "bin"
    env["PATH"] = f"{LOCAL_BIN}:{local_node_bin}:{env.get('PATH', '')}"
    env.setdefault("HYPERFRAMES_BROWSER_PATH", CHROME_PATH)
    env.setdefault("PRODUCER_HEADLESS_SHELL_PATH", CHROME_PATH)
    env.setdefault("PUPPETEER_EXECUTABLE_PATH", CHROME_PATH)
    return env


def resolve_bin(name: str) -> str:
    candidate = LOCAL_BIN / name
    if candidate.exists():
        return str(candidate)
    found = shutil.which(name, path=tool_env()["PATH"])
    if not found:
        sys.exit(f"ERROR: '{name}' not found. Ensure ~/.local/bin is set up.")
    return found


def run(cmd: List[str], check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    print("  $", " ".join(cmd))
    return subprocess.run(
        cmd,
        env=tool_env(),
        check=check,
        text=True,
        capture_output=capture,
    )


def ffprobe_duration(media_path: Path) -> float:
    ffprobe = resolve_bin("ffprobe")
    res = run(
        [
            ffprobe,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ],
        capture=True,
    )
    return float(res.stdout.strip())


def parse_resolution(value: str) -> Tuple[int, int]:
    try:
        w_str, h_str = value.lower().split("x", 1)
        w, h = int(w_str), int(h_str)
        if w <= 0 or h <= 0:
            raise ValueError
        return w, h
    except Exception:
        sys.exit(f"ERROR: Invalid --res '{value}'. Use WxH, e.g. 720x1280 or 1080x1920.")


def generate_voiceover(
    script_path: Path,
    out_mp3: Path,
    voice: str,
    rate: str,
) -> Path:
    edge_tts = resolve_bin("edge-tts")
    print(f"[1/5] Generating voiceover with Edge TTS ({voice}, rate={rate})...")
    run(
        [
            edge_tts,
            "--voice",
            voice,
            f"--rate={rate}",
            "--file",
            str(script_path),
            "--write-media",
            str(out_mp3),
        ]
    )
    return out_mp3


def transcribe_captions(
    audio_path: Path,
    out_dir: Path,
    model: str,
    language: Optional[str] = None,
) -> List[Dict]:
    whisper = resolve_bin("whisper")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[2/5] Transcribing with Whisper (model={model}, --fp16 False)...")
    cmd = [
        whisper,
        str(audio_path),
        "--model",
        model,
        "--fp16",
        "False",
        "--word_timestamps",
        "True",
        "--output_format",
        "json",
        "--output_dir",
        str(out_dir),
    ]
    if language:
        cmd.extend(["--language", language])
    run(cmd)

    json_path = out_dir / f"{audio_path.stem}.json"
    if not json_path.exists():
        sys.exit(f"ERROR: Expected Whisper JSON at {json_path}")
    data = json.loads(json_path.read_text(encoding="utf-8"))
    return group_words_into_beats(data, max_words=3, max_chars=20)


def group_words_into_beats(
    whisper_data: Dict,
    max_words: int = 3,
    max_chars: int = 20,
) -> List[Dict]:
    """Group Whisper word timestamps into punchy 1–3 word caption beats (Preset B style)."""
    words: List[Dict] = []
    for seg in whisper_data.get("segments", []):
        if seg.get("words"):
            for w in seg["words"]:
                txt = (w.get("word") or "").strip()
                if txt:
                    words.append({"text": txt, "start": float(w["start"]), "end": float(w["end"])})
        else:
            # Fallback if word timestamps are unavailable
            tokens = (seg.get("text") or "").strip().split()
            if not tokens:
                continue
            s, e = float(seg["start"]), float(seg["end"])
            step = (e - s) / max(len(tokens), 1)
            for idx, tok in enumerate(tokens):
                words.append({"text": tok, "start": s + idx * step, "end": s + (idx + 1) * step})

    beats: List[Dict] = []
    buf: List[Dict] = []
    for w in words:
        buf_text = " ".join(x["text"] for x in buf + [w])
        breaks_sentence = buf and buf[-1]["text"].endswith((".", "!", "?", "—", ":"))
        if buf and (len(buf) >= max_words or len(buf_text) > max_chars or breaks_sentence):
            beats.append(
                {
                    "text": " ".join(x["text"] for x in buf),
                    "start": round(buf[0]["start"], 3),
                    "end": round(buf[-1]["end"], 3),
                }
            )
            buf = [w]
        else:
            buf.append(w)

    if buf:
        beats.append(
            {
                "text": " ".join(x["text"] for x in buf),
                "start": round(buf[0]["start"], 3),
                "end": round(buf[-1]["end"], 3),
            }
        )
    return beats


def collect_media(media_dir: Path) -> List[Path]:
    if not media_dir.exists():
        return []
    files = [
        p
        for p in sorted(media_dir.iterdir())
        if p.is_file() and p.suffix.lower() in (VIDEO_EXTS | IMAGE_EXTS)
    ]
    return files


def prepare_shots(
    media_files: List[Path],
    clips_dir: Path,
    total_duration: float,
    shot_duration: float,
    width: int,
    height: int,
    fps: int,
    preset_name: str,
) -> List[Dict]:
    """
    Build a timeline of vertical 9:16 assets matching the preset pacing:
      - story: 6–10s holds with slow alternating push-in / drift motion
      - guide: ~2.3s hard cuts cycling through available footage
    """
    clips_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg = resolve_bin("ffmpeg")
    print(f"[3/5] Preparing 9:16 shots ({width}x{height} @ {fps}fps)...")

    shots: List[Dict] = []
    if not media_files:
        print("  ! No media files found — generating moody placeholder background cards.")
        t = 0.0
        idx = 0
        while t < total_duration:
            dur = min(shot_duration, total_duration - t)
            shots.append(
                {
                    "src": None,
                    "kind": "placeholder",
                    "start": round(t, 3),
                    "duration": round(dur, 3),
                    "motion": "zoom-in" if idx % 2 == 0 else "zoom-out",
                    "idx": idx,
                }
            )
            t += dur
            idx += 1
        return shots

    # Track cursor inside each source video so reusing a long clip grabs fresh segments
    video_cursors: Dict[Path, float] = {}
    video_durations: Dict[Path, float] = {}
    for p in media_files:
        if p.suffix.lower() in VIDEO_EXTS:
            video_durations[p] = ffprobe_duration(p)
            video_cursors[p] = 0.0

    t = 0.0
    idx = 0
    while t < total_duration - 0.05:
        src = media_files[idx % len(media_files)]
        # Guide preset opens extra snappy: first two cuts are 1.2s and 1.3s
        if preset_name == "guide" and idx == 0:
            dur = min(1.2, total_duration - t)
        elif preset_name == "guide" and idx == 1:
            dur = min(1.3, total_duration - t)
        else:
            dur = min(shot_duration, total_duration - t)

        ext = src.suffix.lower()
        if ext in IMAGE_EXTS:
            out_name = f"shot_{idx:03d}.jpg"
            out_path = clips_dir / out_name
            run(
                [
                    ffmpeg,
                    "-y",
                    "-i",
                    str(src),
                    "-vf",
                    f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}",
                    "-q:v",
                    "2",
                    str(out_path),
                ]
            )
            kind = "image"
        else:
            out_name = f"shot_{idx:03d}.mp4"
            out_path = clips_dir / out_name
            src_dur = video_durations[src]
            cursor = video_cursors[src]
            if cursor + dur > src_dur:
                cursor = 0.0
            actual_start = cursor
            video_cursors[src] = (cursor + dur) % max(src_dur, 0.1)
            run(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{actual_start:.3f}",
                    "-t",
                    f"{dur:.3f}",
                    "-i",
                    str(src),
                    "-vf",
                    f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps}",
                    "-c:v",
                    "libx264",
                    "-crf",
                    "18",
                    "-preset",
                    "fast",
                    "-pix_fmt",
                    "yuv420p",
                    "-an",
                    str(out_path),
                ]
            )
            kind = "video"

        shots.append(
            {
                "src": f"clips/{out_name}",
                "kind": kind,
                "start": round(t, 3),
                "duration": round(dur, 3),
                "motion": ["zoom-in", "pan-right", "zoom-out", "pan-left"][idx % 4],
                "idx": idx,
            }
        )
        t += dur
        idx += 1

    return shots


def build_css(width: int, height: int, preset_name: str, cfg: Dict) -> str:
    s = width / 720.0  # Scale factor relative to 720x1280 style-sheet baseline
    pal = cfg["palette"]
    return f"""
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: {pal['void']};
      color: #FFFFFF;
      font-family: "Montserrat", "Poppins", "Arial Black", "Helvetica Neue", sans-serif;
    }}
    #stage {{
      position: relative;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      background: {pal['void']};
    }}
    .shot {{
      position: absolute;
      inset: 0;
      width: {width}px;
      height: {height}px;
      overflow: hidden;
      transform-origin: center center;
      opacity: 0;
    }}
    .shot img, .shot video {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }}
    .placeholder-a {{
      background: linear-gradient(160deg, {pal.get('charcoal', '#242424')}, {pal.get('accent', '#3C2424')} 55%, {pal['void']});
    }}
    .placeholder-b {{
      background: linear-gradient(160deg, {pal.get('olive', '#3C3C24')}, {pal.get('slate', '#3C3C3C')} 55%, {pal['void']});
    }}
    /* Subtle vignette for cinematic depth (Preset A only) */
    .vignette {{
      position: absolute;
      inset: 0;
      pointer-events: none;
      background: radial-gradient(circle at center, transparent 48%, rgba(12, 12, 12, 0.58) 100%);
      z-index: 4;
    }}
    /* Shared Brand Typography */
    .studio-type {{
      font-family: "Montserrat", "Poppins", "Arial Black", "Helvetica Neue", sans-serif;
      font-style: italic;
      font-weight: 900;
      letter-spacing: -0.025em;
      line-height: 1.04;
      color: #FFFFFF;
    }}
    /* Preset A: Black-card opening marquee */
    .intro-card {{
      position: absolute;
      inset: 0;
      background: #0C0C0C;
      display: flex;
      align-items: center;
      overflow: hidden;
      z-index: 12;
    }}
    .intro-tag-text {{
      font-size: {round(132 * s)}px;
      text-transform: uppercase;
      color: #B4B4B4;
      white-space: nowrap;
      will-change: transform;
    }}
    /* Preset A: Two-line scrolling time/location reveal over shot 1 */
    .marquee-overlay {{
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      justify-content: center;
      overflow: hidden;
      z-index: 10;
      pointer-events: none;
      gap: {round(8 * s)}px;
    }}
    .marquee-primary {{
      font-size: {round(132 * s)}px;
      text-transform: uppercase;
      color: #FFFFFF;
      white-space: nowrap;
      text-shadow: 0 {round(6 * s)}px {round(24 * s)}px rgba(0, 0, 0, 0.55);
      will-change: transform;
    }}
    .marquee-sub {{
      font-size: {round(64 * s)}px;
      font-weight: 800;
      color: #FFFFFF;
      white-space: nowrap;
      text-shadow: 0 {round(4 * s)}px {round(18 * s)}px rgba(0, 0, 0, 0.65);
      will-change: transform;
    }}
    /* Preset A: Top-center character / subject ID tag (6%-11% safe zone) */
    .id-label {{
      position: absolute;
      top: {round(72 * s)}px;
      left: 50%;
      transform: translateX(-50%);
      font-size: {round(46 * s)}px;
      font-weight: 900;
      -webkit-text-stroke: {round(3 * s)}px #0C0C0C;
      paint-order: stroke fill;
      text-shadow: 0 {round(4 * s)}px {round(14 * s)}px rgba(0, 0, 0, 0.78);
      white-space: nowrap;
      z-index: 11;
      opacity: 0;
    }}
    /* Preset B: Center-mid 1-3 word dynamic captions (57%-65% safe zone) */
    .caption-word {{
      position: absolute;
      top: 60%;
      left: 50%;
      transform: translate(-50%, -50%);
      font-size: {round(50 * s)}px;
      font-weight: 900;
      text-align: center;
      max-width: 86%;
      -webkit-text-stroke: {round(7 * s)}px #000000;
      paint-order: stroke fill;
      text-shadow: 0 {round(4 * s)}px {round(12 * s)}px rgba(0, 0, 0, 0.55);
      z-index: 11;
      opacity: 0;
    }}
    """


def build_html(
    project_dir: Path,
    preset_name: str,
    cfg: Dict,
    width: int,
    height: int,
    total_duration: float,
    audio_rel: Optional[str],
    shots: List[Dict],
    captions: List[Dict],
    intro_tag: str,
    title: str,
    subtitle: str,
    labels: List[Dict],
    show_captions: bool,
) -> Path:
    shot_elems: List[str] = []
    gsap_lines: List[str] = []

    for shot in shots:
        sid = f"shot_{shot['idx']:03d}"
        start = shot["start"]
        dur = shot["duration"]
        if shot["kind"] == "placeholder":
            cls = "placeholder-a" if shot["idx"] % 2 == 0 else "placeholder-b"
            inner = f'<div class="clip shot {cls}" id="{sid}" data-start="{start}" data-duration="{dur}" data-track-index="0"></div>'
        elif shot["kind"] == "image":
            inner = (
                f'<div class="clip shot" id="{sid}" data-start="{start}" data-duration="{dur}" data-track-index="0">'
                f'<img src="{html.escape(shot["src"])}" alt="" /></div>'
            )
        else:
            inner = (
                f'<div class="clip shot" id="{sid}" data-start="{start}" data-duration="{dur}" data-track-index="0">'
                f'<video id="vid_{shot["idx"]:03d}" src="{html.escape(shot["src"])}" muted playsinline data-start="{start}" data-duration="{dur}"></video></div>'
            )
        shot_elems.append(inner)

        # Hide outside active window so hard cuts are exact
        gsap_lines.append(f'tl.set("#{sid}", {{ opacity: 1 }}, {start});')
        if start + dur < total_duration:
            gsap_lines.append(f'tl.set("#{sid}", {{ opacity: 0 }}, {start + dur:.3f});')

        # Preset A: continuous slow cinematic camera move on every shot
        if preset_name == "story":
            motion = shot["motion"]
            if motion == "zoom-in":
                gsap_lines.append(
                    f'tl.fromTo("#{sid}", {{ scale: 1.0 }}, {{ scale: 1.12, duration: {dur}, ease: "power1.inOut" }}, {start});'
                )
            elif motion == "zoom-out":
                gsap_lines.append(
                    f'tl.fromTo("#{sid}", {{ scale: 1.12 }}, {{ scale: 1.02, duration: {dur}, ease: "power1.inOut" }}, {start});'
                )
            elif motion == "pan-right":
                gsap_lines.append(
                    f'tl.fromTo("#{sid}", {{ scale: 1.08, x: -18 }}, {{ scale: 1.08, x: 18, duration: {dur}, ease: "power1.inOut" }}, {start});'
                )
            else:
                gsap_lines.append(
                    f'tl.fromTo("#{sid}", {{ scale: 1.08, x: 18 }}, {{ scale: 1.08, x: -18, duration: {dur}, ease: "power1.inOut" }}, {start});'
                )

    overlay_elems: List[str] = []
    if preset_name == "story":
        overlay_elems.append('<div class="vignette"></div>')
        intro_dur = min(cfg["intro_card_dur"], total_duration * 0.45) if total_duration < 6.0 else cfg["intro_card_dur"]
        if intro_tag and intro_dur > 0:
            overlay_elems.append(
                f'<div class="clip intro-card" id="intro_card" data-start="0" data-duration="{intro_dur:.3f}" data-track-index="3">'
                f'<div class="studio-type intro-tag-text" id="intro_tag">{html.escape(intro_tag)}</div></div>'
            )
            gsap_lines.append(
                f'tl.fromTo("#intro_tag", {{ x: "{int(width * 0.85)}" }}, {{ x: "-{int(width * 1.35)}", duration: {intro_dur:.3f}, ease: "none" }}, 0);'
            )
            gsap_lines.append(f'tl.set("#intro_card", {{ opacity: 0 }}, {intro_dur:.3f});')

        if title or subtitle:
            m_start = intro_dur if (intro_tag and intro_dur > 0) else 0.0
            m_dur = min(cfg["intro_marquee_dur"], max(total_duration - m_start, 0.3))
            m_end = min(m_start + m_dur, total_duration)
            overlay_elems.append(
                f'<div class="clip marquee-overlay" id="marquee_overlay" data-start="{m_start:.3f}" data-duration="{m_dur:.3f}" data-track-index="4">'
                f'<div class="studio-type marquee-primary" id="marquee_title">{html.escape(title)}</div>'
                f'<div class="studio-type marquee-sub" id="marquee_sub">{html.escape(subtitle)}</div>'
                f"</div>"
            )
            gsap_lines.append('gsap.set("#marquee_overlay", { opacity: 0 });')
            gsap_lines.append(f'tl.set("#marquee_overlay", {{ opacity: 1 }}, {m_start:.3f});')
            gsap_lines.append(
                f'tl.fromTo("#marquee_title", {{ x: "{int(width * 0.9)}" }}, {{ x: "-{int(width * 1.4)}", duration: {m_dur:.3f}, ease: "none" }}, {m_start:.3f});'
            )
            gsap_lines.append(
                f'tl.fromTo("#marquee_sub", {{ x: "{int(width * 1.0)}" }}, {{ x: "-{int(width * 1.5)}", duration: {m_dur:.3f}, ease: "none" }}, {m_start:.3f});'
            )
            gsap_lines.append(f'tl.set("#marquee_overlay", {{ opacity: 0 }}, {m_end:.3f});')

        for i, lbl in enumerate(labels):
            lid = f"id_lbl_{i}"
            l_start = min(float(lbl["start"]), max(total_duration - 0.5, 0.0))
            l_dur = min(float(lbl.get("duration", 3.0)), max(total_duration - l_start, 0.4))
            fade_out_at = min(l_start + max(l_dur - 0.3, 0.1), max(total_duration - 0.3, l_start))
            overlay_elems.append(
                f'<div class="clip studio-type id-label" id="{lid}" data-start="{l_start:.3f}" data-duration="{l_dur:.3f}" data-track-index="5">'
                f'{html.escape(lbl["text"])}</div>'
            )
            gsap_lines.append(
                f'tl.fromTo("#{lid}", {{ opacity: 0, y: 10 }}, {{ opacity: 1, y: 0, duration: 0.3, ease: "power2.out" }}, {l_start:.3f});'
            )
            gsap_lines.append(
                f'tl.to("#{lid}", {{ opacity: 0, y: -6, duration: 0.3, ease: "power2.in" }}, {fade_out_at:.3f});'
            )

    if show_captions and captions:
        for i, cap in enumerate(captions):
            cid = f"cap_{i:03d}"
            c_start = cap["start"]
            c_end = cap["end"]
            # Hold slightly until next caption for smooth reading without flicker
            next_start = captions[i + 1]["start"] if i + 1 < len(captions) else total_duration
            hold_end = min(max(c_end, c_start + 0.25), next_start, total_duration)
            c_dur = max(hold_end - c_start, 0.2)
            overlay_elems.append(
                f'<div class="clip studio-type caption-word" id="{cid}" data-start="{c_start}" data-duration="{c_dur:.3f}" data-track-index="6">'
                f'{html.escape(cap["text"])}</div>'
            )
            gsap_lines.append(
                f'tl.fromTo("#{cid}", {{ opacity: 0, scale: 0.94 }}, {{ opacity: 1, scale: 1.0, duration: 0.08, ease: "power2.out" }}, {c_start});'
            )
            gsap_lines.append(f'tl.set("#{cid}", {{ opacity: 0 }}, {min(c_start + c_dur, total_duration):.3f});')

    audio_tag = ""
    if audio_rel:
        audio_tag = (
            f'<audio id="voiceover-audio" class="clip" data-start="0" data-duration="{total_duration:.3f}" '
            f'data-track-index="2" data-volume="1" src="{html.escape(audio_rel)}"></audio>'
        )

    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{html.escape(cfg['label'])}</title>
  <link href="https://fonts.googleapis.com/css2?family=Montserrat:ital,wght@1,800;1,900&display=swap" rel="stylesheet" />
  <style>{build_css(width, height, preset_name, cfg)}</style>
</head>
<body>
  <div id="stage" data-composition-id="studio-{preset_name}" data-start="0" data-duration="{total_duration:.3f}" data-width="{width}" data-height="{height}">
    {"".join(shot_elems)}
    {"".join(overlay_elems)}
    {audio_tag}
  </div>
  <script src="https://cdn.jsdelivr.net/npm/gsap@3/dist/gsap.min.js"></script>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    {chr(10).join("    " + line for line in gsap_lines)}
    window.__timelines = window.__timelines || {{}};
    window.__timelines["studio-{preset_name}"] = tl;
  </script>
</body>
</html>
"""
    index_path = project_dir / "index.html"
    index_path.write_text(doc, encoding="utf-8")
    return index_path


def render_and_normalize(
    project_dir: Path,
    raw_mp4: Path,
    final_mp4: Path,
    fps: int,
    target_lufs: int,
    target_lra: int,
) -> None:
    hyperframes = resolve_bin("hyperframes")
    ffmpeg = resolve_bin("ffmpeg")
    final_mp4.parent.mkdir(parents=True, exist_ok=True)

    print(f"[4/5] Rendering composition with HyperFrames ({fps}fps, --workers 1)...")
    run(
        [
            hyperframes,
            "render",
            str(project_dir),
            "--output",
            str(raw_mp4),
            "--fps",
            str(fps),
            "--workers",
            "1",
        ]
    )

    print(f"[5/5] Normalizing audio with FFmpeg (I={target_lufs} LUFS, LRA={target_lra} LU)...")
    run(
        [
            ffmpeg,
            "-y",
            "-i",
            str(raw_mp4),
            "-c:v",
            "copy",
            "-af",
            f"loudnorm=I={target_lufs}:TP=-1.5:LRA={target_lra}",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            str(final_mp4),
        ]
    )
    print(f"\nDONE -> {final_mp4}")


def run_auto_hook_check(final_mp4: Path, strip_dir: Path) -> bool:
    """Automatically audit rendered hook + Beat-2 cliff using pipeline/hook_scorer.py."""
    scorer = STUDIO_ROOT / "pipeline" / "hook_scorer.py"
    if not scorer.exists():
        print(f"  ! Hook scorer not found at {scorer} — skipping automatic hook gate.")
        return True
    strip_dir.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, str(scorer), str(final_mp4), "--strip-dir", str(strip_dir), "--json"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        print(f"  ! Automatic hook check failed to run: {proc.stderr.strip()}")
        return True
    report = json.loads(proc.stdout)
    s = report["scores"]
    m = report["metrics"]
    cut_s = f"{m['first_scene_cut_sec']:.2f}s" if m["first_scene_cut_sec"] is not None else ">6.6s"
    print(f"\n=== AUTO HOOK GATE: {final_mp4.name} ===")
    print(
        f"  OVR {s['overall']}/100 [{s['verdict']}] | "
        f"F0={s['frame0_safety']} AUD={s['audio_onset']} ({m['audio_onset_ms']}ms) "
        f"LM={s['localized_motion_dz']} (tile={m['localized_active_tile_velocity']}) "
        f"CLF={s['beat2_cliff_safety']} (1st cut={cut_s})"
    )
    if "strip_png" in report:
        print(f"  5-PANEL STRIP: {report['strip_png']}")
    for fl in report["flags"]:
        print(f"  ! {fl}")
    if s["overall"] < 75 or s["verdict"] != "STRONG":
        print("  ! HOOK GATE FAILED — review strip & fix before uploading/scheduling.")
        return False
    return True


def run_auto_script_check(script_path: Path) -> bool:
    """Automatically audit narration script BEFORE Edge TTS using pipeline/script_checker.py."""
    checker = STUDIO_ROOT / "pipeline" / "script_checker.py"
    if not checker.exists():
        print(f"  ! Script checker not found at {checker} — skipping automatic pre-TTS gate.")
        return True
    proc = subprocess.run(
        [sys.executable, str(checker), str(script_path), "--json"],
        capture_output=True,
        text=True,
    )
    if proc.returncode not in (0, 2) or not proc.stdout.strip():
        print(f"  ! Automatic script check failed to run: {proc.stderr.strip()}")
        return True
    report = json.loads(proc.stdout)
    s = report["scores"]
    m = report["metrics"]
    print(f"\n=== AUTO PRE-TTS SCRIPT GATE: {script_path.name} ===")
    print(
        f"  OVR {s['overall']}/100 [{s['verdict']}] | "
        f"{m['word_count']}w (~{m['est_duration_sec']}s) | "
        f"LEN={s['length_band']} HK={s['hook_open_loop']} B2={s['beat2_cliff_safety']} "
        f"SF={s['safety_and_tts']} CTA={s['ending_cta']} RHY={s['rhythm']}"
    )
    for fl in report["flags"]:
        print(f"  ! {fl}")
    for nt in report["notes"]:
        print(f"  - {nt}")
    if s["verdict"] == "FIX":
        print("  ! SCRIPT GATE FAILED — fix script before generating TTS.")
        return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Creator Video Pipeline (Preset A: story | Preset B: guide)")
    parser.add_argument("--preset", choices=["story", "guide"], required=True, help="Style preset from templates/STYLE_SHEET.md")
    parser.add_argument("--script", type=Path, help="Path to narration text file (generates voiceover via Edge TTS)")
    parser.add_argument("--voice-audio", type=Path, help="Use an existing voiceover MP3/WAV instead of Edge TTS")
    parser.add_argument("--lang", choices=["en", "hi"], default="en", help="Default voice language when using Edge TTS")
    parser.add_argument("--voice", help="Override Edge TTS voice name (e.g. en-US-AriaNeural, hi-IN-MadhurNeural)")
    parser.add_argument("--rate", help="Override Edge TTS rate (e.g. +6%%, -4%%)")
    parser.add_argument("--whisper-model", help="Override Whisper model (default: tiny.en for guide, base for story)")
    parser.add_argument("--captions", choices=["auto", "on", "off"], default="auto", help="Override caption toggle")
    parser.add_argument("--media", type=Path, default=RAW_DIR_DEFAULT, help="Folder of clips/images (default: input/)")
    parser.add_argument("--res", default="720x1280", help="Output resolution WxH (default: 720x1280, or 1080x1920)")
    parser.add_argument("--duration", type=float, help="Fallback duration in seconds when no audio is provided")
    parser.add_argument("--intro-tag", default="", help="Preset A black-card scrolling word (e.g. AUGUST)")
    parser.add_argument("--title", default="", help="Preset A primary marquee line (e.g. '10 AM')")
    parser.add_argument("--subtitle", default="", help="Preset A secondary marquee line (e.g. 'City Name')")
    parser.add_argument("--labels", type=Path, help="Preset A JSON file of top-center ID tags")
    parser.add_argument("--project-dir", type=Path, help="Custom HyperFrames build folder")
    parser.add_argument("--output", default="studio_output.mp4", help="Output filename inside export/ (or absolute path)")
    parser.add_argument("--build-only", action="store_true", help="Create index.html & assets without rendering MP4")
    parser.add_argument("--skip-script-check", action="store_true", help="Skip automatic pre-TTS script hook check")
    parser.add_argument("--skip-hook-check", action="store_true", help="Skip automatic post-render video hook & Beat-2 cliff check")
    args = parser.parse_args()

    cfg = PRESETS[args.preset]
    width, height = parse_resolution(args.res)

    out_path = Path(args.output)
    if not out_path.is_absolute():
        out_path = EXPORT_DIR_DEFAULT / out_path

    project_dir = args.project_dir or (BUILD_ROOT_DEFAULT / out_path.stem)
    clips_dir = project_dir / "clips"
    project_dir.mkdir(parents=True, exist_ok=True)

    print(f"=== {cfg['label']} ===")
    print(f"Project dir: {project_dir}")

    # Step 1: Voiceover
    audio_rel: Optional[str] = None
    audio_path: Optional[Path] = None
    if args.voice_audio:
        if not args.voice_audio.exists():
            sys.exit(f"ERROR: --voice-audio file not found: {args.voice_audio}")
        audio_path = project_dir / f"voice{args.voice_audio.suffix}"
        shutil.copy2(args.voice_audio, audio_path)
        audio_rel = audio_path.name
    elif args.script:
        if not args.script.exists():
            sys.exit(f"ERROR: --script file not found: {args.script}")
        if not args.skip_script_check:
            if not run_auto_script_check(args.script):
                sys.exit(2)
        voice = args.voice or (cfg["voice_hi"] if args.lang == "hi" else cfg["voice_en"])
        rate = args.rate or cfg["voice_rate"]
        audio_path = project_dir / "voice.mp3"
        generate_voiceover(args.script, audio_path, voice, rate)
        audio_rel = audio_path.name

    total_duration = ffprobe_duration(audio_path) if audio_path else (args.duration or 10.0)
    print(f"Target duration: {total_duration:.2f}s | {width}x{height} @ {cfg['fps']}fps")

    # Step 2: Captions (Whisper)
    show_captions = cfg["captions_on"] if args.captions == "auto" else (args.captions == "on")
    captions: List[Dict] = []
    if show_captions and audio_path:
        w_model = args.whisper_model or ("base" if args.lang == "hi" else cfg["whisper_model"])
        captions = transcribe_captions(
            audio_path,
            project_dir / "captions",
            model=w_model,
            language=args.lang if args.lang == "hi" else None,
        )
        print(f"  -> Generated {len(captions)} caption beats (1–3 words each)")
    elif show_captions and not audio_path:
        print("  ! Captions enabled but no audio provided — skipping Whisper.")

    # Step 3: Media prep
    media_files = collect_media(args.media)
    shots = prepare_shots(
        media_files=media_files,
        clips_dir=clips_dir,
        total_duration=total_duration,
        shot_duration=cfg["shot_duration"],
        width=width,
        height=height,
        fps=cfg["fps"],
        preset_name=args.preset,
    )

    labels: List[Dict] = []
    if args.labels:
        if not args.labels.exists():
            sys.exit(f"ERROR: --labels file not found: {args.labels}")
        labels = json.loads(args.labels.read_text(encoding="utf-8"))

    # Write HyperFrames HTML composition
    index_path = build_html(
        project_dir=project_dir,
        preset_name=args.preset,
        cfg=cfg,
        width=width,
        height=height,
        total_duration=total_duration,
        audio_rel=audio_rel,
        shots=shots,
        captions=captions,
        intro_tag=args.intro_tag,
        title=args.title,
        subtitle=args.subtitle,
        labels=labels,
        show_captions=show_captions,
    )
    print(f"Built composition: {index_path}")

    if args.build_only:
        print(f"\nBuild complete (skipped render). Preview anytime with:\n  hyperframes preview \"{project_dir}\"")
        return

    raw_mp4 = project_dir / "raw_render.mp4"
    render_and_normalize(
        project_dir=project_dir,
        raw_mp4=raw_mp4,
        final_mp4=out_path,
        fps=cfg["fps"],
        target_lufs=cfg["target_lufs"],
        target_lra=cfg["target_lra"],
    )

    if not args.skip_hook_check:
        passed = run_auto_hook_check(out_path, BUILD_ROOT_DEFAULT / "hook_strips")
        if not passed:
            sys.exit(2)


if __name__ == "__main__":
    main()
