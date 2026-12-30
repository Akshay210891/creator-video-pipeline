#!/usr/bin/env python3
"""
Rendered Video Hook & Beat-2 Cliff Analyzer (Local, $0, FFmpeg + Python stdlib only)
Combines:
  - Strict Frame-0 black/blank fade-in check + settled 0.2s contrast
  - Audio onset latency (ms) + first-1s RMS loudness
  - Flash-excluded localized 6x8 top-6 active-tile motion (map/radar/caption aware)
  - Beat-2 cliff check: first real hard cut within 0.2s -> 6.6s (target <= 3.8s)
  - 5-panel opening frame strip PNG (0.0s | 0.8s | 1.6s | 2.4s | 3.2s) for Vision AI audit

Usage:
  python3 pipeline/hook_scorer.py export/video.mp4 [--strip-dir build/hook_strips] [--no-strip] [--json]
"""

import argparse
import array
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import zlib

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

DEFAULT_HS = {
    "ship_min_score": 75,
    "warn_min_score": 60,
    "black_frame_luma_threshold": 12.0,
    "audio_onset_ideal_ms": 100,
    "beat2_max_cut_sec": 3.8,
    "analysis_duration_sec": 6.6,
    "panel_times_sec": [0.0, 0.8, 1.6, 2.4, 3.2],
}


def load_hs_config() -> dict:
    for candidate in (
        os.path.join(REPO_ROOT, "config.json"),
        os.path.join(REPO_ROOT, "templates", "config.example.json"),
    ):
        if os.path.exists(candidate):
            try:
                user_cfg = json.load(open(candidate, encoding="utf-8"))
                merged = dict(DEFAULT_HS)
                if "hook_scorer" in user_cfg:
                    merged.update(user_cfg["hook_scorer"])
                return merged
            except Exception:
                pass
    return DEFAULT_HS


HS_CFG = load_hs_config()
PANEL_TIMES = HS_CFG["panel_times_sec"]


