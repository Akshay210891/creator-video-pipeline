#!/usr/bin/env python3
"""
Pre-TTS Script Hook & Retention Checker (Local, $0, Zero Python Dependencies)
Reads optional config.json from the repo root (falling back to templates/config.example.json
or built-in defaults) so every creator can customize word count, brand spelling, safety words,
and banned sign-offs without touching code.

Usage:
  python3 pipeline/script_checker.py input/script.example.txt [--json]
  python3 pipeline/script_checker.py --text "Your script here..."
"""

import argparse
import json
import os
import re
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

DEFAULT_CFG = {
    "brand_name": "MyChannel",
    "brand_tts_spelling": "My Channel",
    "script_checker": {
        "words_per_second_estimate": 2.30,
        "ideal_min_words": 45,
        "ideal_max_words": 64,
        "warn_min_words": 38,
        "warn_max_words": 72,
        "max_avg_words_per_sentence": 17,
        "max_sentence_words": 26,
        "safety_triggers_in_hook": [
            "gun", "guns", "bullet", "bullets", "kill", "killed", "killing",
            "massacre", "murder", "murdered", "blood", "bloody", "dead",
            "revenge", "bomb", "bombs", "execute", "executed", "execution",
        ],
        "tts_pronunciation_risks": [
            "goosebumps", "epitome", "quixotic", "bourgeois", "hyperbole", "draught",
        ],
        "banned_signoff_regex": r"comment below[\s—,-]+and follow my\s*channel\.?$",
    },
}


def load_config() -> dict:
    for candidate in (
        os.path.join(REPO_ROOT, "config.json"),
        os.path.join(REPO_ROOT, "templates", "config.example.json"),
    ):
        if os.path.exists(candidate):
            try:
                user_cfg = json.load(open(candidate, encoding="utf-8"))
                merged = json.loads(json.dumps(DEFAULT_CFG))
                for k in ("brand_name", "brand_tts_spelling"):
                    if k in user_cfg:
                        merged[k] = user_cfg[k]
                if "script_checker" in user_cfg:
                    merged["script_checker"].update(user_cfg["script_checker"])
                return merged
            except Exception:
                pass
    return DEFAULT_CFG


CFG = load_config()
SC = CFG["script_checker"]

FILLER_OPEN_RE = re.compile(
    r"^\s*(did you know|hey guys|welcome back|in this video|let me tell you|have you ever wondered)\b",
    re.I,
)
TODAY_IN_OPEN_RE = re.compile(r"^\s*today in \d{4}\b", re.I)

BEAT2_DATE_RESET_RE = re.compile(
    r"^\s*(on (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|"
    r"born (on )?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|"
    r"in \d{4},|december \d+|january \d+|february \d+|march \d+|april \d+|"
    r"may \d+|june \d+|july \d+|august \d+|september \d+|october \d+|november \d+|"
    r"it was (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec))",
    re.I,
)

NUM_OR_UNIT_RE = re.compile(
    r"\b(\d[\d,.]*\s?(%|k|m|x|s|h|days?|years?|cents?|dollars?|rupees?|francs?|feet|miles?)?|\$\d[\d,.]*|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|twenty|ninety|hundred|thousand|million|billion)\b",
    re.I,
)

TENSION_OPEN_RE = re.compile(
    r"\b(why|how|what|yet|but|never|before|until|instead|only|zero|first|last|refused|missed|"
    r"secretly|quietly|insane|banned|hijacked|ran away|runs away|alone|without|stopped|spent|"
    r"doubled|walked away|lost|cost|imprisoned|jail|prison|silence|war|empire|fight|free)\b|[—?!]",
    re.I,
)

SELF_RESOLVE_RE = re.compile(r"\b(because|which means|so that|that is why)\b", re.I)
BINARY_CTA_RE = re.compile(
    r"\b(or|vs\.?|versus|yes or no|true or false|which|would you|do you think|pick one|agree)\b",
    re.I,
)


