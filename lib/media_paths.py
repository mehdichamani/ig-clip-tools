"""Single source of truth for the clip state folders.

Layout (all under clips/):

    inbox/            clips waiting to be processed (flat or nested)
    detected/<lang>/  language detected, no subtitles yet
    subtitled/<lang>/ videos that have subtitles
    _reports/         language-detection reports (JSON)
    _trash/           things removed from the pipeline, kept for undo

The old ``clips/saved`` and ``clips/downloaded`` folders are legacy and are
only used when a tool is explicitly asked for ``--legacy``.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

CLIPS_DIR = Path(__file__).resolve().parent.parent / "clips"
INBOX_DIR = CLIPS_DIR / "inbox"
DETECTED_DIR = CLIPS_DIR / "detected"
SUBTITLED_DIR = CLIPS_DIR / "subtitled"
REPORTS_DIR = CLIPS_DIR / "_reports"
TRASH_DIR = CLIPS_DIR / "_trash"

# Folders that are created up front. "unknown" never gets a subtitled folder.
DEFAULT_LANGUAGES = ("fa", "en", "tr", "az")
UNKNOWN = "unknown"

VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}


def ensure_layout(languages: tuple[str, ...] = DEFAULT_LANGUAGES) -> None:
    """Create the state folders (idempotent, never touches existing media)."""
    for folder in (INBOX_DIR, REPORTS_DIR, TRASH_DIR):
        folder.mkdir(parents=True, exist_ok=True)
    for lang in languages:
        (DETECTED_DIR / lang).mkdir(parents=True, exist_ok=True)
        (SUBTITLED_DIR / lang).mkdir(parents=True, exist_ok=True)
    (DETECTED_DIR / UNKNOWN).mkdir(parents=True, exist_ok=True)


def detected_dir(lang: str) -> Path:
    return DETECTED_DIR / lang


def subtitled_dir(lang: str) -> Path:
    return SUBTITLED_DIR / lang


def unique_path(directory: Path, name: str) -> Path:
    """Return ``directory/name``, adding `` (2)``, `` (3)`` ... on collision."""
    target = directory / name
    if not target.exists():
        return target
    stem, suffix = os.path.splitext(name)
    n = 2
    while True:
        candidate = directory / f"{stem} ({n}){suffix}"
        if not candidate.exists():
            return candidate
        n += 1


def move_file(src: Path, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    target = unique_path(dest_dir, src.name)
    shutil.move(str(src), str(target))
    return target


def move_pair(video: Path, srt: Path, dest_dir: Path) -> tuple[Path, Path]:
    """Move a video and its subtitle together, preserving file names."""
    new_srt = move_file(srt, dest_dir)
    new_video = move_file(video, dest_dir)
    return new_video, new_srt


def language_of(path: Path) -> str | None:
    """Language folder name for a video inside detected/ or subtitled/."""
    parent = path.parent
    if parent.parent in (DETECTED_DIR, SUBTITLED_DIR):
        return parent.name
    return None


def is_within(path: Path, root: Path) -> bool:
    """True when ``path`` is inside ``root`` (no symlink resolution needed)."""
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def iter_videos(root: Path, recursive: bool = True, allow_state: bool | None = None):
    """Video files under root, never descending into detected/ or subtitled/.

    When ``root`` itself points inside one of those state folders (e.g. a deep
    sort of ``detected/unknown``), scanning is allowed and nothing is skipped.
    Pass ``allow_state`` explicitly to override the autodetection.
    """
    if allow_state is None:
        allow_state = is_within(root, DETECTED_DIR) or is_within(root, SUBTITLED_DIR)
    pattern = root.rglob("*") if recursive else root.iterdir()
    for p in sorted(pattern):
        if not p.is_file() or p.suffix.lower() not in VIDEO_SUFFIXES:
            continue
        if not allow_state and (is_within(p, DETECTED_DIR) or is_within(p, SUBTITLED_DIR)):
            continue
        yield p
