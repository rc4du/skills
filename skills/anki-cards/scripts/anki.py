#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""Talk to Anki through AnkiConnect (JSON over HTTP on http://127.0.0.1:8765, version 6).

Usage:
    anki.py decks                          print deckNames as a JSON list on stdout
    anki.py ensure-running [--slug <slug>] Anki answers version 6, or open it and wait up to 30 s
    anki.py ensure-models                  create Learn Basic and Learn Cloze when missing, never modify them
    anki.py models                         print the two createModel payloads (what note-types.md shows)
    anki.py add <cards.json>               send the approved cards without a note_id, write the ids back, sync

Environment:
    ANKICONNECT_API_KEY  sent as "key" in every request when set
    ANKICONNECT_URL      endpoint override for tests (default http://127.0.0.1:8765)

Exit codes:
    0  done (a failed sync still exits 0, reported in one line)
    1  Anki unreachable (ensure-running prints the install steps and the retry command on stdout),
       AnkiConnect error, bad arguments, file missing
"""

from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared"))
import ankiconnect  # noqa: E402
from _common import die, iso_now, load_json, write_json  # noqa: E402
from ankiconnect import URL, WAIT_SECONDS, AnkiDown, AnkiError, alive, request  # noqa: E402

CSS = """.card {
  font-family: arial;
  font-size: 20px;
  text-align: center;
  color: black;
  background-color: white;
}

.source {
  font-size: 14px;
  color: #666;
  margin-top: 16px;
}
"""

CLOZE_CSS = CSS + """
.cloze {
  font-weight: bold;
  color: blue;
}

.nightMode .cloze {
  color: lightblue;
}
"""

MODELS = {
    "Learn Basic": {
        "modelName": "Learn Basic",
        "inOrderFields": ["Front", "Back", "Source"],
        "css": CSS,
        "cardTemplates": [
            {
                "Name": "Card 1",
                "Front": "{{Front}}",
                "Back": "{{FrontSide}}\n\n<hr id=answer>\n\n{{Back}}\n\n<div class=\"source\">{{Source}}</div>",
            }
        ],
    },
    "Learn Cloze": {
        "modelName": "Learn Cloze",
        "inOrderFields": ["Text", "Extra", "Source"],
        "css": CLOZE_CSS,
        "isCloze": True,
        "cardTemplates": [
            {
                "Name": "Cloze",
                "Front": "{{cloze:Text}}",
                "Back": "{{cloze:Text}}<br>\n{{Extra}}\n\n<div class=\"source\">{{Source}}</div>",
            }
        ],
    },
}

FIELDS = {"basic": ("Learn Basic", ("Front", "Back", "Source")), "cloze": ("Learn Cloze", ("Text", "Extra", "Source"))}


def retry_command(slug: str | None) -> str:
    return f"/anki-cards --retry {slug or '<slug>'}"


def cmd_decks(_args) -> None:
    try:
        print(json.dumps(request("deckNames"), ensure_ascii=False))
    except AnkiDown:
        die(f"AnkiConnect unreachable at {URL}; run anki.py ensure-running first")
    except AnkiError as exc:
        die(str(exc))


def check_permission(slug: str | None) -> None:
    ankiconnect.check_permission(retry_command(slug))


def cmd_ensure_running(args) -> None:
    closing = f"Your approved cards are kept in cards.json. Then run:\n{retry_command(args.slug)}"
    ankiconnect.wait_until_up(closing, args.wait, alive=alive, time=time, subprocess=subprocess, platform=platform)
    check_permission(args.slug)


def cmd_ensure_models(_args) -> None:
    try:
        existing = set(request("modelNames"))
        for name, payload in MODELS.items():
            if name not in existing:
                request("createModel", payload)
                print(f"created note type {name}")
    except AnkiDown:
        die(f"AnkiConnect unreachable at {URL}; run anki.py ensure-running first")
    except AnkiError as exc:
        die(str(exc))


def cmd_models(_args) -> None:
    print(json.dumps(list(MODELS.values()), indent=2, ensure_ascii=False))


def note_for(card: dict, deck: str) -> dict:
    model, names = FIELDS[card["type"]]
    values = (card["front"], card["back"], card["source"])
    return {
        "deckName": deck,
        "modelName": model,
        "fields": dict(zip(names, values)),
        "tags": list(card.get("tags") or []),
        "options": {"allowDuplicate": False, "duplicateScope": "deck"},
    }


def cmd_add(args) -> None:
    path = Path(args.cards).expanduser().resolve()
    if not path.is_file():
        die(f"file not found: {path}")
    data = load_json(path)
    deck = data.get("deck")
    if not isinstance(deck, str) or not deck.strip():
        die("cards.json: deck must be a non-empty string")
    cards = data.get("cards") or []
    pending = [c for c in cards if c.get("approved") is True and c.get("note_id") is None]
    skipped = sum(1 for c in cards if c.get("approved") is True and c.get("note_id") is not None)
    bad = [c.get("id") for c in pending if c.get("type") not in FIELDS or not all(isinstance(c.get(k), str) for k in ("front", "back", "source"))]
    if bad:
        die(f"cards.json: cards {bad} lack type, front, back or source")

    added = rejected = failed = 0
    try:
        request("createDeck", {"deck": deck})
        if pending:
            notes = [note_for(c, deck) for c in pending]
            allowed = request("canAddNotes", {"notes": notes})
            if not isinstance(allowed, list) or len(allowed) != len(notes):
                die("canAddNotes: unexpected result")
            send = [(c, n) for c, n, ok in zip(pending, notes, allowed) if ok]
            rejected = len(pending) - len(send)
            if send:
                ids = request("addNotes", {"notes": [n for _, n in send]}, timeout=60.0)
                if not isinstance(ids, list) or len(ids) != len(send):
                    die("addNotes: unexpected result")
                stamp = iso_now()
                for (card, _), note_id in zip(send, ids):
                    if note_id is None:
                        failed += 1
                        card["note_id"] = None
                    else:
                        added += 1
                        card["note_id"] = note_id
                        card["added_at"] = stamp
    except AnkiDown:
        die(f"AnkiConnect unreachable at {URL}; cards.json untouched. Run anki.py ensure-running, then /anki-cards --retry")
    except AnkiError as exc:
        die(str(exc))

    write_json(path, data)
    meta_path = path.parent / "meta.json"
    if meta_path.is_file():
        meta = load_json(meta_path)
        meta.setdefault("anki", {})["deck"] = deck
        write_json(meta_path, meta)

    try:
        request("sync", timeout=120.0)
    except (AnkiDown, AnkiError) as exc:
        print(f"sync failed (cards are in Anki, sync by hand): {' '.join(str(exc).split())}")
    print(f"added {added} · skipped {skipped} (already in Anki) · rejected {rejected} (duplicate in deck) · failed {failed}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("decks").set_defaults(func=cmd_decks)
    running = sub.add_parser("ensure-running")
    running.add_argument("--slug", default=None, help="slug for the retry line")
    running.add_argument("--wait", type=int, default=WAIT_SECONDS, help=argparse.SUPPRESS)
    running.set_defaults(func=cmd_ensure_running)
    sub.add_parser("ensure-models").set_defaults(func=cmd_ensure_models)
    sub.add_parser("models").set_defaults(func=cmd_models)
    add = sub.add_parser("add")
    add.add_argument("cards", help="path of cards.json")
    add.set_defaults(func=cmd_add)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
