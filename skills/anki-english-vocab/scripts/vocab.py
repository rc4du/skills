#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = []
# ///
"""English words into Anki notes of type Learn Vocab, with word audio, sentence audio and an image.

Usage:
    vocab.py ensure-running        Anki answers version 6, or open it and wait up to 30 s
    vocab.py ensure-model          create Learn Vocab when missing, never modify it
    vocab.py model                 print the createModel payload (what note-types.md shows)
    vocab.py lookup <headword>...  print as a JSON list the Learn Vocab notes whose Word is one of the headwords
    vocab.py add [--deck <name>]   read {"entries": [...]} on stdin, store the media, add one note per entry, sync
    vocab.py pending               print as a JSON list the notes tagged vocab::incomplete, or "nothing to repair"
    vocab.py repair                read {"images": [...]} on stdin, fill the empty media fields of those notes

Environment:
    ELEVENLABS_API_KEY   sent as the xi-api-key header, never printed
    ELEVENLABS_VOICE_ID  the voice of both audios
    VOCAB_TTS_PROVIDER   audio provider; only "elevenlabs", the default
    ANKI_VOCAB_DECK      deck when --deck is absent (default English::Vocabulary)
    ELEVENLABS_URL       endpoint override for tests (default https://api.elevenlabs.io)
    ANKICONNECT_API_KEY, ANKICONNECT_URL   read by shared/ankiconnect.py

Exit codes:
    0  done (a failed sync, a refused addNote and a missing medium are reported in the output)
    1  Anki unreachable (ensure-running prints the install steps on stdout), unknown provider,
       AnkiConnect error, bad input
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import http.client
import json
import mimetypes
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared"))
import ankiconnect  # noqa: E402
from ankiconnect import URL, WAIT_SECONDS, AnkiDown, AnkiError, request  # noqa: E402

COMMAND = "/anki-english-vocab"
MODEL_NAME = "Learn Vocab"
DEFAULT_DECK = "English::Vocabulary"
TAG = "vocab"
TAG_INCOMPLETE = "vocab::incomplete"
HTTP_TIMEOUT = 30
ELEVENLABS_URL = os.environ.get("ELEVENLABS_URL") or "https://api.elevenlabs.io"

CSS = """.card {
  font-family: arial;
  font-size: 20px;
  text-align: center;
  color: black;
  background-color: white;
}

.image img {
  max-width: 100%;
  max-height: 320px;
}

.word {
  font-size: 32px;
  font-weight: bold;
  margin: 12px 0;
}

.pos {
  font-size: 16px;
  font-style: italic;
  color: #666;
}

.translation {
  color: #666;
}

.form-note {
  font-size: 14px;
  color: #666;
}