def find_ffmpeg() -> str:
    """Resolve ffmpeg across PATH, ~/.local/bin, Homebrew, or bundled Remotion compositor."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    candidates = [
        os.path.expanduser("~/.local/bin/ffmpeg"),
        "/opt/homebrew/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        os.path.join(REPO_ROOT, "node_modules", "@remotion", "compositor-darwin-x64", "ffmpeg"),
        os.path.join(REPO_ROOT, "node_modules", "@remotion", "compositor-darwin-arm64", "ffmpeg"),
    ]
    for path in candidates:
        if os.path.isfile(path) and os.access(path, os.X_OK):
            return path
    raise FileNotFoundError(
        "ffmpeg not found. Install FFmpeg (e.g. 'brew install ffmpeg' or 'sudo apt install ffmpeg')."
    )


FFMPEG_BIN = None
FFMPEG_DIR = ""


def ensure_ffmpeg() -> str:
    global FFMPEG_BIN, FFMPEG_DIR
    if FFMPEG_BIN is None:
        FFMPEG_BIN = find_ffmpeg()
        FFMPEG_DIR = os.path.dirname(FFMPEG_BIN)
    return FFMPEG_BIN


FONT_5X7 = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def ffmpeg_env() -> dict:
    ensure_ffmpeg()
    env = os.environ.copy()
    if "@remotion" in FFMPEG_DIR:
        existing = env.get("DYLD_LIBRARY_PATH", "")
        env["DYLD_LIBRARY_PATH"] = f"{FFMPEG_DIR}:{existing}" if existing else FFMPEG_DIR
    return env


def probe_video_dims(video_path: str) -> tuple:
    p = subprocess.run(
        [ensure_ffmpeg(), "-i", video_path],
        env=ffmpeg_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    for line in p.stderr.splitlines():
        if "Video:" in line:
            for part in line.split(","):
                tok = part.strip().split(" ")[0]
                if "x" in tok:
                    w_s, h_s = tok.split("x", 1)
                    if w_s.isdigit() and h_s.isdigit():
                        return int(w_s), int(h_s)
    return 1080, 1920


def extract_rgb_frame(video_path: str, ts_sec: float, target_w: int, target_h: int) -> bytes:
    cmd = [
        ensure_ffmpeg(), "-hide_banner", "-loglevel", "error",
        "-ss", f"{ts_sec:.3f}", "-i", video_path,
        "-frames:v", "1", "-vf", f"scale={target_w}:{target_h}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ]
    out = subprocess.check_output(cmd, env=ffmpeg_env())
    expected = target_w * target_h * 3
    if len(out) < expected:
        out = out + bytes(expected - len(out))
    return out[:expected]


def extract_rgb_frame_batch(video_path: str, fps: float, count: int, target_w: int, target_h: int) -> list:
    frame_size = target_w * target_h * 3
    dur = (count / fps) + 0.6
    cmd = [
        ensure_ffmpeg(), "-hide_banner", "-loglevel", "error",
        "-i", video_path, "-t", f"{dur:.3f}",
        "-vf", f"select=isnan(prev_selected_t)+gte(t-prev_selected_t\\,{1.0/fps:.4f}-0.001),scale={target_w}:{target_h}",
        "-fps_mode", "passthrough", "-frames:v", str(count),
        "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1",
    ]
    out = subprocess.check_output(cmd, env=ffmpeg_env())
    frames = []
    for i in range(count):
        start = i * frame_size
        chunk = out[start : start + frame_size]
        if len(chunk) < frame_size:
            chunk = chunk + (frames[-1][len(chunk):] if frames else bytes(frame_size - len(chunk)))
        frames.append(chunk)
    return frames


def extract_audio_pcm(video_path: str, duration_sec: float = 3.5, sr: int = 16000) -> array.array:
    cmd = [
        ensure_ffmpeg(), "-hide_banner", "-loglevel", "error",
        "-i", video_path, "-t", f"{duration_sec:.2f}",
        "-vn", "-ac", "1", "-ar", str(sr), "-f", "s16le", "pipe:1",
    ]
    raw = subprocess.check_output(cmd, env=ffmpeg_env())
    samples = array.array("h")
    samples.frombytes(raw[: len(raw) - (len(raw) % 2)])
    return samples


def frame_stats(rgb: bytes) -> tuple:
    n_pix = len(rgb) // 3
    lumas = [
        0.299 * rgb[i * 3] + 0.587 * rgb[i * 3 + 1] + 0.114 * rgb[i * 3 + 2]
        for i in range(0, n_pix, 4)
    ]
    if not lumas:
        return 0.0, 0.0
    mean = sum(lumas) / len(lumas)
    return mean, math.sqrt(sum((v - mean) ** 2 for v in lumas) / len(lumas))


def frame_diff_velocity(rgb_a: bytes, rgb_b: bytes) -> float:
    n_pix = min(len(rgb_a), len(rgb_b)) // 3
    if n_pix == 0:
        return 0.0
    acc = cnt = 0
    for i in range(0, n_pix, 4):
        idx = i * 3
        acc += abs(rgb_a[idx] - rgb_b[idx]) + abs(rgb_a[idx + 1] - rgb_b[idx + 1]) + abs(rgb_a[idx + 2] - rgb_b[idx + 2])
        cnt += 3
    return acc / max(1, cnt)


def localized_tile_velocity(
    rgb_a: bytes, rgb_b: bytes, width: int, height: int, cols: int = 6, rows: int = 8, top_k: int = 6
) -> float:
    tile_w = max(1, width // cols)
    tile_h = max(1, height // rows)
    tile_means = []
    for ty in range(rows):
        y0, y1 = ty * tile_h, (height if ty == rows - 1 else min(height, (ty + 1) * tile_h))
        for tx in range(cols):
            x0, x1 = tx * tile_w, (width if tx == cols - 1 else min(width, (tx + 1) * tile_w))
            acc = cnt = 0
            for y in range(y0, y1, 2):
                row_off = y * width * 3
                for x in range(x0, x1, 2):
                    idx = row_off + x * 3
                    acc += abs(rgb_a[idx] - rgb_b[idx]) + abs(rgb_a[idx + 1] - rgb_b[idx + 1]) + abs(rgb_a[idx + 2] - rgb_b[idx + 2])
                    cnt += 3
            if cnt > 0:
                tile_means.append(acc / cnt)
    if not tile_means:
        return 0.0
    tile_means.sort(reverse=True)
    return sum(tile_means[: min(top_k, len(tile_means))]) / min(top_k, len(tile_means))


def analyze_video_hook(video_path: str) -> dict:
    src_w, src_h = probe_video_dims(video_path)
    is_vertical = src_h > src_w
    an_w = 120 if is_vertical else 160
    an_h = max(2, int(round(an_w * (src_h / max(1, src_w)))))
    an_h -= an_h % 2

    sample_step = 0.2
    count = int(round(float(HS_CFG["analysis_duration_sec"]) / sample_step)) + 1
    frames = extract_rgb_frame_batch(video_path, fps=5.0, count=count, target_w=an_w, target_h=an_h)

    f0_luma, f0_contrast = frame_stats(frames[0])
    f02_luma, f02_contrast = frame_stats(frames[1])
    f0_is_black = f0_luma < float(HS_CFG["black_frame_luma_threshold"])
    flash_0_to_02 = round(frame_diff_velocity(frames[0], frames[1]), 2)
    has_opening_flash = (f0_luma - f02_luma) >= 18.0 and flash_0_to_02 >= 15.0

    ref_luma = f02_luma if has_opening_flash else f0_luma
    ref_contrast = f02_contrast if has_opening_flash else f0_contrast

    global_vels = [frame_diff_velocity(frames[i - 1], frames[i]) for i in range(1, len(frames))]
    local_vels = [localized_tile_velocity(frames[i - 1], frames[i], an_w, an_h) for i in range(1, len(frames))]

    hook_g, hook_l = global_vels[1:17], local_vels[1:17]
    hook_mean_g = sum(hook_g) / max(1, len(hook_g))
    hook_mean_l = sum(hook_l) / max(1, len(hook_l))
    hook_peak_g = max(hook_g) if hook_g else 0.0
    hook_cuts_0_34 = sum(1 for v in hook_g if v >= 12.0)

    first_scene_cut_sec, cuts_total = None, 0
    for idx in range(1, len(global_vels)):
        if global_vels[idx] >= 12.0:
            cuts_total += 1
            if first_scene_cut_sec is None:
                first_scene_cut_sec = round((idx + 1) * sample_step, 2)

    effective_vels = [max(g, 0.45 * l) for g, l in zip(hook_g, hook_l)]
    max_flat_steps = cur_flat = 0
    for ev in effective_vels:
        if ev < 0.85:
            cur_flat += 1
            max_flat_steps = max(max_flat_steps, cur_flat)
        else:
            cur_flat = 0
    max_visual_dead_sec = round(max_flat_steps * sample_step, 2)

    sr = 16000
    pcm = extract_audio_pcm(video_path, duration_sec=3.5, sr=sr)
    win = int(sr * 0.05)
    win_dbs = [
        20.0 * math.log10(max(1e-6, math.sqrt(sum(s * s for s in pcm[i : i + win]) / len(pcm[i : i + win])) / 32768.0))
        for i in range(0, len(pcm), win)
        if pcm[i : i + win]
    ]
    onset_ms = next((idx * 50 for idx, db in enumerate(win_dbs) if db > -28.0), 3500)
    first_1s_avg_db = sum(win_dbs[:20]) / len(win_dbs[:20]) if win_dbs else -60.0

    max_audio_gap_windows = cur_gap = 0
    for idx, db in enumerate(win_dbs):
        if idx * 50 < onset_ms:
            continue
        if db < -36.0:
            cur_gap += 1
            max_audio_gap_windows = max(max_audio_gap_windows, cur_gap)
        else:
            cur_gap = 0
    max_audio_dead_sec = round(max_audio_gap_windows * 0.05, 2)

    if f0_is_black:
        score_frame0 = 15
    else:
        luma_pts = 50 if 18.0 <= ref_luma <= 185.0 else (38 if ref_luma >= 12.0 else 20)
        contrast_pts = min(50, max(18, round((ref_contrast / 24.0) * 50.0)))
        score_frame0 = min(100, luma_pts + contrast_pts)

    ideal_onset = int(HS_CFG["audio_onset_ideal_ms"])
    if onset_ms <= ideal_onset:
        onset_pts = 65
    elif onset_ms <= ideal_onset + 50:
        onset_pts = 58
    elif onset_ms <= 300:
        onset_pts = 40
    elif onset_ms <= 600:
        onset_pts = 20
    else:
        onset_pts = 5
    score_audio = min(100, onset_pts + min(35, max(5, round(((first_1s_avg_db + 38.0) / 24.0) * 35))))

    raw_motion_score = min(100, min(65, round((hook_mean_l / 4.5) * 65)) + min(35, round((hook_mean_g / 2.6) * 35)))
    dead_penalty = 0
    if max_visual_dead_sec >= 1.2:
        dead_penalty += 35
    elif max_visual_dead_sec >= 0.8:
        dead_penalty += 18
    elif max_visual_dead_sec >= 0.6:
        dead_penalty += 6
    if max_audio_dead_sec >= 0.8:
        dead_penalty += 30
    elif max_audio_dead_sec >= 0.45:
        dead_penalty += 12
    score_motion_dz = max(0, min(100, raw_motion_score - dead_penalty))

    max_cut = float(HS_CFG["beat2_max_cut_sec"])
    if first_scene_cut_sec is not None and first_scene_cut_sec <= max_cut:
        score_cliff = 100
    elif first_scene_cut_sec is not None and first_scene_cut_sec <= max_cut + 0.6:
        score_cliff = 85
    elif first_scene_cut_sec is not None and first_scene_cut_sec <= max_cut + 1.4:
        score_cliff = 68
    else:
        score_cliff = 45

    overall = round(0.25 * score_frame0 + 0.30 * score_audio + 0.25 * score_motion_dz + 0.20 * score_cliff)
    if f0_is_black:
        overall = min(overall, 59)

    ship_min, warn_min = int(HS_CFG["ship_min_score"]), int(HS_CFG["warn_min_score"])
    verdict = "STRONG" if overall >= ship_min else ("WARN" if overall >= warn_min else "FAIL")

    flags = []
    if f0_is_black:
        flags.append("FRAME-0 BLACK/FADE: Opening frame is nearly black — viewers swipe immediately.")
    if onset_ms > ideal_onset + 50:
        flags.append(f"SLOW AUDIO ONSET ({onset_ms}ms): Hit voice/SFX <= {ideal_onset}ms.")
    if max_visual_dead_sec >= 0.8:
        flags.append(f"LOCALIZED DEAD ZONE ({max_visual_dead_sec}s flat across top active tiles): Add animated ring, caption, or stronger zoom.")
    if max_audio_dead_sec >= 0.5:
        flags.append(f"AUDIO GAP ({max_audio_dead_sec}s silence): Tighten breath/pause in the first 3.5s.")
    if first_scene_cut_sec is None or first_scene_cut_sec > max_cut + 0.6:
        cut_label = f"{first_scene_cut_sec:.1f}s" if first_scene_cut_sec is not None else f">{HS_CFG['analysis_duration_sec']}s"
        flags.append(f"BEAT-2 CLIFF RISK (first cut at {cut_label}): Hard cut <= {max_cut}s to beat the 4–8s drop-off.")

    return {
        "scorer_version": "creator_hook_v2",
        "video": video_path,
        "resolution": f"{src_w}x{src_h}",
        "orientation": "vertical_9x16" if is_vertical else "landscape_16x9",
        "metrics": {
            "frame0_luma": round(f0_luma, 1),
            "frame0_contrast": round(f0_contrast, 1),
            "settled_0_2s_luma": round(f02_luma, 1),
            "settled_0_2s_contrast": round(f02_contrast, 1),
            "opening_flash_detected": has_opening_flash,
            "flash_0_0_to_0_2": flash_0_to_02,
            "post_flash_mean_velocity": round(hook_mean_g, 2),
            "post_flash_peak_velocity": round(hook_peak_g, 2),
            "localized_active_tile_velocity": round(hook_mean_l, 2),
            "visual_cuts_0_2_to_3_4s": hook_cuts_0_34,
            "first_scene_cut_sec": first_scene_cut_sec,
            "visual_cuts_total": cuts_total,
            "max_localized_dead_zone_sec": max_visual_dead_sec,
            "audio_onset_ms": onset_ms,
            "first_1s_audio_db": round(first_1s_avg_db, 1),
            "max_audio_dead_zone_sec": max_audio_dead_sec,
        },
        "scores": {
            "frame0_safety": score_frame0,
            "audio_onset": score_audio,
            "localized_motion_dz": score_motion_dz,
            "beat2_cliff_safety": score_cliff,
            "overall": overall,
            "verdict": verdict,
        },
        "flags": flags,
    }


def write_png_rgb(path: str, width: int, height: int, rgb: bytearray) -> None:
    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)

    raw_rows = bytearray()
    stride = width * 3
    for y in range(height):
        raw_rows.append(0)
        raw_rows.extend(rgb[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + png_chunk(b"IDAT", zlib.compress(bytes(raw_rows), 6)) + png_chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png_bytes)


def draw_text(canvas: bytearray, cw: int, ch: int, x0: int, y0: int, text: str, color: tuple, scale: int = 2) -> None:
    cx = x0
    for ch_char in text.upper():
        glyph = FONT_5X7.get(ch_char, FONT_5X7[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            px, py = cx + gx * scale + sx, y0 + gy * scale + sy
                            if 0 <= px < cw and 0 <= py < ch:
                                idx = (py * cw + px) * 3
                                canvas[idx : idx + 3] = bytes(color)
        cx += 6 * scale


def export_five_panel_strip(video_path: str, out_png: str) -> str:
    src_w, src_h = probe_video_dims(video_path)
    panel_w = 240 if src_h > src_w else 320
    panel_h = max(2, int(round(panel_w * (src_h / max(1, src_w)))))
    panel_h -= panel_h % 2
    header_h, gap, n = 34, 6, len(PANEL_TIMES)
    total_w, total_h = n * panel_w + (n + 1) * gap, header_h + panel_h + gap * 2
    canvas = bytearray([7, 10, 18] * (total_w * total_h))

    for idx, ts in enumerate(PANEL_TIMES):
        frame_rgb = extract_rgb_frame(video_path, ts, panel_w, panel_h)
        px0, py0 = gap + idx * (panel_w + gap), header_h + gap
        bar_col = (244, 63, 94) if idx == 0 else (245, 158, 11)
        for bx in range(px0, px0 + panel_w):
            for by in range(4, 8):
                ci = (by * total_w + bx) * 3
                canvas[ci : ci + 3] = bytes(bar_col)
        draw_text(canvas, total_w, total_h, px0 + 10, 13, f"{ts:.1f}S", (248, 250, 252), scale=2)
        for y in range(panel_h):
            s_off, d_off = y * panel_w * 3, ((py0 + y) * total_w + px0) * 3
            canvas[d_off : d_off + panel_w * 3] = frame_rgb[s_off : s_off + panel_w * 3]

    write_png_rgb(out_png, total_w, total_h, canvas)
    return out_png


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze rendered video hook & Beat-2 cliff + export 5-panel strip PNG.")
    parser.add_argument("video", help="Path to rendered .mp4 video")
    parser.add_argument("--out", help="Output path for 5-panel strip PNG")
    parser.add_argument("--strip-dir", help="Directory to write <stem>_hook_strip.png")
    parser.add_argument("--no-strip", action="store_true", help="Skip exporting PNG strip")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    if not os.path.exists(args.video):
        print(f"Error: video not found: {args.video}", file=sys.stderr)
        sys.exit(1)

    report = analyze_video_hook(args.video)
    if not args.no_strip:
        if args.out:
            strip_path = args.out
        elif args.strip_dir:
            strip_path = os.path.join(args.strip_dir, f"{os.path.splitext(os.path.basename(args.video))[0]}_hook_strip.png")
        else:
            strip_path = os.path.splitext(args.video)[0] + "_hook_strip.png"
        export_five_panel_strip(args.video, strip_path)
        report["strip_png"] = os.path.abspath(strip_path)

    if args.json:
        print(json.dumps(report, indent=2))
        return

    s, m = report["scores"], report["metrics"]
    cut_s = f"{m['first_scene_cut_sec']:.2f}s" if m["first_scene_cut_sec"] is not None else f">{HS_CFG['analysis_duration_sec']}s"
    print(f"\n  VIDEO HOOK AUDIT: {os.path.basename(args.video)} ({report['resolution']})")
    print("  " + "-" * 74)
    print(f"    FRAME-0 SAFETY       {s['frame0_safety']:3d}  {'#' * (s['frame0_safety'] // 5)}  (f0={m['frame0_luma']}, s0.2={m['settled_0_2s_luma']}/c={m['settled_0_2s_contrast']}, flash={m['opening_flash_detected']})")
    print(f"    AUDIO ONSET (30%)    {s['audio_onset']:3d}  {'#' * (s['audio_onset'] // 5)}  (onset {m['audio_onset_ms']}ms, 1s avg {m['first_1s_audio_db']} dBFS)")
    print(f"    LOCAL MOTION / DZ    {s['localized_motion_dz']:3d}  {'#' * (s['localized_motion_dz'] // 5)}  (tile={m['localized_active_tile_velocity']}, glob={m['post_flash_mean_velocity']}, flat={m['max_localized_dead_zone_sec']}s)")
    print(f"    BEAT-2 CLIFF         {s['beat2_cliff_safety']:3d}  {'#' * (s['beat2_cliff_safety'] // 5)}  (1st cut={cut_s}, cuts={m['visual_cuts_total']})")
    print("  " + "-" * 74)
    print(f"    OVERALL VERDICT      {s['overall']:3d} / 100   [{s['verdict']}]")
    if "strip_png" in report:
        print(f"    5-PANEL STRIP        {report['strip_png']}")
    if report["flags"]:
        print("\n  FLAGS TO FIX:")
        for fl in report["flags"]:
            print(f"    ! {fl}")
    else:
        print("\n  ALL OPENING + BEAT-2 CLIFF CHECKS PASSED.")
    print()


if __name__ == "__main__":
    main()
