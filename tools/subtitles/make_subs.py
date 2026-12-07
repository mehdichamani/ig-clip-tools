#!/usr/bin/env python3
"""Persian subtitles for clips, using a Persian fine-tuned Whisper model.

Runs faster-whisper (CTranslate2 int8, CPU friendly) with:
  * givia/whisper-large-v3-turbo-persian (v4) — ~half the WER of vanilla turbo
  * word-level timestamps straight from Whisper (no separate aligner pass)

Outputs <clip>.fa.srt next to the clip (or in --output-dir). With
--language auto the suffix is .auto.srt. Clips with nothing to transcribe
(silent/music-only, no audio stream) get a <clip>.subs-skip marker so later
runs do not reprocess them.

Usage:
    ./tools/subtitles/run.sh clips/detected/fa
    ./tools/subtitles/run.sh --random
    ./tools/subtitles/run.sh --legacy --random 3 --model /path/to/model
"""
from __future__ import annotations

import argparse
import glob
import os
import random
import sys
import textwrap
import time
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT = TOOL_DIR.parent.parent
sys.path.insert(0, str(ROOT / "lib"))

import media_paths as mp  # noqa: E402

# Windows consoles default to a legacy code page (cp1252/cp437) and crash on
# Persian file names. Force UTF-8 on the output streams; the launchers also run
# `chcp 65001` so the text is actually rendered correctly.
if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass

MODELS_DIR = TOOL_DIR / "models"
DEFAULT_MODEL = MODELS_DIR / "fa-turbo"

MAX_LINE = 38
MAX_LINES = 2
MAX_CUE_CHARS = MAX_LINE * MAX_LINES - 6   # leaves room for wrapping slack
PAUSE_BREAK = 0.8          # seconds of silence that force a new cue
SENTENCE_ENDS = ".!?؟…"


LEGACY_DIRS = [ROOT / "clips" / "saved", ROOT / "clips" / "downloaded"]
VIDEO_SUFFIXES = mp.VIDEO_SUFFIXES


def clip_folders(legacy: bool = False) -> list[Path]:
    """Where clips live: detected/<lang>/ (or the old saved + downloaded)."""
    if legacy:
        found = [d for d in LEGACY_DIRS if d.is_dir()]
        if found:
            return found
    if mp.DETECTED_DIR.is_dir():
        found = [d for d in sorted(mp.DETECTED_DIR.iterdir()) if d.is_dir()]
        if found:
            return found
    return []


def pick_random(count: int, legacy: bool = False) -> list[Path]:
    folders = clip_folders(legacy)
    if not folders:
        sys.exit(f"no clips folder at {mp.DETECTED_DIR}\n"
                 "sort clips into clips/inbox and run sort.sh, or pass paths directly\n"
                 '(legacy layout: add --legacy, e.g. run.cmd --legacy "..\\..\\clips\\downloaded")')
    videos = [p for folder in folders for p in folder.iterdir()
              if p.suffix.lower() in VIDEO_SUFFIXES]
    if not videos:
        sys.exit("no videos found in " + ", ".join(str(d) for d in folders))
    random.seed()
    return random.sample(videos, min(count, len(videos)))


def probe(path: Path) -> dict:
    """Media info via PyAV, so no ffprobe/ffmpeg binary is needed."""
    try:
        import av

        with av.open(str(path)) as container:
            duration = (container.duration or 0) / av.time_base
            if not duration:
                duration = max(
                    (float(s.duration * s.time_base)
                     for s in container.streams if s.duration),
                    default=0.0,
                )
            has_audio = any(s.type == "audio" for s in container.streams)
    except Exception:
        return {"duration": 0.0, "has_audio": True}  # let the decoder decide
    return {"duration": float(duration), "has_audio": has_audio}