def split_sentences(text: str) -> list:
    clean = re.sub(r"\s+", " ", text.strip())
    if not clean:
        return []
    return [p.strip() for p in re.split(r"(?<=[.!?])\s+", clean) if p.strip()]


def tokenize_words(text: str) -> list:
    return re.findall(r"[A-Za-z0-9'$’-]+", text)


def analyze_script(text: str, source: str = "<text>", cfg: dict = None) -> dict:
    active = cfg or CFG
    sc = active["script_checker"]
    wps = float(sc["words_per_second_estimate"])
    ideal_lo, ideal_hi = int(sc["ideal_min_words"]), int(sc["ideal_max_words"])
    warn_lo, warn_hi = int(sc["warn_min_words"]), int(sc["warn_max_words"])
    max_avg_s = float(sc["max_avg_words_per_sentence"])
    max_s = int(sc["max_sentence_words"])
    safety_triggers = {w.lower() for w in sc["safety_triggers_in_hook"]}
    tts_risks = {w.lower() for w in sc["tts_pronunciation_risks"]}
    banned_re = re.compile(sc["banned_signoff_regex"], re.I) if sc.get("banned_signoff_regex") else None

    clean = re.sub(r"\s+", " ", text.strip())
    sentences = split_sentences(clean)
    all_words = tokenize_words(clean)
    wc = len(all_words)
    est_sec = round(wc / wps, 1) if wc else 0.0

    # Include sentence 2 in the hook window if sentence 1 is ultra-punchy (< 7 words)
    if not sentences:
        hook_text, beat2_text = "", ""
    elif len(tokenize_words(sentences[0])) < 7 and len(sentences) >= 2:
        hook_text = f"{sentences[0]} {sentences[1]}"
        beat2_text = sentences[2] if len(sentences) >= 3 else ""
    else:
        hook_text = sentences[0]
        beat2_text = sentences[1] if len(sentences) >= 2 else ""

    hook_words = tokenize_words(hook_text)
    first_16 = " ".join(all_words[:16]).lower()
    tail_text = " ".join(sentences[-2:]) if len(sentences) >= 2 else clean

    flags, notes = [], []

    # 1. Length & Duration Band (25%)
    if wc == 0:
        score_length = 0
    elif ideal_lo <= wc <= ideal_hi:
        score_length = 100
    elif warn_lo <= wc < ideal_lo or ideal_hi < wc <= warn_hi:
        score_length = 82
    elif (warn_lo - 8) <= wc < warn_lo or warn_hi < wc <= (warn_hi + 13):
        score_length = 64
    else:
        score_length = 38
    if wc > warn_hi:
        flags.append(f"TOO LONG ({wc} words / ~{est_sec}s): Trim toward {ideal_lo}–{ideal_hi} words for stronger completion.")
    elif wc < warn_lo:
        flags.append(f"TOO SHORT ({wc} words / ~{est_sec}s): Aim for {ideal_lo}–{ideal_hi} words so the payoff lands cleanly.")

    # 2. Opening Hook & Open-Loop (20%)
    has_num = bool(NUM_OR_UNIT_RE.search(hook_text))
    proper_nouns = sum(1 for tok in hook_text.split()[1:] if tok[:1].isupper())
    tension_hits = len(TENSION_OPEN_RE.findall(hook_text))
    self_resolved = bool(SELF_RESOLVE_RE.search(hook_text))
    filler_open = bool(FILLER_OPEN_RE.search(hook_text))
    today_in_open = bool(TODAY_IN_OPEN_RE.search(hook_text))

    score_hook = 42 + (20 if has_num else 0) + min(18, proper_nouns * 9) + min(28, tension_hits * 14)
    if self_resolved:
        score_hook -= 18
        flags.append("SELF-RESOLVING HOOK: 'because / which means' gives away the payoff inside the hook — save the reason for Beat 2.")
    if filler_open:
        score_hook -= 30
        flags.append("FILLER OPENER: Skip 'Did you know / Hey guys / Welcome back' — lead straight with conflict, number, or stakes.")
    if today_in_open:
        score_hook -= 10
        notes.append("RECURRING 'Today in YYYY' OPENER: Keep <= 20% of uploads; rotate hook styles across your batch.")
    score_hook = max(0, min(100, score_hook))

    # 3. Beat-2 Cliff Safety (20%)
    b2_reset = bool(beat2_text and BEAT2_DATE_RESET_RE.search(beat2_text))
    if b2_reset:
        score_beat2 = 55
        notes.append(f"BEAT-2 DATE RESET: Sentence after hook starts with a date ('{beat2_text[:36]}...'). Lead with action/stakes first.")
    else:
        score_beat2 = 100

    # 4. Safety & TTS Pronunciation Gate (15%)
    hook_tokens_lower = {re.sub(r"[^a-z]", "", w.lower()) for w in first_16.split()}
    bad_safety = sorted(hook_tokens_lower & safety_triggers)
    all_lower = {re.sub(r"[^a-z]", "", w.lower()) for w in all_words}
    bad_tts = sorted(all_lower & tts_risks)

    brand = active.get("brand_name", "")
    brand_tts = active.get("brand_tts_spelling", brand)
    brand_mismatch = bool(
        brand and brand_tts and brand.lower() != brand_tts.lower()
        and re.search(rf"\b{re.escape(brand)}\b", clean, re.I)
    )

    score_safety = 100
    if bad_safety:
        score_safety -= 45
        flags.append(f"SAFETY TRIGGER in hook: {bad_safety}. Replace with clean intrigue to avoid feed soft-throttling.")
    if bad_tts:
        score_safety -= 20
        flags.append(f"TTS PRONUNCIATION RISK: {bad_tts}. Swap for crisp words TTS engines read cleanly.")
    if brand_mismatch:
        score_safety -= 10
        notes.append(f"BRAND TTS SPELLING: Write '{brand_tts}' in narration script so TTS pronounces it cleanly; show '{brand}' in captions.")
    score_safety = max(0, min(100, score_safety))

    # 5. Ending Engagement Trigger (10%)
    has_question = "?" in tail_text
    has_binary = bool(BINARY_CTA_RE.search(tail_text)) and has_question
    banned_end = bool(banned_re and banned_re.search(clean))
    if banned_end:
        score_ending = 45
        flags.append("REPETITIVE SIGN-OFF: Replace boilerplate CTA with a topic-specific or binary question.")
    elif has_binary:
        score_ending = 100
    elif has_question:
        score_ending = 85
    else:
        score_ending = 60
        notes.append("NO CLOSING QUESTION: Adding a 1-second binary/topic question helps turn viewers into commenters.")

    # 6. Rhythm & Pacing (10%)
    sent_lens = [len(tokenize_words(s)) for s in sentences] if sentences else [0]
    avg_sent_len = round(sum(sent_lens) / max(1, len(sent_lens)), 1)
    max_sent_len = max(sent_lens) if sent_lens else 0
    if avg_sent_len <= max_avg_s and max_sent_len <= max_s:
        score_rhythm = 100
    elif avg_sent_len <= (max_avg_s + 4) and max_sent_len <= (max_s + 6):
        score_rhythm = 80
    else:
        score_rhythm = 52
        flags.append(f"RUN-ON PACING (avg {avg_sent_len}w, max {max_sent_len}w/sentence): Break long sentences for crisper visual cuts.")

    overall = round(
        0.25 * score_length
        + 0.20 * score_hook
        + 0.20 * score_beat2
        + 0.15 * score_safety
        + 0.10 * score_ending
        + 0.10 * score_rhythm
    )
    if bad_safety or filler_open:
        overall = min(overall, 64)

    verdict = "STRONG" if overall >= 75 else ("WARN" if overall >= 60 else "FIX")

    return {
        "checker_version": "creator_script_v1",
        "source": source,
        "metrics": {
            "word_count": wc,
            "est_duration_sec": est_sec,
            "sentence_count": len(sentences),
            "avg_words_per_sentence": avg_sent_len,
            "max_words_per_sentence": max_sent_len,
            "hook_text": hook_text,
            "hook_word_count": len(hook_words),
            "beat2_date_reset": b2_reset,
            "filler_opener": filler_open,
            "today_in_opener": today_in_open,
            "self_resolving_hook": self_resolved,
            "safety_triggers": bad_safety,
            "tts_risks": bad_tts,
            "binary_or_question_cta": has_binary or has_question,
            "banned_signoff": banned_end,
        },
        "scores": {
            "length_band": score_length,
            "hook_open_loop": score_hook,
            "beat2_cliff_safety": score_beat2,
            "safety_and_tts": score_safety,
            "ending_cta": score_ending,
            "rhythm": score_rhythm,
            "overall": overall,
            "verdict": verdict,
        },
        "flags": flags,
        "notes": notes,
    }


