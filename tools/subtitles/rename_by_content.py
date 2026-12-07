#!/usr/bin/env python3
"""Rename finished clips after their subtitle content.

Reads ``clips/subtitled/<lang>/<name>.<lang>.srt``, takes the spoken text and
asks Gemini for a short, specific title in the clip's own language. Then it
renames the video and its subtitle together, so the pair stays intact.

Usage:
    # what would change (default: dry run, writes clips/_reports/rename-preview.tsv)
    python3 tools/subtitles/rename_by_content.py

    # apply the planned names (writes a revert log next to the preview)
    python3 tools/subtitles/rename_by_content.py --apply

    # undo the last (or a specific) apply
    python3 tools/subtitles/rename_by_content.py --revert clips/_reports/rename-log-<stamp>.json

Titles are cached in ``clips/_reports/titles-cache.json`` (keyed by a hash of
the transcript), so a second run costs no API calls.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
ROOT = TOOL_DIR.parent.parent

CLIPS = ROOT / "clips"
SUBTITLED = CLIPS / "subtitled"
REPORTS = CLIPS / "_reports"
CACHE_FILE = REPORTS / "titles-cache.json"

VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".webm", ".m4v"}

MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash"]
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

PROMPT = (
    "You name short social-media video clips from their transcript.\n"
    "Rules: use the SAME language as the transcript; 3-7 words; concrete and "
    "specific to the content; no clickbait, no quotes, no hashtags, no trailing "
    "period, no ellipsis; avoid characters \\ / : * ? \" < > |\n"
    "Return ONLY a JSON array of objects with keys id and title, in input order.\n\n"
)

# Windows-invalid characters, control chars, bidi marks and zero-width joiners.
BAD_CHARS = re.compile(
    "[\\\\/:*?\"<>|\\x00-\\x1f\\x7f"
    "\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069\\ufeff]"
)
RESERVED = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


@dataclass
class Pair:
    lang: str
    video: Path
    srt: Path


# ---------------------------------------------------------------- utilities

def load_env() -> None:
    """Load KEY=VALUE lines from the repo .env without extra dependencies."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def excerpt(srt: Path, limit: int = 900) -> str:
    text = srt.read_text(encoding="utf-8", errors="replace")
    spoken = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().isdigit() and "-->" not in line
    ]
    return " ".join(spoken)[:limit]


