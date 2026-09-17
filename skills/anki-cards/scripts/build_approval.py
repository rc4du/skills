#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Validate <folder>/cards.draft.json and write <folder>/approve.html from the fixed template.

Usage:
    build_approval.py <folder> --decks '<json list of deck names>'

The page embeds the draft, the cards already in cards.json and the deck list inside
<script id="approve-data" type="application/json">. It loads nothing from the network.
On approval the page POSTs {deck, cards} where cards = every card already in cards.json
plus the kept cards with their edited text and approved: true, so serve_and_wait.py can
write the body verbatim as cards.json.

Exit codes:
    0  approve.html written, its path on stdout
    1  one line on stderr: cards.draft.json missing or invalid, meta.json, questions.json,
       results.json or template missing, bad --decks
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CARD_TYPES, carded_question_ids, die, load_json, source_line, source_tags  # noqa: E402

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "approve-template.html"
PLACEHOLDER = "__APPROVE_DATA__"
CARD_ID = re.compile(r"^c\d+$")
FORBIDDEN_KEYS = ("approved", "note_id", "added_at")


def non_empty_str(value) -> bool:
    return isinstance(value, str) and value.strip() != ""


def validate(draft, folder: Path, meta: dict, questions: dict, results: dict, existing: dict | None) -> list[str]:
    errors: list[str] = []
    if not isinstance(draft, dict):
        return ["top level must be an object"]
    if draft.get("slug") != folder.name:
        errors.append(f"slug must equal the folder name '{folder.name}'")
    expected_deck = (meta.get("anki") or {}).get("deck") or "Learn"
    if draft.get("deck") != expected_deck:
        errors.append(f"deck must equal meta.json anki.deck '{expected_deck}'")

    cards = draft.get("cards")
    if not isinstance(cards, list) or not cards:
        errors.append("cards must be a non-empty list")
        return errors

    order = [q.get("id") for q in questions.get("questions", [])]
    by_id = {q.get("id"): q for q in questions.get("questions", [])}
    kept = [a.get("id") for a in results.get("answers", []) if a.get("flag") == "keep"]
    already = carded_question_ids(existing)
    to_card = [qid for qid in order if qid in kept and qid not in already]
    existing_ids = {str(c.get("id")) for c in (existing or {}).get("cards", [])}
    expected_tags = source_tags(folder.name)

    seen_ids: set[str] = set()
    covered: set[str] = set()
    last_index = -1
    for index, card in enumerate(cards, 1):
        where = f"card {index}"
        if not isinstance(card, dict):
            errors.append(f"{where}: must be an object")
            continue
        cid = card.get("id")
        if not (isinstance(cid, str) and CARD_ID.match(cid)):
            errors.append(f"{where}: id must look like c1, c2, ...")
        elif cid in seen_ids:
            errors.append(f"{where}: duplicate id '{cid}'")
        elif cid in existing_ids:
            errors.append(f"{where}: id '{cid}' is already used in cards.json")
        else:
            seen_ids.add(cid)
            where = cid

        qid = card.get("question_id")
        if qid not in by_id:
            errors.append(f"{where}: question_id '{qid}' is not in questions.json")
        elif qid not in kept:
            errors.append(f"{where}: question {qid} is flagged drop, no card allowed")
        elif qid in already:
            errors.append(f"{where}: question {qid} already has a note_id in cards.json, no card allowed")
        else:
            covered.add(qid)
            position = order.index(qid)
            if position < last_index:
                errors.append(f"{where}: cards must follow questions.json order ({qid} comes before the previous card's question)")
            last_index = max(last_index, position)
            expected_source = source_line(by_id[qid], meta)
            if card.get("source") != expected_source:
                errors.append(f"{where}: source must be '{expected_source}'")

        ctype = card.get("type")
        if ctype not in CARD_TYPES:
            errors.append(f"{where}: type must be basic or cloze")
        front = card.get("front")
        if not non_empty_str(front):
            errors.append(f"{where}: front must be non-empty")
        elif ctype == "cloze" and "{{c1::" not in front:
            errors.append(f"{where}: cloze front must contain {{{{c1::")
        elif ctype == "basic" and "{{c" in front:
            errors.append(f"{where}: basic front must not contain a cloze marker")
        if not non_empty_str(card.get("back")):
            errors.append(f"{where}: back must be non-empty" + (" (the Extra text of the cloze)" if ctype == "cloze" else ""))
        if not non_empty_str(card.get("source")):
            errors.append(f"{where}: source must be non-empty")
        if card.get("tags") != expected_tags:
            errors.append(f"{where}: tags must be {json.dumps(expected_tags)}")
        present = [key for key in FORBIDDEN_KEYS if key in card]
        if present:
            errors.append(f"{where}: {', '.join(present)} must not be in the draft")

    missing = [qid for qid in to_card if qid not in covered]
    if missing:
        errors.append(f"keep answers without a card: {', '.join(missing)}")
    return errors


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--decks", default="[]", help="JSON list of deck names from anki.py decks")
    args = parser.parse_args()

    folder = Path(args.folder).expanduser().resolve()
    if not folder.is_dir():
        die(f"folder not found: {folder}")
    draft_path = folder / "cards.draft.json"
    if not draft_path.is_file():
        die(f"cards.draft.json not found in {folder}")
    if not TEMPLATE.is_file():
        die(f"template not found: {TEMPLATE}")
    try:
        decks = json.loads(args.decks)
    except ValueError as exc:
        die(f"--decks is not valid JSON: {exc}")
    if not isinstance(decks, list) or not all(isinstance(d, str) for d in decks):
        die("--decks must be a JSON list of strings")

    raw = draft_path.read_text(encoding="utf-8")
    draft = load_json(draft_path)
    meta = load_json(folder / "meta.json")
    questions = load_json(folder / "questions.json")
    results = load_json(folder / "results.json")
    cards_path = folder / "cards.json"
    existing = load_json(cards_path) if cards_path.is_file() else None

    errors = validate(draft, folder, meta, questions, results, existing)
    if errors:
        die("cards.draft.json invalid: " + "; ".join(errors))

    payload = {"draft": draft, "existing": (existing or {}).get("cards", []), "decks": decks}
    data = json.dumps(payload, ensure_ascii=False)
    if "</script" in data.lower():
        die("cards.draft.json must not contain the text '</script'")

    template = TEMPLATE.read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        die(f"template must contain {PLACEHOLDER} exactly once")
    out = folder / "approve.html"
    out.write_text(template.replace(PLACEHOLDER, data, 1), encoding="utf-8")
    print(out)


if __name__ == "__main__":
    main()
