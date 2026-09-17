#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Validate <folder>/questions.json and write <folder>/quiz.html from the fixed template.

Usage:
    build_quiz.py <folder>

The content of questions.json is embedded verbatim inside
<script id="quiz-data" type="application/json">. The page loads nothing from the network.

Exit codes:
    0  quiz.html written, its path on stdout
    1  one line on stderr: questions.json missing or invalid, meta.json missing, template missing
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _study import ISO_WITH_OFFSET, SOURCE_TYPES, die, load_json, parse_anchors, section_ranges  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "quiz-template.html"
PLACEHOLDER = "__QUIZ_DATA__"


def non_empty_str(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def validate(data, raw: str, folder: Path, meta: dict, content: str) -> list[str]:
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["top level must be an object"]

    if data.get("slug") != folder.name:
        errors.append(f"slug must equal the folder name '{folder.name}'")
    if not (non_empty_str(data.get("generated_at")) and ISO_WITH_OFFSET.match(data["generated_at"])):
        errors.append("generated_at must be ISO 8601 with offset, e.g. 2026-09-16T14:05:00-03:00")
    if not non_empty_str(data.get("lang")):
        errors.append("lang must be a non-empty string")

    scope = data.get("scope")
    outline = list(meta.get("outline") or [])
    outline_ids = [str(item.get("id")) for item in outline]
    if scope != "all" and not (isinstance(scope, list) and scope and all(isinstance(s, str) and s in outline_ids for s in scope)):
        errors.append("scope must be \"all\" or a non-empty list of outline ids from meta.json")

    questions = data.get("questions")
    if not isinstance(questions, list) or not questions:
        errors.append("questions must be a non-empty list")
        return errors

    n = len(questions)
    expected_mcq = round(0.7 * n)
    mcq_count = sum(1 for q in questions if isinstance(q, dict) and q.get("type") == "mcq")
    if mcq_count != expected_mcq:
        errors.append(f"{n} questions need {expected_mcq} mcq and {n - expected_mcq} free, found {mcq_count} mcq")

    source_type = str(meta.get("source_type", ""))
    if source_type not in SOURCE_TYPES:
        errors.append(f"meta.json source_type must be one of {', '.join(SOURCE_TYPES)}")
    anchors = parse_anchors(content, source_type)
    labels = {a["label"] for a in anchors}
    url_by_label = {a["label"]: a.get("url") for a in reversed(anchors)}
    allowed = labels
    if isinstance(scope, list):
        total_lines = content.count("\n") + (0 if content.endswith("\n") else 1)
        ranges = section_ranges(outline, anchors, source_type, total_lines)
        allowed = {label for item in ranges if item["id"] in scope for label in item["labels"]}

    seen_ids: set[str] = set()
    for index, q in enumerate(questions, 1):
        where = f"question {index}"
        if not isinstance(q, dict):
            errors.append(f"{where}: must be an object")
            continue
        qid = q.get("id")
        if not non_empty_str(qid):
            errors.append(f"{where}: id must be a non-empty string")
        elif qid in seen_ids:
            errors.append(f"{where}: duplicate id '{qid}'")
        else:
            seen_ids.add(qid)
            where = qid
        qtype = q.get("type")
        if qtype not in ("mcq", "free"):
            errors.append(f"{where}: type must be mcq or free")
        if not non_empty_str(q.get("prompt")):
            errors.append(f"{where}: prompt must be non-empty")
        if not non_empty_str(q.get("answer")):
            errors.append(f"{where}: answer must be a non-empty string")
        if not non_empty_str(q.get("explanation")):
            errors.append(f"{where}: explanation must be non-empty")

        if qtype == "mcq":
            options = q.get("options")
            if not (isinstance(options, list) and len(options) == 4 and all(non_empty_str(o) for o in options)):
                errors.append(f"{where}: mcq needs exactly 4 non-empty options")
            elif len(set(options)) != 4:
                errors.append(f"{where}: options must be distinct")
            elif q.get("answer") not in options:
                errors.append(f"{where}: answer must be one of the options")
            if "hint" in q:
                errors.append(f"{where}: mcq must not carry a hint")
        elif qtype == "free":
            if not non_empty_str(q.get("hint")):
                errors.append(f"{where}: free question needs a non-empty hint")
            accept = q.get("accept")
            if not (isinstance(accept, list) and accept and all(non_empty_str(a) for a in accept)):
                errors.append(f"{where}: free question needs a non-empty accept list")
            if "options" in q:
                errors.append(f"{where}: free question must not carry options")

        ref = q.get("source_ref")
        if not (isinstance(ref, dict) and non_empty_str(ref.get("label"))):
            errors.append(f"{where}: source_ref.label must be a non-empty string")
            continue
        label = ref["label"]
        if label not in labels:
            errors.append(f"{where}: source_ref.label '{label}' is not an anchor in content.md")
            continue
        if label not in allowed:
            errors.append(f"{where}: source_ref.label '{label}' lies outside the chosen sections {scope}")
        url = ref.get("url")
        if source_type == "youtube":
            if url != url_by_label.get(label):
                errors.append(f"{where}: source_ref.url must be '{url_by_label.get(label)}' for anchor {label}")
        elif source_type == "web":
            if url != meta.get("source"):
                errors.append(f"{where}: source_ref.url must equal meta.json.source for web sources")
        elif "url" in ref:
            errors.append(f"{where}: source_ref.url must be absent for {source_type} sources")

    if "</script" in raw.lower():
        errors.append("questions.json must not contain the text '</script'")
    return errors


def main() -> None:
    if len(sys.argv) != 2:
        die("usage: build_quiz.py <folder>")
    folder = Path(sys.argv[1]).expanduser().resolve()
    if not folder.is_dir():
        die(f"folder not found: {folder}")
    questions_path = folder / "questions.json"
    if not questions_path.is_file():
        die(f"questions.json not found in {folder}")
    if not TEMPLATE.is_file():
        die(f"template not found: {TEMPLATE}")

    raw = questions_path.read_text(encoding="utf-8")
    data = load_json(questions_path)
    meta = load_json(folder / "meta.json")
    content_path = folder / "content.md"
    if not content_path.is_file():
        die(f"content.md not found in {folder}")
    content = content_path.read_text(encoding="utf-8")

    errors = validate(data, raw, folder, meta, content)
    if errors:
        die("questions.json invalid: " + "; ".join(errors))

    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        die(f"template must contain {PLACEHOLDER} exactly once")
    html = template.replace(PLACEHOLDER, raw.strip(), 1)
    out = folder / "quiz.html"
    out.write_text(html, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
