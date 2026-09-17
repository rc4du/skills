#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Resolve a study folder and print, as one JSON object, everything anki-cards needs before drafting.

Usage:
    prepare.py <slug> [--resume] [--retry]

Output (stdout, one JSON object):
    folder, slug, mode (draft | resume | retry), deck, lang, source_type, first_id,
    excluded (question ids already in Anki), keep (one entry per answer to card, in questions.json order:
    question_id, type, prompt, options, answer, accept, explanation, user_answer, skipped, guessed,
    hint_used, correct, grader_note, source), files.

Exit codes:
    0  JSON on stdout
    1  one line on stderr: folder missing, results.json missing or ungraded, nothing to card,
       --resume without cards.draft.json, --retry without cards.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import carded_question_ids, die, load_json, source_line, study_dir  # noqa: E402

CARD_ID = re.compile(r"^c(\d+)$")


def next_card_id(cards_file: dict | None) -> str:
    highest = 0
    for card in (cards_file or {}).get("cards", []):
        match = CARD_ID.match(str(card.get("id", "")))
        if match:
            highest = max(highest, int(match.group(1)))
    return f"c{highest + 1}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("slug")
    parser.add_argument("--resume", action="store_true", help="serve the existing approve.html again")
    parser.add_argument("--retry", action="store_true", help="send the approved cards still without a note_id")
    args = parser.parse_args()

    if args.resume and args.retry:
        die("--resume and --retry exclude each other")
    if "/" in args.slug or args.slug in (".", ".."):
        die(f"expected a slug, got a path: {args.slug}")

    folder = study_dir() / args.slug
    if not folder.is_dir():
        die(f"study folder not found: {folder}")

    files = {name: str(folder / name) for name in ("meta.json", "questions.json", "results.json", "cards.draft.json", "cards.json", "approve.html")}
    meta = load_json(folder / "meta.json")
    cards_path = folder / "cards.json"
    cards_file = load_json(cards_path) if cards_path.is_file() else None

    mode = "draft"
    if args.resume:
        mode = "resume"
        if not (folder / "cards.draft.json").is_file() or not (folder / "approve.html").is_file():
            die(f"nothing to resume: cards.draft.json or approve.html missing in {folder}")
    elif args.retry:
        mode = "retry"
        if cards_file is None:
            die(f"nothing to retry: cards.json not found in {folder}")
        pending = [c for c in cards_file.get("cards", []) if c.get("approved") is True and c.get("note_id") is None]
        if not pending:
            die(f"nothing to retry: every approved card in {cards_path} already has a note_id")

    output = {
        "folder": str(folder),
        "slug": folder.name,
        "mode": mode,
        "deck": (meta.get("anki") or {}).get("deck") or "Learn",
        "lang": meta.get("lang") or "und",
        "source_type": meta.get("source_type"),
        "first_id": next_card_id(cards_file),
        "excluded": [],
        "keep": [],
        "files": files,
    }
    if mode != "draft":
        print(json.dumps(output, ensure_ascii=False))
        return

    results_path = folder / "results.json"
    if not results_path.is_file():
        die(f"results.json not found; run /quiz-me {folder.name} first. Expected: {results_path}")
    results = load_json(results_path)
    questions = load_json(folder / "questions.json")
    by_id = {q.get("id"): q for q in questions.get("questions", [])}
    answers = results.get("answers", [])
    if set(a.get("id") for a in answers) != set(by_id):
        die("results.json does not hold exactly one answer per question id of questions.json")
    ungraded = [a["id"] for a in answers if not isinstance(a.get("correct"), bool)]
    if ungraded:
        die(f"results.json is not graded yet (correct is null on {', '.join(ungraded)}); finish /quiz-me {folder.name} first")

    kept = [a for a in answers if a.get("flag") == "keep"]
    if not kept:
        die("nothing to card: every answer is flagged drop")
    already = carded_question_ids(cards_file)
    output["excluded"] = [a["id"] for a in kept if a["id"] in already]
    output["lang"] = questions.get("lang") or output["lang"]
    for answer in kept:
        if answer["id"] in already:
            continue
        question = by_id[answer["id"]]
        output["keep"].append(
            {
                "question_id": answer["id"],
                "type": question.get("type"),
                "prompt": question.get("prompt"),
                "options": question.get("options"),
                "answer": question.get("answer"),
                "accept": question.get("accept"),
                "explanation": question.get("explanation"),
                "user_answer": answer.get("user_answer"),
                "skipped": bool(answer.get("skipped")),
                "guessed": bool(answer.get("guessed")),
                "hint_used": bool(answer.get("hint_used")),
                "correct": answer.get("correct"),
                "grader_note": answer.get("grader_note"),
                "source": source_line(question, meta),
            }
        )
    if not output["keep"]:
        die(f"nothing to card: the {len(kept)} keep answers are already in Anki (note_id in cards.json)")
    print(json.dumps(output, ensure_ascii=False))


if __name__ == "__main__":
    main()
