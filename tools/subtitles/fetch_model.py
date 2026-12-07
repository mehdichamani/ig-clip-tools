#!/usr/bin/env python3
"""Download a HuggingFace model repo with resumable, human-readable progress.

The generic HuggingFace progress bar is useless when output goes to a log
file, so this prints one plain line every few seconds and keeps a .part file
so an interrupted download continues where it stopped.

Usage:
    ./tools/subtitles/download-model.sh                    # default Persian model
    ./tools/subtitles/download-model.sh <repo> --dest dir
"""
from __future__ import annotations

import argparse
import pathlib
import sys
import time

import requests

CHUNK = 256 * 1024
SKIP = {".gitattributes"}
DEFAULT_REPO = "MohammadBeigi/faster-whisper-large-v3-turbo-persian-int8"
REQUIRED = ("model.bin", "config.json", "tokenizer.json",
            "vocabulary.json", "preprocessor_config.json")


def model_present(dest: pathlib.Path) -> bool:
    """True when every file faster-whisper needs is already on disk."""
    return all((dest / name).is_file() and (dest / name).stat().st_size
               for name in REQUIRED)


def human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n:.0f} B"
        n /= 1024
    return f"{n:.1f} GB"


def elapsed_str(seconds: float) -> str:
    seconds = int(seconds)
    return f"{seconds // 60}m{seconds % 60:02d}s"


def download_file(url: str, dest: pathlib.Path) -> None:
    part = dest.with_suffix(dest.suffix + ".part")
    head = requests.head(url, allow_redirects=True, timeout=30)
    head.raise_for_status()
    total = int(head.headers.get("content-length") or 0)

    if dest.exists() and total and dest.stat().st_size == total:
        print(f"  ok    {dest.name} ({human(total)})")
        return

    start = part.stat().st_size if part.exists() else 0
    if total and start > total:
        start = 0
        part.unlink(missing_ok=True)

    headers = {"Range": f"bytes={start}-"} if start else {}
    with requests.get(url, headers=headers, stream=True, timeout=60) as r:
        if r.status_code == 416:  # already complete
            part.replace(dest)
            print(f"  ok    {dest.name} ({human(total)})")
            return
        r.raise_for_status()
        if start and r.status_code != 206:
            start = 0  # server ignored the range, rewrite
        mode = "ab" if start else "wb"
        done = start
        t0 = last = time.time()
        base_done = start
        with open(part, mode) as fh:
            for chunk in r.iter_content(CHUNK):
                if not chunk:
                    continue
                fh.write(chunk)
                done += len(chunk)
                now = time.time()
                if now - last >= 3:
                    speed = (done - base_done) / max(now - t0, 0.001)
                    pct = f"{done * 100 / total:5.1f}%" if total else "  ?  "
                    eta = elapsed_str((total - done) / speed) if speed and total else "?"
                    print(f"  {pct}  {human(done)} / {human(total or 0)}"
                          f"  {human(speed)}/s  ETA {eta}", flush=True)
                    last = now
    if total and part.stat().st_size != total:
        raise RuntimeError(f"size mismatch for {dest.name}: "
                           f"{part.stat().st_size} != {total}")
    part.replace(dest)
    print(f"  done  {dest.name} ({human(dest.stat().st_size)})", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo", nargs="?", default=DEFAULT_REPO)
    ap.add_argument("--dest", type=pathlib.Path,
                    default=pathlib.Path(__file__).resolve().parent / "models" / "fa-turbo")
    ap.add_argument("--force", action="store_true",
                    help="re-check sizes / download even if the model is present")
    args = ap.parse_args()

    args.dest.mkdir(parents=True, exist_ok=True)

    # Offline move to another machine: don't require HuggingFace when the
    # default model is already fully copied.
    if args.repo == DEFAULT_REPO and not args.force and model_present(args.dest):
        print(f"model already present: {args.dest}\n"
              "(use --force to verify sizes or update)")
        print("\nall files present:", flush=True)
        for p in sorted(args.dest.rglob("*")):
            if p.is_file():
                print(f"  {human(p.stat().st_size):>10}  {p.relative_to(args.dest)}")
        return

    print(f"repo: {args.repo}\ndest: {args.dest}", flush=True)
    info = requests.get(f"https://huggingface.co/api/models/{args.repo}", timeout=30)
    info.raise_for_status()
    files = [s["rfilename"] for s in info.json()["siblings"]
             if s["rfilename"] not in SKIP]
    print(f"files: {len(files)}", flush=True)

    base = f"https://huggingface.co/{args.repo}/resolve/main/"
    for name in files:
        dest = args.dest / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        print(f"-> {name}", flush=True)
        download_file(base + name, dest)

    print("\nall files present:", flush=True)
    for p in sorted(args.dest.rglob("*")):
        if p.is_file():
            print(f"  {human(p.stat().st_size):>10}  {p.relative_to(args.dest)}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\ninterrupted (re-run to resume)")
