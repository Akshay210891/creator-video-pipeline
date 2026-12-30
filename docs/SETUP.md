# Setup Guide — Local $0 Environment

## 1. Minimum Install (Hook & Script Checkers Only)
`pipeline/script_checker.py` and `pipeline/title.py` need only **Python 3.9+** (zero pip installs).
`pipeline/hook_scorer.py` needs **Python 3.9+ + FFmpeg**.

### macOS
```bash
brew install ffmpeg python3
```

### Ubuntu / Debian
```bash
sudo apt update && sudo apt install -y ffmpeg python3 python3-pip
```

Verify:
```bash
python3 --version
ffmpeg -version | head -n 1
```

---

## 2. Full Video Rendering Install (`pipeline/style_script.py`)

### Edge TTS (free neural voices) & Whisper (word-level captions)
```bash
python3 -m pip install -r pipeline/requirements.txt
```

### HyperFrames (HTML/CSS/GSAP → MP4 vertical renderer)
Install HyperFrames following its official CLI instructions (requires Node.js + Chrome/Chromium). `style_script.py` invokes `hyperframes render` automatically and supports `--workers 1` for low-RAM machines.

*(Tip: If FFmpeg is installed in `~/.local/bin`, `/opt/homebrew/bin`, or `/usr/local/bin`, both `hook_scorer.py` and `style_script.py` auto-detect it.)*

---

## 3. Configure Your Brand
```bash
cp templates/config.example.json config.json
```
Edit `config.json` to customize:
- `brand_name` / `brand_tts_spelling` / `brand_handle`
- `script_checker` word band (`ideal_min_words` / `ideal_max_words`), safety trigger words, and TTS risk words
- `hook_scorer` thresholds (`ship_min_score`, `beat2_max_cut_sec`, `audio_onset_ideal_ms`)
- `voices` (any valid `edge-tts --list-voices` ID)

---

## 4. Test Your Setup (No Rendering Required)
```bash
python3 pipeline/script_checker.py input/script.example.txt
python3 pipeline/title.py --title "The 1927 Call That Cost $75 for 3 Minutes" --thumb "75 DOLLARS?!"
```

Then drop your clips/images in `input/`, save narration to `input/script.txt`, and run:
```bash
python3 pipeline/style_script.py --preset guide --script input/script.txt --output demo_short.mp4
```