def srt_timestamp(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def cue_text(words: list) -> str:
    text = " ".join(w.word.strip() for w in words).strip()
    for old, new in ((" ,", "،"), (" .", "."), (" ؟", "؟"), (" !", "!")):
        text = text.replace(old, new)
    lines = textwrap.wrap(text, width=MAX_LINE) or [text]
    return "\n".join(lines)


def build_cues(segments) -> tuple[list[tuple[float, float, str]], int]:
    """Group word timings into 1-2 line subtitles."""
    cues: list[tuple[float, float, str]] = []
    current: list = []
    n_segments = 0

    def length(words: list) -> int:
        return sum(len(w.word.strip()) for w in words) + max(len(words) - 1, 0)

    def flush() -> None:
        if not current:
            return
        start = current[0].start if current[0].start is not None else 0.0
        end = current[-1].end if current[-1].end is not None else start
        text = cue_text(current)
        # ignore stray 0.3-0.6 s blips that Whisper invents on music/noise
        if text and not (end - start < 0.6 and len(text) < 12):
            cues.append((start, max(end, start + 0.2), text))
        current.clear()

    for seg in segments:
        n_segments += 1
        words = list(getattr(seg, "words", None) or [])
        if not words:
            words = [type("W", (), {
                "word": seg.text, "start": seg.start, "end": seg.end})()]
        first_of_segment = True
        for w in words:
            txt = w.word.strip()
            if not txt:
                continue
            # Whisper repeats the last word across internal chunk boundaries
            # ("... فقط" + "فقط یه روز ...").
            if first_of_segment and current and txt == current[-1].word.strip():
                first_of_segment = False
                continue
            first_of_segment = False
            # Whisper sometimes ends a chunk with one letter that the next
            # chunk repeats ("... صورتش، چ" + "چشمش ..."). Merge it back.
            if current:
                prev = current[-1]
                stray = prev.word.strip()
                if len(stray) == 1 and txt.startswith(stray) and len(txt) > 1:
                    w = type("W", (), {"word": txt, "start": prev.start, "end": w.end})()
                    current.pop()
                    if not current:
                        current.append(w)
                        continue
                gap = (w.start or 0) - (current[-1].end or 0)
                if gap >= PAUSE_BREAK:
                    flush()
                elif length(current + [w]) > MAX_CUE_CHARS:
                    flush()
                elif current[-1].word.strip().endswith(tuple(SENTENCE_ENDS)) \
                        and length(current) > MAX_CUE_CHARS * 0.5:
                    flush()
            current.append(w)
    flush()
    return cues, n_segments


def write_srt(cues: list[tuple[float, float, str]], path: Path) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for i, (start, end, text) in enumerate(cues, 1):
            fh.write(f"{i}\n{srt_timestamp(start)} --> {srt_timestamp(end)}\n"
                     f"{text}\n\n")


SKIP_MARKER = ".subs-skip"
SUBTITLE_TAGS = ("fa", "auto", "en")


def load_model(model_path: Path, device: str, compute_type: str):
    """Load the model once per run: reloading it per clip costs seconds each."""
    from faster_whisper import WhisperModel

    return WhisperModel(
        str(model_path), device=device, compute_type=compute_type,
        cpu_threads=os.cpu_count() or 4,
    )


def existing_output(video: Path, out_dir: Path) -> Path | None:
    """A subtitle from an earlier run, in any language, or a skip marker."""
    for tag in SUBTITLE_TAGS:
        candidate = out_dir / f"{video.stem}.{tag}.srt"
        if candidate.exists():
            return candidate
    marker = out_dir / f"{video.stem}{SKIP_MARKER}"
    return marker if marker.exists() else None


def already_subtitled(video: Path) -> Path | None:
    """A subtitle from an earlier run that already sits in subtitled/<lang>/."""
    lang = mp.language_of(video)
    if not lang:
        return None
    for tag in SUBTITLE_TAGS:
        candidate = mp.subtitled_dir(lang) / f"{video.stem}.{tag}.srt"
        if candidate.exists():
            return candidate
    return None


def finalize(video: Path, srt_path: Path, args) -> Path:
    """Move a video and its subtitle into subtitled/<lang>/ after success."""
    if args.no_move or args.output_dir:
        return srt_path
    lang = mp.language_of(video)
    if not lang:
        return srt_path
    dest = mp.subtitled_dir(lang)
    if video.parent.resolve() == dest.resolve():
        return srt_path
    new_video, new_srt = mp.move_pair(video, srt_path, dest)
    print(f"  moved -> {new_video.parent}")
    return new_srt


def mark_no_text(video: Path, out_dir: Path, reason: str) -> None:
    """Record clips with no audio/speech so later runs skip them too."""
    marker = out_dir / f"{video.stem}{SKIP_MARKER}"
    marker.write_text(reason + "\n", encoding="utf-8")
    print(f"  marked '{reason}': {marker.name}")


def make_subtitles(
    video: Path,
    out_dir: Path | None,
    model,
    language: str | None,
    beam_size: int,
    force: bool,
) -> Path | None:
    out_dir = out_dir or video.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    srt_path = out_dir / f"{video.stem}.{language or 'auto'}.srt"
    if force:
        (out_dir / f"{video.stem}{SKIP_MARKER}").unlink(missing_ok=True)
    else:
        already = existing_output(video, out_dir)
        if already is not None:
            print(f"skip (done): {already}")
            return srt_path

    info = probe(video)
    if not info["has_audio"]:
        print(f"skip (no audio stream): {video}")
        mark_no_text(video, out_dir, "no audio stream")
        return None

    print(f"\n=== {video.name}  ({info['duration']:.0f}s) ===")
    t0 = time.time()
    segments, tr_info = model.transcribe(
        str(video),
        language=language,
        beam_size=beam_size,
        vad_filter=True,
        word_timestamps=True,
        condition_on_previous_text=False,  # avoids repeated/hallucinated text
    )
    cues, n_segments = build_cues(segments)
    print(f"  language={tr_info.language} ({tr_info.language_probability:.2f}), "
          f"{n_segments} segments -> {len(cues)} cues in {time.time() - t0:.0f}s")
    if not cues:
        print("  no speech found (music/silence) - no subtitle written")
        mark_no_text(video, out_dir, f"no speech ({tr_info.language})")
        return None
    write_srt(cues, srt_path)
    print(f"  -> {srt_path}")
    return srt_path


def main() -> None:
    ap = argparse.ArgumentParser(description="Persian subtitles with faster-whisper")
    ap.add_argument("videos", nargs="*", type=Path, help="video files")
    ap.add_argument("--random", nargs="?", const=1, type=int, metavar="N",
                    help="pick N random videos from clips/saved + clips/downloaded (default 1)")
    ap.add_argument("--output-dir", type=Path, help="where to write .srt files")
    ap.add_argument("--model", type=Path, default=Path(os.environ.get(
        "SUB_MODEL", str(DEFAULT_MODEL))),
        help="local faster-whisper model dir (default: models/fa-turbo)")
    ap.add_argument("--language", default=os.environ.get("SUB_LANG", "fa"),
                    help="language code, or 'auto' to detect (default fa)")
    ap.add_argument("--device", default=os.environ.get("SUB_DEVICE", "cpu"))
    ap.add_argument("--compute-type", default=os.environ.get("SUB_COMPUTE_TYPE", "int8"))
    ap.add_argument("--beam-size", type=int, default=5)
    ap.add_argument("--force", action="store_true", help="overwrite existing .srt")
    ap.add_argument("--legacy", action="store_true",
                    help="use the old clips/saved + clips/downloaded folders")
    ap.add_argument("--recursive", action="store_true",
                    help="descend into subfolders when a directory is given")
    ap.add_argument("--no-move", action="store_true",
                    help="keep videos in detected/<lang>/ after subtitling")
    args = ap.parse_args()

    model_path = args.model.expanduser().resolve()
    if not (model_path / "model.bin").exists():
        sys.exit(f"model not found at {model_path}\n"
                 "run setup: setup-windows.cmd (Windows) or ./tools/subtitles/setup.sh")

    videos: list[Path] = list(args.videos)
    if args.random:
        videos += pick_random(args.random, args.legacy)
    if not videos:
        ap.error("give one or more video files, or --random")

    language = None if args.language.lower() == "auto" else args.language

    # Accept files, directories, and glob patterns (Windows cmd does not
    # expand wildcards itself).
    videos_expanded: list[Path] = []
    for v in videos:
        raw = str(v.expanduser())
        if v.is_dir():
            pattern = v.rglob("*") if args.recursive else v.iterdir()
            videos_expanded.extend(sorted(
                p for p in pattern
                if p.is_file() and p.suffix.lower() in VIDEO_SUFFIXES))
        elif any(ch in raw for ch in "*?["):
            videos_expanded.extend(sorted(Path(p) for p in glob.glob(raw)))
        else:
            videos_expanded.append(v)

    if not videos_expanded:
        sys.exit("no matching video files found")

    if not args.legacy:
        mp.ensure_layout()

    model = None
    ok = skipped = no_text = fail = 0
    for v in videos_expanded:
        v = v.expanduser().resolve()
        if not v.exists():
            print(f"skip (missing): {v}", file=sys.stderr)
            fail += 1
            continue
        if not args.force:
            landed = already_subtitled(v)
            if landed is not None:
                print(f"skip (already subtitled): {landed}")
                skipped += 1
                continue
        out_dir = args.output_dir or v.parent
        try:
            out_dir.mkdir(parents=True, exist_ok=True)
            done = None if args.force else existing_output(v, out_dir)
            if done is not None:
                print(f"skip (done): {done}")
                skipped += 1
                continue
            if model is None:
                model = load_model(model_path, args.device, args.compute_type)
            result = make_subtitles(v, out_dir, model, language,
                                    args.beam_size, args.force)
            if result is None:
                no_text += 1
            else:
                finalize(v, result, args)
                ok += 1
        except Exception as e:
            fail += 1
            print(f"error {v.name}: {type(e).__name__}: {e}", file=sys.stderr)

    print(f"\nfinished: {ok} ok, {skipped} already done, "
          f"{no_text} no speech, {fail} failed")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