def digest(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def sanitize(title: str, limit: int = 80) -> str:
    title = title.replace("\u2026", "").replace("...", " ")
    title = BAD_CHARS.sub(" ", title)
    title = re.sub(r"\s+", " ", title).strip()
    title = title.strip(" .-–—'\"«»")
    if not title:
        return "untitled"
    if title.casefold() in RESERVED:
        title = f"clip {title}"
    if len(title) > limit:
        title = title[:limit].rstrip(" .-–—'\"«»")
    return title


def find_pairs(langs: list[str]) -> list[Pair]:
    pairs: list[Pair] = []
    for lang in langs:
        folder = SUBTITLED / lang
        if not folder.is_dir():
            continue
        videos: dict[str, Path] = {}
        for p in folder.iterdir():
            if p.is_file() and p.suffix.lower() in VIDEO_EXTS:
                videos.setdefault(p.stem, p)
        for srt in sorted(folder.glob(f"*.{lang}.srt")):
            stem = srt.name[: -(len(lang) + 5)]
            video = videos.get(stem)
            if video is None:
                print(f"  skip (no video): {srt.name}")
                continue
            pairs.append(Pair(lang, video, srt))
    return pairs


# ------------------------------------------------------------------ gemini

def call_gemini(model: str, batch: list[tuple[str, str]], key: str) -> list[str]:
    payload = {
        "contents": [{"parts": [{"text": PROMPT + json.dumps(
            [{"id": i, "lang": lang, "text": text}
             for i, (lang, text) in enumerate(batch)],
            ensure_ascii=False,
        )}]}],
        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        API.format(model=model, key=key),
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=180) as resp:
        data = json.load(resp)
    raw = data["candidates"][0]["content"]["parts"][0]["text"]
    rows = json.loads(raw)
    out = [""] * len(batch)
    for row in rows:
        out[int(row["id"])] = str(row["title"])
    return out


def titles_for(pairs: list[Pair], cache: dict, batch_size: int = 20) -> dict[str, str]:
    """Map sha1(transcript) -> title, reusing the cache and calling the API once."""
    key = os.environ.get("GEMINI_API_KEY")
    todo: list[tuple[str, str, str]] = []  # (digest, lang, text)
    for pair in pairs:
        text = excerpt(pair.srt)
        d = digest(text)
        if d not in cache and (d, pair.lang, text) not in todo:
            todo.append((d, pair.lang, text))
    if not todo:
        return cache
    if not key:
        raise SystemExit("GEMINI_API_KEY missing (put it in the repo .env)")

    print(f"asking Gemini for {len(todo)} titles...")
    for start in range(0, len(todo), batch_size):
        chunk = todo[start:start + batch_size]
        batch = [(lang, text) for _, lang, text in chunk]
        for model in MODELS:
            for attempt in range(3):
                try:
                    got = call_gemini(model, batch, key)
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code in (400, 404) and attempt == 2:
                        print(f"  {model}: HTTP {exc.code}, trying next model")
                    elif exc.code == 429:
                        time.sleep(15)
                        continue
                    time.sleep(3 * (attempt + 1))
                except Exception as exc:  # network hiccup
                    print(f"  {model} attempt {attempt + 1}: {exc}")
                    time.sleep(3 * (attempt + 1))
            else:
                continue
            for (d, lang, _), title in zip(chunk, got):
                cache[d] = {"lang": lang, "title": title}
            print(f"  {start + len(chunk)}/{len(todo)} done ({model})")
            break
        else:
            raise SystemExit(f"Gemini failed for batch starting at {start}")
        time.sleep(1)
    return cache


# -------------------------------------------------------------------- plan

def build_plan(pairs: list[Pair], cache: dict) -> list[dict]:
    used: dict[tuple[str, str], int] = {}
    rows: list[dict] = []
    for pair in pairs:
        text = excerpt(pair.srt)
        entry = cache.get(digest(text), {})
        base = sanitize(entry.get("title", "")) or sanitize(pair.video.stem)
        folder_key = pair.lang
        used[(folder_key, base.casefold())] = used.get((folder_key, base.casefold()), 0) + 1
        n = used[(folder_key, base.casefold())]
        name = base if n == 1 else f"{base} ({n})"

        target = pair.video.with_name(f"{name}{pair.video.suffix}")
        bump = n
        while target.exists() and target.stem != pair.video.stem:
            bump += 1
            name = f"{base} ({bump})"
            target = pair.video.with_name(f"{name}{pair.video.suffix}")

        rows.append({
            "lang": pair.lang,
            "old_video": pair.video.relative_to(CLIPS).as_posix(),
            "new_video": target.relative_to(CLIPS).as_posix(),
            "old_srt": pair.srt.relative_to(CLIPS).as_posix(),
            "new_srt": pair.srt.with_name(f"{name}.{pair.lang}.srt").relative_to(CLIPS).as_posix(),
            "title": name,
        })
    return rows


def write_preview(rows: list[dict]) -> Path:
    REPORTS.mkdir(parents=True, exist_ok=True)
    tsv = REPORTS / "rename-preview.tsv"
    lines = ["lang\told\tnew"]
    lines += [f"{r['lang']}\t{r['old_video']}\t{r['new_video']}" for r in rows]
    tsv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (REPORTS / "rename-preview.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    changed = sum(1 for r in rows if r["old_video"] != r["new_video"])
    print(f"\npreview: {tsv}  ({changed} of {len(rows)} would change)")
    return tsv


# ------------------------------------------------------------------- apply

def apply_plan(rows: list[dict]) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    log = REPORTS / f"rename-log-{stamp}.json"
    done: list[dict] = []
    for row in rows:
        if row["old_video"] == row["new_video"]:
            continue
        old_v, new_v = CLIPS / row["old_video"], CLIPS / row["new_video"]
        old_s, new_s = CLIPS / row["old_srt"], CLIPS / row["new_srt"]
        if not old_v.exists() or not old_s.exists():
            print(f"  skip (missing): {row['old_video']}")
            continue
        if new_v.exists() or new_s.exists():
            print(f"  skip (target exists): {row['new_video']}")
            continue
        old_v.rename(new_v)
        old_s.rename(new_s)
        done.append(row)
    REPORTS.mkdir(parents=True, exist_ok=True)
    log.write_text(json.dumps({"stamp": stamp, "renames": done},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"renamed {len(done)} pairs; log: {log}")
    return log


def revert(log_path: Path) -> None:
    data = json.loads(log_path.read_text(encoding="utf-8"))
    back = 0
    for row in reversed(data.get("renames", [])):
        new_v, old_v = CLIPS / row["new_video"], CLIPS / row["old_video"]
        new_s, old_s = CLIPS / row["new_srt"], CLIPS / row["old_srt"]
        if new_v.exists() and not old_v.exists():
            new_v.rename(old_v)
            new_s.rename(old_s)
            back += 1
        else:
            print(f"  skip (already reverted?): {row['new_video']}")
    print(f"reverted {back} pairs")


# -------------------------------------------------------------------- main

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", nargs="+", default=["fa", "en"],
                    help="folders under clips/subtitled (default: fa en)")
    ap.add_argument("--limit", type=int, help="only plan this many clips")
    ap.add_argument("--apply", action="store_true", help="rename files (default: preview)")
    ap.add_argument("--revert", type=Path, help="undo a rename log")
    ap.add_argument("--no-cache", action="store_true", help="ignore cached titles")
    args = ap.parse_args()

    if args.revert:
        revert(args.revert)
        return 0

    load_env()
    cache: dict = {}
    if CACHE_FILE.exists() and not args.no_cache:
        cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))

    pairs = find_pairs(args.lang)
    if args.limit:
        pairs = pairs[: args.limit]
    print(f"{len(pairs)} subtitle pairs in {', '.join(args.lang)}")
    if not pairs:
        return 1

    cache = titles_for(pairs, cache)
    REPORTS.mkdir(parents=True, exist_ok=True)
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")

    rows = build_plan(pairs, cache)
    write_preview(rows)
    for row in rows[:5]:
        print(f"  {row['old_video']}  ->  {row['title']}")
    if args.apply:
        apply_plan(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