def print_report(r: dict) -> None:
    s, m = r["scores"], r["metrics"]
    print(f"\n  SCRIPT HOOK CHECK: {os.path.basename(r['source'])}")
    print("  " + "-" * 72)
    print(f"    LENGTH BAND (25%)     {s['length_band']:3d}  {'#' * (s['length_band'] // 5)}  ({m['word_count']} words, ~{m['est_duration_sec']}s)")
    print(f"    HOOK OPEN-LOOP (20%)  {s['hook_open_loop']:3d}  {'#' * (s['hook_open_loop'] // 5)}  ({m['hook_word_count']}w hook)")
    print(f"    BEAT-2 CLIFF (20%)    {s['beat2_cliff_safety']:3d}  {'#' * (s['beat2_cliff_safety'] // 5)}  (date_reset={m['beat2_date_reset']})")
    print(f"    SAFETY & TTS (15%)    {s['safety_and_tts']:3d}  {'#' * (s['safety_and_tts'] // 5)}  (triggers={len(m['safety_triggers'])}, tts={len(m['tts_risks'])})")
    print(f"    ENDING CTA (10%)      {s['ending_cta']:3d}  {'#' * (s['ending_cta'] // 5)}  (question={m['binary_or_question_cta']})")
    print(f"    RHYTHM (10%)          {s['rhythm']:3d}  {'#' * (s['rhythm'] // 5)}  (avg {m['avg_words_per_sentence']}w/sent)")
    print("  " + "-" * 72)
    print(f"    OVERALL VERDICT       {s['overall']:3d} / 100   [{s['verdict']}]")
    if r["flags"]:
        print("\n  MUST FIX BEFORE TTS:")
        for fl in r["flags"]:
            print(f"    ! {fl}")
    if r["notes"]:
        print("\n  NOTES:")
        for nt in r["notes"]:
            print(f"    - {nt}")
    if not r["flags"] and not r["notes"]:
        print("\n  ALL PRE-TTS SCRIPT CHECKS PASSED.")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Pre-TTS script hook & retention checker.")
    parser.add_argument("script", nargs="?", help="Path to narration script (.txt)")
    parser.add_argument("--text", help="Check raw script text directly")
    parser.add_argument("--json", action="store_true", help="Output machine-readable JSON")
    args = parser.parse_args()

    if args.text is not None:
        report = analyze_script(args.text, source="<inline>")
    elif args.script:
        if not os.path.exists(args.script):
            print(f"Error: script not found: {args.script}", file=sys.stderr)
            sys.exit(1)
        report = analyze_script(open(args.script, encoding="utf-8").read(), source=args.script)
    else:
        parser.print_help()
        sys.exit(1)

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)
    sys.exit(0 if report["scores"]["verdict"] != "FIX" else 2)


if __name__ == "__main__":
    main()
