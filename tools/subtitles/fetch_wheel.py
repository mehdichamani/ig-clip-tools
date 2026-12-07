#!/usr/bin/env python3
"""Download wheels from PyPI with parallel range requests.

Plain pip dies on flaky links (it hits PermissionError while resuming a partial
file on Windows), and a single stream is slow. This fetcher:

  * asks PyPI for the exact file, size and sha256
  * splits it into N ranges and downloads them concurrently
  * resumes each range where it stopped, retrying forever
  * prints one progress line every couple of seconds
  * verifies sha256 before placing the file

Only the standard library is used, so it runs before anything is installed.

    python fetch_wheel.py --dest vendor/wheels/win_amd64 \
        nvidia-cublas-cu12==12.9.2.10 nvidia-cudnn-cu12==9.29.0.40
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request

UA = {"User-Agent": "ig-clip-tools-fetch/1.0"}
CHUNK = 1 << 16


def opener(proxy: str | None) -> urllib.request.OpenerDirector:
    if proxy:
        handler = urllib.request.ProxyHandler({"http": proxy, "https": proxy})
    else:
        handler = urllib.request.ProxyHandler({})  # never inherit env proxies
    return urllib.request.build_opener(handler)


def get_json(op, url: str):
    req = urllib.request.Request(url, headers=UA)
    with op.open(req, timeout=40) as r:
        return json.load(r)


def human(mb: float) -> str:
    return f"{mb:,.1f} MB"


def pick_file(op, spec: str, pattern: str):
    name, _, version = spec.partition("==")
    if not version:
        raise SystemExit(f"need name==version, got {spec!r}")
    data = get_json(op, f"https://pypi.org/pypi/{name}/{version}/json")
    for f in data["urls"]:
        if f["filename"].endswith(".whl") and pattern in f["filename"]:
            return f
    raise SystemExit(f"no wheel matching {pattern!r} for {spec}")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def download_range(op, url, start, end, path, stop, errors):
    """Fetch bytes start..end (inclusive) of url into path, resuming as needed."""
    want = end - start + 1
    have = os.path.getsize(path) if os.path.exists(path) else 0
    attempts = 0
    while have < want and not stop.is_set():
        attempts += 1
        req = urllib.request.Request(
            url, headers={**UA, "Range": f"bytes={start + have}-{end}"}
        )
        try:
            with op.open(req, timeout=30) as r:
                if r.status == 200:
                    errors.append("range requests not supported")
                    return
                with open(path, "ab") as fh:
                    while not stop.is_set():
                        block = r.read(CHUNK)
                        if not block:
                            break
                        fh.write(block)
                        have += len(block)
        except (urllib.error.URLError, OSError, TimeoutError) as exc:
            if isinstance(exc, urllib.error.HTTPError) and exc.code == 416:
                break  # our bookkeeping disagrees; hash check will catch it
            if attempts <= 2:
                print(f"  !! {type(exc).__name__}: {exc}", flush=True)
            have = os.path.getsize(path) if os.path.exists(path) else 0
            time.sleep(min(5.0, 0.5 + attempts * 0.25))
    have = os.path.getsize(path) if os.path.exists(path) else 0
    if have > want:  # garbage from a bad resume
        os.truncate(path, 0)
        errors.append("overrun, will retry")


def plain_download(op, url, path):
    """Single-stream fallback, still resumable."""
    have = os.path.getsize(path) if os.path.exists(path) else 0
    while True:
        headers = dict(UA)
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            with op.open(urllib.request.Request(url, headers=headers), timeout=30) as r:
                if have and r.status == 200:
                    have = 0
                    open(path, "wb").close()
                with open(path, "ab") as fh:
                    for block in iter(lambda: r.read(CHUNK), b""):
                        fh.write(block)
                        have += len(block)
            return
        except (urllib.error.URLError, OSError, TimeoutError):
            have = os.path.getsize(path) if os.path.exists(path) else 0
            time.sleep(1.0)


def fetch(op, dest, spec, pattern, parts):
    f = pick_file(op, spec, pattern)
    out = os.path.join(dest, f["filename"])
    size = f["size"]
    want_hash = f["digests"]["sha256"]
    mb = size / (1 << 20)

    if os.path.exists(out) and os.path.getsize(out) == size:
        if sha256(out) == want_hash:
            print(f"  have    {f['filename']}")
            return True
        print(f"  corrupt {f['filename']} - downloading again")
        os.remove(out)

    print(f"  fetch   {f['filename']}  ({human(mb)}, {parts} streams)", flush=True)
    started = time.time()
    tmp = out + ".parts"
    os.makedirs(tmp, exist_ok=True)

    span = size // parts
    ranges = []
    for i in range(parts):
        start = i * span
        end = size - 1 if i == parts - 1 else start + span - 1
        ranges.append((i, start, end, os.path.join(tmp, f"p{i}")))

    stop = threading.Event()
    errors: list[str] = []
    threads = [
        threading.Thread(
            target=download_range,
            args=(op, f["url"], s, e, p, stop, errors),
            daemon=True,
        )
        for _, s, e, p in ranges
    ]
    for t in threads:
        t.start()

    while any(t.is_alive() for t in threads):
        done = sum(
            os.path.getsize(p) if os.path.exists(p) else 0 for _, _, _, p in ranges
        )
        elapsed = max(time.time() - started, 0.001)
        rate = done / elapsed / (1 << 20)
        remaining = (size - done) / (1 << 20)
        eta = remaining / max(rate, 0.001)
        bar = "#" * int(28 * done / size) + "-" * (28 - int(28 * done / size))
        print(
            f"  [{bar}] {done / size * 100:5.1f}%  "
            f"{human(done / (1 << 20))}/{human(mb)}  "
            f"{rate:4.1f} MB/s  eta {int(eta // 60)}:{int(eta % 60):02d}",
            flush=True,
        )
        time.sleep(2)

    if errors:
        print(f"  !! {errors[0]} - retrying as a single stream", flush=True)
        plain_download(op, f["url"], out + ".single")
        os.replace(out + ".single", out)
        for _, _, _, p in ranges:
            if os.path.exists(p):
                os.remove(p)
        os.rmdir(tmp)
    else:
        with open(out, "wb") as fh:
            for _, _, _, p in ranges:
                with open(p, "rb") as ph:
                    for block in iter(lambda: ph.read(1 << 20), b""):
                        fh.write(block)
                os.remove(p)
        os.rmdir(tmp)

    got = sha256(out)
    if got != want_hash:
        os.remove(out)
        print(f"  BAD HASH {f['filename']} - run again", flush=True)
        return False
    print(f"  ok      {f['filename']}", flush=True)
    return True


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("specs", nargs="+", help="name==version")
    ap.add_argument("--dest", required=True)
    ap.add_argument("--proxy", default="")
    ap.add_argument("--parts", type=int, default=8)
    ap.add_argument("--pattern", default="win_amd64.whl",
                    help="substring the wheel filename must contain")
    args = ap.parse_args()

    os.makedirs(args.dest, exist_ok=True)
    op = opener(args.proxy or None)
    started = time.time()
    ok = True
    for spec in args.specs:
        ok = fetch(op, args.dest, spec, args.pattern, args.parts) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
