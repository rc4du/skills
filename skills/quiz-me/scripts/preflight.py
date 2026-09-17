#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Resolve a study folder and print, as one JSON object, everything quiz-me needs before generating.

Usage:
    preflight.py <slug> [--n N] [--lang xx] [--sections 1,3] [--resume]

Exit codes:
    0  JSON on stdout
    1  one line on stderr: folder missing, raw source given, bad flag, nothing to resume
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _study import die, iso_now, load_json, parse_anchors, parse_sections, section_ranges, study_dir  # noqa: E402

LONG_WORDS = 6000
LONG_SECONDS = 1800
SHORT_WORDS = 1500


def looks_like_raw_source(value: str) -> bool:
    lowered = value.lower()
    if lowered.startswith(("http://", "https://")):
        return True
    if lowered.endswith((".pdf", ".md", ".txt")):
        return True
    return "/" in value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug")
    parser.add_argument("--n", type=int, default=None, help="number of questions (default 15, or 8 under 1,500 words)")
    parser.add_argument("--lang", default=None, help="language of the prompts (default meta.json.lang)")
    parser.add_argument("--sections", default=None, help="outline ids to quiz, e.g. 1,3")
    parser.add_argument("--resume", action="store_true", help="serve the existing quiz.html again")
    args = parser.parse_args()

    if looks_like_raw_source(args.slug):
        die("raw sources (url, .pdf, .md) go through the ingest-source skill; run /ingest-source first, then /quiz-me <slug>")

    base = study_dir()
    folder = base / args.slug
    if not folder.is_dir():
        die(f"study folder not found: {folder} (expected content.md and meta.json there; set STUDY_DIR to change the base)")
    content_path = folder / "content.md"
    meta_path = folder / "meta.json"
    for required in (content_path, meta_path):
        if not required.is_file():
            die(f"{required.name} not found in {folder}")

    meta = load_json(meta_path)
    content = content_path.read_text(encoding="utf-8")
    source_type = str(meta.get("source_type", ""))
    words = int(meta.get("words") or len(content.split()))
    duration_s = meta.get("duration_s")
    outline = list(meta.get("outline") or [])

    if args.n is not None and args.n < 1:
        die("--n must be 1 or more")
    n = args.n if args.n is not None else (15 if words >= SHORT_WORDS else 8)
    mcq = round(0.7 * n)

    total_lines = content.count("\n") + (0 if content.endswith("\n") else 1)
    anchors = parse_anchors(content, source_type)
    ranges = section_ranges(outline, anchors, source_type, total_lines)

    if args.sections:
        scope = parse_sections(args.sections, outline)
        ask_scope = False
    else:
        scope = "all"
        ask_scope = bool(outline) and (words > LONG_WORDS or (duration_s or 0) > LONG_SECONDS)

    files = {name: (folder / name).is_file() for name in ("questions.json", "quiz.html", "results.json", "cards.json")}
    if args.resume and not (files["questions.json"] and files["quiz.html"]):
        die(f"nothing to resume: questions.json and quiz.html not found in {folder}; run /quiz-me {args.slug}")

    exclude = []
    if files["cards.json"]:
        cards = load_json(folder / "cards.json")
        for card in cards.get("cards", []):
            exclude.append(
                {
                    "question_id": card.get("question_id"),
                    "type": card.get("type"),
                    "front": card.get("front"),
                    "back": card.get("back"),
                }
            )

    if scope == "all":
        sections = [
            {k: item[k] for k in ("id", "title", "anchor", "line_start", "line_end")} | {"anchor_count": len(item["labels"])}
            for item in ranges
        ]
    else:
        sections = [item for item in ranges if item["id"] in scope]

    missing_anchors = [item["id"] for item in ranges if item["line_start"] is None]

    report = {
        "slug": folder.name,
        "folder": str(folder),
        "study_dir": str(base),
        "source_type": source_type,
        "source": meta.get("source"),
        "title": meta.get("title"),
        "source_lang": meta.get("lang"),
        "quiz_lang": args.lang or meta.get("lang"),
        "words": words,
        "duration_s": duration_s,
        "n": n,
        "mcq": mcq,
        "free": n - mcq,
        "ask_scope": ask_scope,
        "scope": scope,
        "outline": [{"id": item.get("id"), "title": item.get("title")} for item in outline],
        "sections": sections,
        "content_lines": total_lines,
        "anchor_count": len(anchors),
        "anchor_example": anchors[0] if anchors else None,
        "missing_outline_anchors": missing_anchors,
        "exclude": exclude,
        "files": files,
        "resume": bool(args.resume),
        "generated_at": iso_now(),
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
