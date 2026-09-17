"""Shared helpers for the quiz-me scripts: study folder, anchors, timestamps.

Not a command. Imported by preflight.py, build_quiz.py and report.py, which live in the same folder.
"""

from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

SOURCE_TYPES = ("youtube", "web", "pdf", "markdown")

YT_ANCHOR = re.compile(r"\[(\d{1,3}:\d{2}(?::\d{2})?)\]\((https://youtu\.be/[A-Za-z0-9_-]+\?t=\d+)\)")
PDF_ANCHOR = re.compile(r"<!--\s*(p\.\d+)\s*-->")
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
ISO_WITH_OFFSET = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)$")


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


def parse_anchors(text: str, source_type: str) -> list[dict]:
    """Anchors in document order as {label, url?, line}; line is 1-based."""
    anchors: list[dict] = []
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        if source_type == "youtube":
            for match in YT_ANCHOR.finditer(line):
                anchors.append({"label": match.group(1), "url": match.group(2), "line": lineno})
        elif source_type == "pdf":
            for match in PDF_ANCHOR.finditer(line):
                anchors.append({"label": match.group(1), "line": lineno})
        else:
            match = HEADING.match(line)
            if match:
                anchors.append({"label": "§ " + match.group(2).strip(), "line": lineno})
    return anchors


def outline_label(item: dict, source_type: str) -> str:
    anchor = str(item.get("anchor", ""))
    return anchor if source_type in ("youtube", "pdf") else "§ " + anchor


def section_ranges(outline: list[dict], anchors: list[dict], source_type: str, total_lines: int) -> list[dict]:
    """Per outline item: 1-based inclusive line range and the anchor labels inside it."""
    starts = []
    for item in outline:
        label = outline_label(item, source_type)
        hit = next((a for a in anchors if a["label"] == label), None)
        starts.append(hit["line"] if hit else None)
    ranges = []
    for index, item in enumerate(outline):
        start = starts[index]
        following = next((s for s in starts[index + 1 :] if s is not None), None)
        end = (following - 1) if following else total_lines
        labels = [a["label"] for a in anchors if start is not None and start <= a["line"] <= end]
        ranges.append(
            {
                "id": item.get("id"),
                "title": item.get("title"),
                "anchor": item.get("anchor"),
                "line_start": start,
                "line_end": end if start is not None else None,
                "labels": labels,
            }
        )
    return ranges


def parse_sections(raw: str, outline: list[dict]) -> list[str]:
    """'1,3' or 's1,s3' into ['s1', 's3'], validated against the outline ids."""
    known = [str(item.get("id")) for item in outline]
    ids: list[str] = []
    for token in raw.split(","):
        token = token.strip()
        if not token:
            continue
        sid = token if token.startswith("s") else f"s{token}"
        if sid not in known:
            die(f"--sections: unknown outline id '{token}'; known ids: {', '.join(known) or 'none'}")
        if sid not in ids:
            ids.append(sid)
    if not ids:
        die("--sections: no ids given")
    return ids
