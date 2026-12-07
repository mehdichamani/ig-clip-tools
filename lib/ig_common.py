"""Shared paths for the Python tools in this repo.

Usage from a tool:

    import sys, pathlib
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "lib"))
    import ig_common as ig

    print(ig.DOWNLOADS_DIR)
"""
from __future__ import annotations

import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent

CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
DOWNLOADS_DIR = ROOT / "downloads"
LOGS_DIR = ROOT / "logs"

COOKIES_FILE = CONFIG_DIR / "cookies.txt"

PROXY = os.environ.get("IG_PROXY", "http://127.0.0.1:10808")


def apply_proxy() -> None:
    """Route requests through the Instagram proxy. Call only in IG-facing tools."""
    os.environ["http_proxy"] = os.environ["https_proxy"] = PROXY
