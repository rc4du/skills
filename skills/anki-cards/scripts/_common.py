"""Shared helpers for the anki-cards scripts: study folder, JSON files, timestamps.

Not a command. Imported by prepare.py, build_approval.py and anki.py, which live in the same folder.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

TAG_FLOW = "learn-flow"
CARD_TYPES = ("basic", "cloze")


def die(message: str, code: int = 1) -> None:
    print(message, file=sys.stderr)
    sys.exit(code)


def study_dir() -> Path:
    return Path(os.environ.get("STUDY_DIR") or Path.home() / "study").expanduser()


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        die(f"{path.name} not found in {path.parent}")
    except json.JSONDecodeError as exc:
        die(f"{path.name} is not valid JSON: {exc}")


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def iso_now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def source_tags(slug: str) -> list[str]:
    return [TAG_FLOW, f"src::{slug}"]


def source_line(question: dict, meta: dict) -> str:
    ref = question.get("source_ref") or {}
    label = str(ref.get("label", "")).strip()
    url = ref.get("url") or meta.get("source") or ""
    return f"{label} — {url}".strip(" —")


def carded_question_ids(cards_file: dict | None) -> set[str]:
    if not cards_file:
        return set()
    return {str(c.get("question_id")) for c in cards_file.get("cards", []) if c.get("note_id") is not None}