.sentence {
  margin-top: 16px;
}
"""

FRONT = """{{#Image}}<div class="image">{{Image}}</div>{{/Image}}

<div class="word">{{Word}}</div>

{{WordAudio}}"""

BACK = """{{FrontSide}}

<hr id=answer>

<div class="pos">{{PartOfSpeech}}</div>
<div class="definition">{{Definition}}</div>
<div class="translation">{{Translation}}</div>
{{#FormNote}}<div class="form-note">{{FormNote}}</div>{{/FormNote}}

<div class="sentence">{{Sentence}}</div>

{{SentenceAudio}}"""

MODEL = {
    "modelName": MODEL_NAME,
    "inOrderFields": ["Key", "Word", "WordAudio", "Image", "PartOfSpeech", "Definition", "Translation", "Sentence", "SentenceAudio", "FormNote"],
    "css": CSS,
    "cardTemplates": [{"Name": "Card 1", "Front": FRONT, "Back": BACK}],
}

MEDIA = {"word_audio": ("WordAudio", "word audio"), "sentence_audio": ("SentenceAudio", "sentence audio"), "image": ("Image", "image")}
ENTRY_KEYS = ("word", "part_of_speech", "definition", "translation", "sentence")
SKIP_KEYS = ("word", "part_of_speech", "definition")
OPTIONAL_KEYS = ("found", "form_note", "image_url", "image_error")
MARKUP = re.compile(r"</?[A-Za-z][^>]*>")


class MediaError(Exception):
    pass


class Provider(NamedTuple):
    env: tuple[str, ...]
    speak: Callable[[str], bytes]


def one_line(text) -> str:
    return " ".join(str(text).split())


def plain(text: str) -> str:
    return html.unescape(MARKUP.sub("", text)).strip()


def fetch(req) -> tuple[bytes, str]:
    try:
        with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT) as response:
            if response.status != 200:
                raise MediaError(f"HTTP {response.status}")
            data, content_type = response.read(), response.headers.get_content_type()
    except urllib.error.HTTPError as exc:
        raise MediaError(f"HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError) as exc:
        timed_out = isinstance(getattr(exc, "reason", exc), TimeoutError)
        raise MediaError("timed out" if timed_out else "no answer") from exc
    except (http.client.HTTPException, ValueError) as exc:
        # the text of these can hold the request headers, so it never reaches the output
        raise MediaError("request failed") from exc
    if not data:
        raise MediaError("empty answer")
    return data, content_type


def elevenlabs(text: str) -> bytes:
    voice = urllib.parse.quote(os.environ["ELEVENLABS_VOICE_ID"], safe="")
    req = urllib.request.Request(
        f"{ELEVENLABS_URL}/v1/text-to-speech/{voice}",
        data=json.dumps({"text": text}).encode("utf-8"),
        headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"], "Content-Type": "application/json"},
    )
    return fetch(req)[0]


PROVIDERS = {"elevenlabs": Provider(("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"), elevenlabs)}


def provider() -> Provider:
    name = os.environ.get("VOCAB_TTS_PROVIDER") or "elevenlabs"
    if name not in PROVIDERS:
        sys.exit(f"VOCAB_TTS_PROVIDER={name} is not supported; available: {', '.join(PROVIDERS)}")
    return PROVIDERS[name]


def unset_variables(tts: Provider) -> list[str]:
    return [name for name in tts.env if not os.environ.get(name)]


def media_name(key: str, word: str, kind: str, extension: str) -> str:
    stem = re.sub(r"[^a-z0-9]+", "-", word.lower()).strip("-")[:40]
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]
    return f"vocab-{stem}-{digest}-{kind}{extension}"


def store(name: str, data: bytes) -> str:
    # deleteExisting off: a name already taken by other bytes comes back renamed instead of replacing a file a note uses
    params = {"filename": name, "data": base64.b64encode(data).decode("ascii"), "deleteExisting": False}
    return request("storeMediaFile", params, timeout=60.0)


def make_medium(kind: str, tts: Provider, key: str, word: str, sentence: str, image: dict) -> str:
    if kind == "image":
        url = image.get("url")
        if not url:
            raise MediaError(image.get("error") or "no result URL")
        if not url.lower().startswith(("http://", "https://")):
            raise MediaError("not an http(s) URL")
        data, content_type = fetch(url)
        extension = mimetypes.guess_extension(content_type) or Path(urllib.parse.urlsplit(url).path).suffix
        return f'<img src="{store(media_name(key, word, "image", extension), data)}">'
    unset = unset_variables(tts)
    if unset:
        raise MediaError(f"{unset[0]} unset")
    data = tts.speak(word if kind == "word_audio" else sentence)
    return f"[sound:{store(media_name(key, word, kind.removesuffix('_audio'), '.mp3'), data)}]"


def make_media(kinds, tts: Provider, key: str, word: str, sentence: str, image: dict) -> tuple[dict, list[str]]:
    """Field values for the media that could be made, and one reason per medium that could not."""
    made, reasons = {}, []
    for kind in kinds:
        field, label = MEDIA[kind]
        try:
            made[field] = make_medium(kind, tts, key, word, sentence, image)
        except MediaError as exc:
            reasons.append(f"{label}: {one_line(exc)}")
    return made, reasons


def export_hint(tts: Provider, reasons: list[str]) -> None:
    if any(reason.endswith(" unset") for reason in reasons):
        print(f"export {' and '.join(unset_variables(tts))}, then run {COMMAND} --repair")


def read_stdin() -> dict:
    raw = "" if sys.stdin.isatty() else sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        sys.exit(f"stdin is not valid JSON: {exc}")
    if not isinstance(data, dict):
        sys.exit("stdin must hold a JSON object")
    return data


def read_entries() -> list[dict]:
    entries = read_stdin().get("entries")
    if not isinstance(entries, list) or not entries:
        sys.exit('stdin must hold {"entries": [...]} with one entry at least')
    for number, item in enumerate(entries, 1):
        if not isinstance(item, dict):
            sys.exit(f"entry {number}: not an object")
        required = SKIP_KEYS if item.get("skip") else ENTRY_KEYS
        missing = [key for key in required if not isinstance(item.get(key), str) or not item[key].strip()]
        if missing:
            sys.exit(f"entry {number} ({item.get('word') or '?'}): missing {', '.join(missing)}")
        wrong = [key for key in OPTIONAL_KEYS if not isinstance(item.get(key, ""), (str, type(None)))]
        if wrong:
            sys.exit(f"entry {number} ({item['word']}): {', '.join(wrong)} must be a string or null")
    return entries


def bold(sentence: str, found: str | None) -> str | None:
    """The sentence with the first whole-word occurrence of `found` in bold, or None when it is not there."""
    match = re.search(rf"(?<!\w){re.escape(found)}(?!\w)", sentence, re.IGNORECASE) if found else None
    if not match:
        return None
    return f"{sentence[: match.start()]}<b>{match.group()}</b>{sentence[match.end() :]}"


def add_entry(item: dict, deck: str, tts: Provider) -> tuple[str, str, list[str]]:
    word, sentence, found = item["word"], item["sentence"], item.get("found")
    label = f"{word} ({item['part_of_speech']})"
    key = f"{word} · {item['definition']}"
    marked = bold(sentence, found)
    fields = {
        "Key": key,
        "Word": word,
        "PartOfSpeech": item["part_of_speech"],
        "Definition": item["definition"],
        "Translation": item["translation"],
        "Sentence": marked or sentence,
        "FormNote": "" if found and found.casefold() == word.casefold() else item.get("form_note") or "",
    }
    image = {"url": item.get("image_url"), "error": item.get("image_error")}
    made, reasons = make_media(MEDIA, tts, key, word, MARKUP.sub("", sentence), image)
    fields.update(made)
    tags = [TAG, TAG_INCOMPLETE] if reasons else [TAG]
    try:
        request("addNote", {"note": {"deckName": deck, "modelName": MODEL_NAME, "fields": fields, "tags": tags}}, timeout=30.0)
    except AnkiError as exc:
        return "failed", f"{label} - {one_line(exc)}", reasons
    details = reasons if marked else [*reasons, f'sentence does not contain "{word}"']
    return ("incomplete" if reasons else "added"), " - ".join(filter(None, [label, "; ".join(details)])), reasons


def vocab_notes(query: str) -> list[dict]:
    ids = request("findNotes", {"query": query})
    infos = request("notesInfo", {"notes": ids}, timeout=60.0) if ids else []
    return [info for info in infos if info.get("modelName") == MODEL_NAME]


def field(info: dict, name: str) -> str:
    return info["fields"][name]["value"]


def missing_media(info: dict) -> list[str]:
    return [kind for kind, (name, _) in MEDIA.items() if not field(info, name).strip()]


def cmd_ensure_running(args) -> None:
    ankiconnect.wait_until_up(f"Nothing was generated or written. Then run the same {COMMAND} call again.", args.wait)
    ankiconnect.check_permission(f"{COMMAND} again")


def cmd_ensure_model(_args) -> None:
    if MODEL_NAME not in request("modelNames"):
        request("createModel", MODEL)
        print(f"created note type {MODEL_NAME}")


def cmd_model(_args) -> None:
    print(json.dumps(MODEL, indent=2, ensure_ascii=False))


def cmd_lookup(args) -> None:
    wanted = {word.casefold() for word in args.headwords}
    matches = [info for info in vocab_notes(f'"note:{MODEL_NAME}"') if plain(field(info, "Word")).casefold() in wanted]
    decks = request("getDecks", {"cards": [info["cards"][0] for info in matches]}) if matches else {}
    deck_of = {card: deck for deck, cards in decks.items() for card in cards}
    found = [
        {
            "note_id": info["noteId"],
            "word": plain(field(info, "Word")),
            "part_of_speech": plain(field(info, "PartOfSpeech")),
            "definition": plain(field(info, "Definition")),
            "deck": deck_of.get(info["cards"][0]),
        }
        for info in matches
    ]
    print(json.dumps(found, indent=2, ensure_ascii=False))


def cmd_add(args) -> None:
    entries = read_entries()
    deck = args.deck or os.environ.get("ANKI_VOCAB_DECK") or DEFAULT_DECK
    request("createDeck", {"deck": deck})
    counts = dict.fromkeys(("added", "incomplete", "skipped", "failed"), 0)
    reasons: list[str] = []
    for item in entries:
        if item.get("skip"):
            status, text = "skipped", f"already in Anki: {item['word']} ({item['part_of_speech']}) - {item['definition']}"
        else:
            status, text, missing = add_entry(item, deck, args.tts)
            reasons += missing
        counts[status] += 1
        print(f"{status} {text}", flush=True)
    export_hint(args.tts, reasons)
    if counts["added"] + counts["incomplete"]:
        try:
            request("sync", timeout=120.0)
        except (AnkiDown, AnkiError) as exc:
            print(f"sync failed (the notes are in Anki, sync by hand): {one_line(exc)}")
    print(f"added {counts['added']} · incomplete {counts['incomplete']} · skipped {counts['skipped']} (already in Anki) · failed {counts['failed']}")
    pending = len(request("findNotes", {"query": f"tag:{TAG_INCOMPLETE}"}))
    if pending:
        print(f"{pending} incomplete cards in Anki; run {COMMAND} --repair")


def cmd_pending(_args) -> None:
    notes = vocab_notes(f"tag:{TAG_INCOMPLETE}")
    if not notes:
        print("nothing to repair")
        return
    pending = [
        {
            "note_id": info["noteId"],
            "word": plain(field(info, "Word")),
            "definition": plain(field(info, "Definition")),
            "sentence": plain(field(info, "Sentence")),
            "missing": missing_media(info),
        }
        for info in notes
    ]
    print(json.dumps(pending, indent=2, ensure_ascii=False))


def cmd_repair(args) -> None:
    listed = read_stdin().get("images") or []
    if not isinstance(listed, list):
        sys.exit('stdin must hold {"images": [...]}')
    images = {str(item.get("note_id")): item for item in listed if isinstance(item, dict)}
    notes = vocab_notes(f"tag:{TAG_INCOMPLETE}")
    if not notes:
        print("nothing to repair")
        return
    repaired = 0
    reasons: list[str] = []
    for info in notes:
        word = plain(field(info, "Word"))
        image = images.get(str(info["noteId"])) or {}
        made, missing = make_media(missing_media(info), args.tts, plain(field(info, "Key")), word, plain(field(info, "Sentence")), image)
        if made:
            request("updateNoteFields", {"note": {"id": info["noteId"], "fields": made}})
        if missing:
            reasons += missing
            print(f"still incomplete {word} - {'; '.join(missing)}", flush=True)
            continue
        request("removeTags", {"notes": [info["noteId"]], "tags": TAG_INCOMPLETE})
        repaired += 1
        print(f"repaired {word}", flush=True)
    export_hint(args.tts, reasons)
    print(f"repaired {repaired} · still incomplete {len(notes) - repaired}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    running = sub.add_parser("ensure-running")
    running.add_argument("--wait", type=int, default=WAIT_SECONDS, help=argparse.SUPPRESS)
    running.set_defaults(func=cmd_ensure_running)
    sub.add_parser("ensure-model").set_defaults(func=cmd_ensure_model)
    sub.add_parser("model").set_defaults(func=cmd_model)
    lookup = sub.add_parser("lookup")
    lookup.add_argument("headwords", nargs="+", metavar="headword")
    lookup.set_defaults(func=cmd_lookup)
    add = sub.add_parser("add")
    add.add_argument("--deck", default=None, help="deck for the new notes")
    add.set_defaults(func=cmd_add)
    sub.add_parser("pending").set_defaults(func=cmd_pending)
    sub.add_parser("repair").set_defaults(func=cmd_repair)
    args = parser.parse_args()
    args.tts = provider()
    try:
        args.func(args)
    except AnkiDown:
        sys.exit(f"AnkiConnect unreachable at {URL}; run vocab.py ensure-running first")
    except AnkiError as exc:
        sys.exit(one_line(exc))


if __name__ == "__main__":
    main()
