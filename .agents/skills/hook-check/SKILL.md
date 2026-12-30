---
name: hook-check
description: Audit the first 6.6 seconds of any rendered video (.mp4) for swipe-away and Beat-2 cliff risk using local FFmpeg telemetry (Frame-0 black check, <=100ms audio onset, flash-excluded localized tile motion, <=3.8s Beat-2 cut check) plus a Vision AI audit of the exported 5-panel opening frame strip (0.0s | 0.8s | 1.6s | 2.4s | 3.2s).
---

# `/hook-check` — Rendered Video Hook & Beat-2 Cliff Auditor

Run this check on every rendered Short or Reel before publishing. Pairs with `pipeline/script_checker.py` (pre-TTS script check) by auditing the **actual rendered pixels and audio waveform** in the critical first 6.6 seconds.

## Workflow

### Step 1: Run Telemetry + Export 5-Panel Strip
```bash
python3 pipeline/hook_scorer.py "export/<video.mp4>" --strip-dir build/hook_strips
```

Scores:
- **FRAME-0 SAFETY (25%):** Strict black/blank fade-in cap + settled `0.2s` contrast.
- **AUDIO ONSET (30%):** Millisecond voice/SFX onset (`<= 100ms` full marks) + first-1s loudness.
- **LOCAL MOTION / DEAD-ZONE (25%):** Flash-excluded (`0.2s → 3.4s`) **`6×8` top-6 active-tile velocity** so subtle maps, pins, radar cones, and animated captions register as real motion.
- **BEAT-2 CLIFF SAFETY (20%):** Detects first real hard cut within `0.2s → 6.6s` (target **`<= 3.8s`**).
- **5-PANEL STRIP PNG:** Saved as `build/hook_strips/<video>_hook_strip.png` (`0.0S | 0.8S | 1.6S | 2.4S | 3.2S`).

### Step 2: Vision AI Audit (Mandatory)
Open the generated strip PNG with your image-viewing tool and inspect all 5 panels:
1. **0.0s Stop-Scroll Test:** Clear unmistakable subject immediately (no black fade-in, no duplicate title card)?
2. **Framing & Polish:** No boxed static headshots floating on black, no headline overlapping card borders, no cropped faces/landmarks?
3. **Mobile Caption Legibility & Safe Zone:** Symmetric max-2-line captions, high contrast, clear of bottom UI and right-side icons?
4. **Living Motion Check:** Visible visual evolution across `0.0s → 3.2s`?

### Step 3: Gate Verdict
- **SHIP (`>= 75/100` AND Vision Pass):** Clear to upload / schedule.
- **WARN (`60–74/100`) / FAIL (`< 60/100` OR red Vision flag):** Name the exact leak and fix before publishing.
