#!/usr/bin/env python3
"""Detect the language of clips and move them into detected/<lang>/.

Two modes:

    quick  one 10-second sample from the start (fast, default) — for inbox
    deep   the whole clip, capped at 60 seconds, given to the model directly —
           used to re-check clips that quick sort left in detected/unknown/

One model load, then a short pass over each clip: decode audio, keep a few
seconds of it, ask faster-whisper's language detector, and move the file.

    ./tools/subtitles/sort.sh                 # clips/inbox -> clips/detected/<lang>
    ./tools/subtitles/sort.sh --dry-run       # report only
    ./tools/subtitles/sort.sh --device cuda --compute-type float16
    ./tools/subtitles/deep-sort.sh            # detected/unknown -> detected/<lang>

Clips whose language is still below `--min-lang-prob` stay in (or go to)
detected/unknown/; deep sort never touches them.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from datetime import datetime
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT = TOOL_DIR.parent.parent
sys.path.insert(0, str(ROOT / "lib"))

import media_paths as mp  # noqa: E402

DEFAULT_MODEL = TOOL_DIR / "models" / "base-lid"
LOCK_FILE = mp.CLIPS_DIR / ".sort.lock"
BORDERLINE_PROB = 0.7
SAMPLE_RATE = 16000
WHISPER_SEGMENT_SECONDS = 30  # language detection works in 30s chunks

# Per-mode defaults.
DEFAULT_SECONDS = {"quick": 10.0, "deep": 60.0}

if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def acquire_lock() -> bool:
    try:
        fd = os.open(LOCK_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    os.write(fd, f"pid={os.getpid()}\n".encode())
    os.close(fd)
    return True


def release_lock() -> None:
    LOCK_FILE.unlink(missing_ok=True)


def validate_language(code: str | None) -> str:
    if not code or not code.isalpha() or not (2 <= len(code) <= 3):
        return mp.UNKNOWN
    return code.lower()


def segments_for(sample: int) -> int:
    """How many 30s chunks the model needs to see all of ``sample``."""
    return max(1, math.ceil(len(sample) / (WHISPER_SEGMENT_SECONDS * SAMPLE_RATE)))


def main() -> None:
    ap = argparse.ArgumentParser(description="Sort clips into detected/<language>/")
    ap.add_argument("--mode", choices=("quick", "deep"), default="quick",
                    help="quick = 10s sample, deep = whole clip up to 60s "
                         "(default: quick)")
    ap.add_argument("--source", type=Path, default=None,
                    help="folder with clips "
                         "(default: deep = clips/detected/unknown, quick = clips/inbox)")
    ap.add_argument("--dest", type=Path, default=mp.DETECTED_DIR,
                    help=f"detected-languages root (default: {mp.DETECTED_DIR})")
    ap.add_argument("--model", type=Path, default=Path(os.environ.get(
        "SUB_LID_MODEL", str(DEFAULT_MODEL))),
        help="local faster-whisper model used only for language detection")
    ap.add_argument("--device", default=os.environ.get("SUB_DEVICE", "cpu"))
    ap.add_argument("--compute-type", default=os.environ.get(
        "SUB_LID_COMPUTE_TYPE", "int8"))
    ap.add_argument("--seconds", type=float, default=None,
                    help="how many seconds of each clip the model hears "
                         "(default: quick 10, deep 60; shorter clips use all of it)")
    ap.add_argument("--min-lang-prob", type=float, default=0.6,
                    help="below this probability the clip is left/put in unknown/ "
                         "(default: 0.6)")
    ap.add_argument("--limit", type=int, default=0, help="stop after N clips")
    ap.add_argument("--dry-run", action="store_true", help="report, do not move")
    args = ap.parse_args()

    seconds = args.seconds if args.seconds is not None else DEFAULT_SECONDS[args.mode]

    source_arg = args.source or (mp.DETECTED_DIR / mp.UNKNOWN
                                 if args.mode == "deep" else mp.INBOX_DIR)
    source = source_arg.expanduser().resolve()
    model_path = args.model.expanduser().resolve()
    if not model_path.exists():
        sys.exit(f"language model not found at {model_path}")
    if not source.is_dir():
        sys.exit(f"source folder not found: {source}")

    mp.ensure_layout()
    videos = list(mp.iter_videos(source, recursive=True))
    if args.limit:
        videos = videos[: args.limit]
    if not videos:
        print(f"no videos in {source} (nothing to sort)")
        return

    if not acquire_lock():
        sys.exit("another sort is already running (remove clips/.sort.lock if stale)")

    try:
        from faster_whisper import WhisperModel
        from faster_whisper.audio import decode_audio

        t0 = time.time()
        model = WhisperModel(str(model_path), device=args.device,
                             compute_type=args.compute_type,
                             cpu_threads=os.cpu_count() or 4)
        print(f"model loaded in {time.time() - t0:.1f}s: {model_path.name} "
              f"({args.mode}: up to {seconds:.0f}s per clip)")

        limit_samples = int(seconds * SAMPLE_RATE)
        results = []
        counts: dict[str, int] = {}
        decisions: dict[str, int] = {}
        borderline = []
        failed = 0

        for i, video in enumerate(videos, 1):
            language = mp.UNKNOWN
            prob = 0.0
            top: list[tuple[str, float]] = []
            seconds_used = 0.0
            try:
                audio = decode_audio(str(video), sampling_rate=SAMPLE_RATE)
                sample = audio[:limit_samples]
                seconds_used = len(sample) / SAMPLE_RATE
                language, prob, probs = model.detect_language(
                    audio=sample, vad_filter=True,
                    language_detection_segments=segments_for(sample))
                top = list(probs or [(language, float(prob))])
                language = validate_language(language)
            except Exception as exc:  # unreadable/decoder errors
                failed += 1
                print(f"[{i}/{len(videos)}] ERROR {video.name}: "
                      f"{type(exc).__name__}: {exc}", file=sys.stderr)

            if prob < args.min_lang_prob:
                lang, decision = mp.UNKNOWN, "below-threshold"
            else:
                lang, decision = language, "confidence"

            dest_dir = args.dest / lang
            moved_to = None
            # Deep sort works on detected/unknown: a clip that is still unknown
            # must stay exactly where it is (never renamed to "name (2)").
            already_in_place = video.parent.resolve() == dest_dir.resolve()
            if not args.dry_run and not already_in_place:
                moved_to = str(mp.move_file(video, dest_dir))

            counts[lang] = counts.get(lang, 0) + 1
            decisions[decision] = decisions.get(decision, 0) + 1
            if lang != mp.UNKNOWN and prob < BORDERLINE_PROB:
                borderline.append({
                    "file": video.name, "language": lang,
                    "probability": round(float(prob), 3),
                    "decision": decision,
                })
            results.append({
                "file": video.name,
                "language": lang,
                "probability": round(float(prob), 3),
                "decision": decision,
                "seconds_used": round(seconds_used, 1),
                "top": [[l, round(float(p), 3)] for l, p in (top or [])[:4]],
                "moved_to": moved_to,
            })
            extra = "" if decision == "confidence" else f" [{decision}]"
            print(f"[{i}/{len(videos)}] {language}:{prob:.2f} "
                  f"{seconds_used:.0f}s{extra} -> {lang}/  {video.name}")

        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report = mp.REPORTS_DIR / f"language-{stamp}.json"
        report.write_text(json.dumps({
            "generated": stamp,
            "mode": args.mode,
            "source": str(source),
            "model": str(model_path),
            "seconds": seconds,
            "min_lang_prob": args.min_lang_prob,
            "dry_run": args.dry_run,
            "counts": counts,
            "decisions": decisions,
            "borderline": borderline,
            "failed": failed,
            "results": results,
        }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        print("\nsummary: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())))
        if borderline:
            print(f"borderline ({args.min_lang_prob:.1f} <= p < {BORDERLINE_PROB:.1f}): "
                  f"{len(borderline)} clip(s) - see report")
        print(f"report: {report}")
        if args.dry_run:
            print("dry-run: nothing moved")
    finally:
        release_lock()


if __name__ == "__main__":
    main()
