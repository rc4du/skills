#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Write the grades of the free answers into results.json and print the score and the gap list.

Usage:
    report.py <folder> [--grades <json> | --grades -]

<json> is a list of {"id": "q3", "correct": true, "grader_note": "..."}; "-" reads it from stdin.
Every free answer that was not skipped needs a grade, unless results.json already holds one
from an earlier run. Skipped free answers get correct=false and grader_note "Skipped." without
a grade. Multiple-choice answers keep the correct value the page recorded.

Output on stdout:
    Score: <correct> / <N>
    Gap list (<k> keep):
    <id> <source_ref.label> — <prompt>
    ...
or, with no keep flag:
    Gap list: nothing to card (every answer is flagged drop).

Exit codes: 0 report printed; 1 one line on stderr (missing file, missing or invalid grade).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _study import die, load_json, write_json  # noqa: E402


def parse_grades(raw: str | None) -> dict[str, dict]:
    if raw is None:
        return {}
    text = sys.stdin.read() if raw == "-" else raw
    try:
        grades = json.loads(text)
    except ValueError as exc:
        die(f"--grades is not valid JSON: {exc}")
    if isinstance(grades, dict) and "grades" in grades:
        grades = grades["grades"]
    if not isinstance(grades, list):
        die("--grades must be a JSON list of {id, correct, grader_note}")
    by_id: dict[str, dict] = {}
    for item in grades:
        if not isinstance(item, dict) or not item.get("id"):
            die("every grade needs an id")
        if not isinstance(item.get("correct"), bool):
            die(f"grade {item['id']}: correct must be true or false")
        note = item.get("grader_note")
        if not isinstance(note, str) or not note.strip():
            die(f"grade {item['id']}: grader_note must be a non-empty string")
        by_id[str(item["id"])] = {"correct": item["correct"], "grader_note": note.strip()}
    return by_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--grades", default=None, help="JSON list of grades, or - for stdin")
    args = parser.parse_args()

    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        die(f"folder not found: {folder}")
    questions = load_json(folder / "questions.json")
    results = load_json(folder / "results.json")
    grades = parse_grades(args.grades)

    by_id = {q["id"]: q for q in questions.get("questions", [])}
    answers = results.get("answers", [])
    ids = [a.get("id") for a in answers]
    if set(ids) != set(by_id) or len(ids) != len(set(ids)):
        die("results.json does not hold exactly one answer per question id of questions.json")

    needed: list[str] = []
    for answer in answers:
        question = by_id[answer["id"]]
        if question["type"] == "free":
            if answer.get("skipped"):
                answer["correct"] = False
                answer["grader_note"] = "Skipped."
            elif answer["id"] in grades:
                answer["correct"] = grades[answer["id"]]["correct"]
                answer["grader_note"] = grades[answer["id"]]["grader_note"]
            elif isinstance(answer.get("correct"), bool) and isinstance(answer.get("grader_note"), str) and answer["grader_note"].strip():
                pass  # already graded on an earlier run
            else:
                needed.append(answer["id"])
        elif not isinstance(answer.get("correct"), bool):
            answer["correct"] = bool(answer.get("user_answer") is not None and answer["user_answer"] == question["answer"])
    unknown = sorted(set(grades) - set(by_id))
    if unknown:
        die(f"grades for unknown ids: {unknown}")
    if needed:
        die("missing grades for free answers: " + ", ".join(needed))

    write_json(folder / "results.json", results)

    total = len(answers)
    correct = sum(1 for a in answers if a.get("correct") is True)
    kept = [a for a in answers if a.get("flag") == "keep"]
    print(f"Score: {correct} / {total}")
    if not kept:
        print("Gap list: nothing to card (every answer is flagged drop).")
        return
    print(f"Gap list ({len(kept)} keep):")
    for answer in kept:
        question = by_id[answer["id"]]
        label = (question.get("source_ref") or {}).get("label", "")
        print(f"{answer['id']} {label} — {question['prompt']}")


if __name__ == "__main__":
    main()
