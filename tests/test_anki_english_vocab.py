#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "pyyaml"]
# ///
"""Proofs for .checks/anki-english-vocab.md, one test per check.

    uv run --script tests/test_anki_english_vocab.py                  # every proof
    uv run --script tests/test_anki_english_vocab.py -k test_c26      # one proof
    uv run --script tests/test_anki_english_vocab.py -m "not anki"    # leave the real Anki alone

`vocab.py` runs as a subprocess against a mock AnkiConnect on ANKICONNECT_URL and a mock HTTP
server on ELEVENLABS_URL that also serves the images. Three proofs (C13, C14 and the timeout case
of C38) load the module and replace `urllib.request.urlopen` instead. The test marked `anki` reads the real AnkiConnect on
127.0.0.1:8765 and writes nothing: it checks the note the real run of the skill left there.
"""

from __future__ import annotations

import ast
import base64
import email.message
import hashlib
import importlib.util
import io
import json
import os
import re
import socket
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "anki-english-vocab"
VOCAB = SKILL / "scripts" / "vocab.py"
SKILL_MD = SKILL / "SKILL.md"
NOTE_TYPES = SKILL / "references" / "note-types.md"
RULES = SKILL / "references" / "drafting-rules.md"
ANKI_CARDS = REPO / "skills" / "anki-cards" / "scripts" / "anki.py"
SHARED = REPO / "shared" / "ankiconnect.py"
INSTALL = REPO / "install.sh"
README = REPO / "README.md"
VALIDATE_SKILL = Path.home() / ".claude" / "skills" / "skill-architect" / "scripts" / "validate_skill.py"

REAL_ANKI = "http://127.0.0.1:8765"
KEY = "sk-proof-key-that-must-never-be-printed-0123456789"
VOICE = "voice-proof-123"
FIELDS = ["Key", "Word", "WordAudio", "Image", "PartOfSpeech", "Definition", "Translation", "Sentence", "SentenceAudio", "FormNote"]
MEDIA_FIELDS = ("WordAudio", "SentenceAudio", "Image")
BACK_ONLY = ("PartOfSpeech", "Definition", "Translation", "FormNote", "Sentence", "SentenceAudio")
INCOMPLETE = "vocab::incomplete"
MP3 = b"ID3\x04\x00\x00\x00\x00\x00\x21"
PNG = b"\x89PNG\r\n\x1a\n" + b"proof-png-bytes"
JPEG = b"\xff\xd8\xff\xe0" + b"proof-jpeg-bytes"
DEFINITION = "unwilling and hesitant to do something"
SENTENCE = "She was reluctant to leave."
TOTAL_LINE = re.compile(r"^added \d+ · incomplete \d+ · skipped \d+ \(already in Anki\) · failed \d+$")
SCRUBBED = ("ANKICONNECT_URL", "ANKICONNECT_API_KEY", "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "ELEVENLABS_URL", "VOCAB_TTS_PROVIDER", "ANKI_VOCAB_DECK")

anki_live = pytest.mark.anki


# --- helpers ---------------------------------------------------------------


def plain(html: str) -> str:
    return re.sub(r"<[^>]+>", "", html)


def base_env(**overrides: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in SCRUBBED}
    env.update({k: v for k, v in overrides.items() if v is not None})
    return env


def dead_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


def fake_open_bin(tmp_path: Path) -> tuple[dict, Path]:
    """An `open` on PATH that records its arguments instead of launching anything."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "open.log"
    script = bin_dir / "open"
    script.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n', encoding="utf-8")
    script.chmod(0o755)
    return base_env(PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}"), log


def run_vocab(*args: str, anki=None, web=None, stdin: str | None = None, env: dict | None = None, key: str | None = KEY, voice: str | None = VOICE, provider: str | None = None, deck: str | None = None, timeout: float = 60) -> subprocess.CompletedProcess:
    env = dict(env or base_env())
    env["ANKICONNECT_URL"] = anki.url if anki else dead_url()
    env["ELEVENLABS_URL"] = web.url if web else dead_url()
    for name, value in (("ELEVENLABS_API_KEY", key), ("ELEVENLABS_VOICE_ID", voice), ("VOCAB_TTS_PROVIDER", provider), ("ANKI_VOCAB_DECK", deck)):
        if value is not None:
            env[name] = value
    return subprocess.run([sys.executable, str(VOCAB), *args], input=stdin if stdin is not None else "", capture_output=True, text=True, env=env, timeout=timeout)


def entry(word: str = "reluctant", pos: str = "adjective", definition: str = DEFINITION, translation: str = "relutante", sentence: str = SENTENCE, found: str | None = "reluctant", **extra) -> dict:
    data = {"word": word, "part_of_speech": pos, "definition": definition, "translation": translation, "sentence": sentence, "found": found}
    data.update(extra)
    return data


def skipped(word: str = "reluctant", pos: str = "adjective", definition: str = DEFINITION) -> dict:
    return {"skip": True, "word": word, "part_of_speech": pos, "definition": definition}


def add(entries: list[dict], anki, web, *args: str, **kwargs) -> subprocess.CompletedProcess:
    prepared = []
    for item in entries:
        item = dict(item)
        if not item.get("skip") and "image_url" not in item:
            item["image_url"] = web.url + "/img/scene.png"
        prepared.append(item)
    return run_vocab("add", *args, anki=anki, web=web, stdin=json.dumps({"entries": prepared}), **kwargs)


def ok(proc: subprocess.CompletedProcess) -> str:
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
    assert KEY not in proc.stdout and KEY not in proc.stderr
    return proc.stdout


def refused(proc: subprocess.CompletedProcess, code: int = 1) -> str:
    """The single stderr line of a run that must fail with `code` and print nothing on stdout."""
    assert proc.returncode == code, (proc.returncode, proc.stdout, proc.stderr)
    assert proc.stdout == "", proc.stdout
    assert KEY not in proc.stderr
    lines = proc.stderr.splitlines()
    assert len(lines) == 1, proc.stderr
    return lines[0]


def skill_text() -> str:
    return SKILL_MD.read_text("utf-8")


def skill_frontmatter() -> tuple[dict, str, list[str]]:
    text = skill_text()
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    raw = text[4:end]
    return yaml.safe_load(raw), raw, text[end + 5 :].splitlines()


def section(text: str, heading: str) -> str:
    """The text from `heading` up to the next heading of the same or a higher level, code fences skipped."""
    lines = text[text.index(heading) :].splitlines()
    closing = re.compile(rf"#{{1,{len(heading) - len(heading.lstrip('#'))}}} ")
    kept, fenced = [lines[0]], False
    for line in lines[1:]:
        if line.startswith("```"):
            fenced = not fenced
        elif not fenced and closing.match(line):
            break
        kept.append(line)
    return "\n".join(kept)


def has_all(text: str, *phrases: str) -> None:
    lowered = " ".join(text.lower().split())
    for phrase in phrases:
        assert phrase.lower() in lowered, phrase


def model_payload() -> dict:
    return json.loads(ok(run_vocab("model")))


def template() -> dict:
    [card] = model_payload()["cardTemplates"]
    return card


# --- mock AnkiConnect ---------------------------------------------------------


PARAMS = {
    "version": set(),
    "requestPermission": set(),
    "deckNames": set(),
    "modelNames": set(),
    "sync": set(),
    "createDeck": {"deck"},
    "createModel": {"modelName", "inOrderFields", "cardTemplates", "css", "isCloze"},
    "findNotes": {"query"},
    "notesInfo": {"notes", "query"},
    "cardsInfo": {"cards"},
    "getDecks": {"cards"},
    "storeMediaFile": {"filename", "data", "path", "url", "skipHash", "deleteExisting"},
    "deleteMediaFile": {"filename"},
    "addNote": {"note"},
    "updateNoteFields": {"note"},
    "addTags": {"notes", "tags"},
    "removeTags": {"notes", "tags"},
}


class MockAnki:
    """AnkiConnect v6 on a free loopback port, with notes, tags and media; records every request body.

    It refuses what the installed add-on refuses: a request without version 6, a parameter the action
    does not take, a template naming an unknown field, a media file with no data.
    """

    def __init__(self, models=("Learn Vocab",), decks=("Default",)):
        self.models = set(models)
        self.decks = list(decks)
        self.notes: dict[int, dict] = {}
        self.media: dict[str, bytes] = {}
        self.returned: list[str] = []
        self.ghosts: list[int] = []
        self.requests: list[dict] = []
        self.errors: dict[str, str] = {}
        self.next_id = 1759800000001
        self.version = 6
        self.permission = {"permission": "granted", "requireApikey": False, "version": 6}

    def seed(self, word: str, definition: str, *, pos: str = "noun", deck: str = "English::Vocabulary", model: str = "Learn Vocab", tags=("vocab",), **fields) -> int:
        note_id = self.next_id
        self.next_id += 1
        values = dict.fromkeys(FIELDS, "")
        values.update(
            Key=f"{word} · {definition}",
            Word=word,
            PartOfSpeech=pos,
            Definition=definition,
            Translation="tradução",
            Sentence=f"A sentence with <b>{word}</b> in it.",
            WordAudio="[sound:seed-word.mp3]",
            SentenceAudio="[sound:seed-sentence.mp3]",
            Image='<img src="seed-image.png">',
        )
        values.update(fields)
        if deck not in self.decks:
            self.decks.append(deck)
        self.notes[note_id] = {"modelName": model, "deckName": deck, "fields": values, "tags": list(tags)}
        return note_id

    def find(self, query: str) -> list[int]:
        terms = []
        for quoted, keyed, bare in re.findall(r'"([^"]*)"|(-?\w+:"[^"]*")|(\S+)', query):
            terms.append(quoted or keyed.replace('"', "") or bare)
        found = []
        for note_id, note in self.notes.items():
            if all(self.matches(note_id, note, term) for term in terms):
                found.append(note_id)
        return found + self.ghosts

    def matches(self, note_id: int, note: dict, term: str) -> bool:
        if term.startswith("-"):
            return not self.matches(note_id, note, term[1:])
        key, _, value = term.partition(":")
        key, value = key.casefold(), value.casefold()
        if key == "note":
            return note["modelName"].casefold() == value
        if key == "tag":
            return any(tag.casefold() == value or tag.casefold().startswith(value + "::") for tag in note["tags"])
        if key == "deck":
            return note["deckName"].casefold() == value
        if key == "nid":
            return str(note_id) == value
        for name, content in note["fields"].items():
            if name.casefold() == key:
                return plain(content).casefold() == value
        raise ValueError(f"unsupported search term {term!r}")

    def info(self, note_id: int) -> dict:
        note = self.notes[note_id]
        return {
            "noteId": note_id,
            "tags": list(note["tags"]),
            "fields": {name: {"value": value, "order": order} for order, (name, value) in enumerate(note["fields"].items())},
            "modelName": note["modelName"],
            "cards": [note_id * 10],
        }

    def answer(self, body: dict) -> dict:
        self.requests.append(body)
        action = body.get("action")
        params = body.get("params") or {}
        if action in self.errors:
            return {"result": None, "error": self.errors[action]}
        if body.get("version") != 6:
            return {"result": None, "error": "this mock answers version 6 only"}
        unexpected = sorted(set(params) - PARAMS.get(action, set(params)))
        if unexpected:
            return {"result": None, "error": f"{action}() got an unexpected keyword argument '{unexpected[0]}'"}
        try:
            return {"result": self.dispatch(action, params), "error": None}
        except ValueError as exc:
            return {"result": None, "error": str(exc)}

    def dispatch(self, action: str, params: dict):
        if action == "version":
            return self.version
        if action == "requestPermission":
            return self.permission
        if action == "deckNames":
            return list(self.decks)
        if action == "createDeck":
            if params["deck"] not in self.decks:
                self.decks.append(params["deck"])
            return 1
        if action == "modelNames":
            return sorted(self.models)
        if action == "createModel":
            if params["modelName"] in self.models:
                raise ValueError("Model name already exists")
            known = {*params["inOrderFields"], "FrontSide"}
            for card in params["cardTemplates"]:
                for name in re.findall(r"\{\{[#/^]?(?:[a-z-]+:)*([^{}:]+)\}\}", card["Front"] + card["Back"]):
                    if name not in known:
                        raise ValueError(f"template names an unknown field: {name}")
            self.models.add(params["modelName"])
            return {"id": 1, "name": params["modelName"]}
        if action == "findNotes":
            return self.find(params.get("query") or "")
        if action == "notesInfo":
            ids = params["notes"] if "notes" in params else self.find(params["query"])
            return [self.info(note_id) if note_id in self.notes else {} for note_id in ids]
        if action == "cardsInfo":
            return [{"cardId": card, "note": card // 10, "deckName": self.notes[card // 10]["deckName"], "modelName": self.notes[card // 10]["modelName"]} for card in params["cards"]]
        if action == "getDecks":
            decks: dict[str, list[int]] = {}
            for card in params["cards"]:
                decks.setdefault(self.notes[card // 10]["deckName"], []).append(card)
            return decks
        if action == "storeMediaFile":
            if not params.get("data"):
                raise ValueError('You must provide a "data", "path", or "url" field.')
            data = base64.b64decode(params["data"])
            name = "stored-" + params["filename"]
            if not params.get("deleteExisting", True) and self.media.get(name, data) != data:
                stem, dot, suffix = name.rpartition(".")
                name = f"{stem}-{hashlib.sha1(data).hexdigest()}{dot}{suffix}"
            self.media[name] = data
            self.returned.append(name)
            return name
        if action == "deleteMediaFile":
            self.media.pop(params["filename"], None)
            return None
        if action == "addNote":
            return self.add_note(params["note"])
        if action == "updateNoteFields":
            note = self.notes[params["note"]["id"]]
            for name, value in params["note"]["fields"].items():
                if name in note["fields"]:
                    note["fields"][name] = value
            return None
        if action in ("addTags", "removeTags"):
            for note_id in params["notes"]:
                tags = self.notes[note_id]["tags"]
                for tag in params["tags"].split():
                    if action == "addTags" and tag not in tags:
                        tags.append(tag)
                    if action == "removeTags" and tag in tags:
                        tags.remove(tag)
            return None
        if action == "sync":
            return None
        raise ValueError(f"unsupported action {action}")

    def add_note(self, note: dict) -> int:
        if note["modelName"] not in self.models:
            raise ValueError(f"model was not found: {note['modelName']}")
        if note["deckName"] not in self.decks:
            raise ValueError(f"deck was not found: {note['deckName']}")
        values = dict.fromkeys(FIELDS, "")
        values.update({name: value for name, value in note["fields"].items() if name in values})
        if not values["Key"].strip():
            raise ValueError("cannot create note because it is empty")
        if any(other["modelName"] == note["modelName"] and other["fields"]["Key"] == values["Key"] for other in self.notes.values()):
            raise ValueError("cannot create note because it is a duplicate")
        note_id = self.next_id
        self.next_id += 1
        self.notes[note_id] = {"modelName": note["modelName"], "deckName": note["deckName"], "fields": values, "tags": list(note.get("tags") or [])}
        return note_id

    def actions(self) -> list[str]:
        return [r.get("action") for r in self.requests]

    def params(self, action: str) -> list[dict]:
        return [r.get("params") for r in self.requests if r.get("action") == action]

    def added(self) -> list[dict]:
        return [p["note"] for p in self.params("addNote")]

    def stored(self, kind: str) -> list[dict]:
        """storeMediaFile requests whose bytes are audio (`mp3`) or anything else (`image`)."""
        is_audio = lambda p: base64.b64decode(p["data"]).startswith(MP3)  # noqa: E731
        return [p for p in self.params("storeMediaFile") if is_audio(p) == (kind == "mp3")]

    def __enter__(self) -> "MockAnki":
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                data = json.dumps(mock.answer(body)).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


# --- mock ElevenLabs and image host ----------------------------------------------


class MockWeb:
    """Plays ElevenLabs (POST) and the image host (GET) on one loopback port; records every request."""

    def __init__(self):
        self.tts: list[dict] = []
        self.gets: list[str] = []
        self.tts_status = 200
        self.tts_error = json.dumps({"detail": {"status": "refused", "message": f"key {KEY} refused"}}).encode()
        self.images: dict[str, tuple[int, str, bytes]] = {"/img/scene.png": (200, "image/png", PNG)}
        self.cut_short: set[str] = set()

    def texts(self) -> list[str]:
        return [r["body"]["text"] for r in self.tts]

    def __enter__(self) -> "MockWeb":
        mock = self

        class Handler(BaseHTTPRequestHandler):
            def reply(self, status: int, content_type: str, data: bytes) -> None:
                self.send_response(status)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(len(data) + (1000 if self.path in mock.cut_short else 0)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
                mock.tts.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "body": body})
                if mock.tts_status != 200:
                    self.reply(mock.tts_status, "application/json", mock.tts_error)
                else:
                    self.reply(200, "audio/mpeg", MP3 + str(body.get("text")).encode("utf-8"))

            def do_GET(self):
                mock.gets.append(self.path)
                self.reply(*mock.images.get(self.path, (404, "text/plain", b"not found")))

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


@contextmanager
def servers(**anki_kwargs):
    with MockAnki(**anki_kwargs) as anki, MockWeb() as web:
        yield anki, web


# --- in-process harness: the module with urllib.request.urlopen replaced ---------------

IMAGE_URL = "https://images.example.test/scene.png"


class FakeResponse(io.BytesIO):
    def __init__(self, data: bytes, content_type: str):
        super().__init__(data)
        self.status = 200
        self.headers = email.message.Message()
        self.headers["Content-Type"] = content_type

    def getcode(self) -> int:
        return self.status

    def info(self):
        return self.headers


class Wire:
    """Stands in for urlopen: AnkiConnect bodies go to a MockAnki, everything else is recorded."""

    def __init__(self, anki: MockAnki, tts_raises: BaseException | None = None):
        self.anki = anki
        self.tts_raises = tts_raises
        self.tts: list[dict] = []
        self.images: list[dict] = []

    def __call__(self, req, *args, **kwargs):
        url = getattr(req, "full_url", req)
        timeout = kwargs["timeout"] if "timeout" in kwargs else (args[1] if len(args) > 1 else None)
        if "/v1/text-to-speech/" in url:
            self.tts.append({"url": url, "timeout": timeout})
            if self.tts_raises is not None:
                raise self.tts_raises
            return FakeResponse(MP3 + json.loads(req.data)["text"].encode("utf-8"), "audio/mpeg")
        if url == IMAGE_URL:
            self.images.append({"url": url, "timeout": timeout})
            return FakeResponse(PNG, "image/png")
        return FakeResponse(json.dumps(self.anki.answer(json.loads(req.data))).encode("utf-8"), "application/json")


def run_in_process(monkeypatch, capsys, wire: Wire, entries: list[dict]) -> str:
    for name in SCRUBBED:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ELEVENLABS_API_KEY", KEY)
    monkeypatch.setenv("ELEVENLABS_VOICE_ID", VOICE)
    monkeypatch.setattr(urllib.request, "urlopen", wire)
    monkeypatch.delitem(sys.modules, "ankiconnect", raising=False)
    spec = importlib.util.spec_from_file_location("anki_english_vocab_vocab", VOCAB)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    monkeypatch.setattr(sys, "argv", ["vocab.py", "add"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"entries": entries})))
    try:
        module.main()
    except SystemExit as stopped:
        assert stopped.code in (0, None), stopped.code
    captured = capsys.readouterr()
    assert KEY not in captured.out and KEY not in captured.err
    return captured.out


# --- S1: one entry becomes a note ------------------------------------------------


def test_c01_note_payload():
    with servers() as (anki, web):
        ok(add([entry()], anki, web))
    [note] = anki.added()
    assert "options" not in note
    assert note["modelName"] == "Learn Vocab"
    assert note["deckName"] == "English::Vocabulary"
    assert note["tags"] == ["vocab"]
    fields = note["fields"]
    assert set(fields) <= set(FIELDS)
    assert fields["Word"] == "reluctant"
    assert fields["PartOfSpeech"] == "adjective"
    assert fields["Definition"] == DEFINITION
    assert fields["Translation"] == "relutante"
    assert fields["Sentence"] == "She was <b>reluctant</b> to leave."
    assert fields["Key"] == f"reluctant · {DEFINITION}"

    with servers() as (anki, web):
        ok(add([entry("Monday", "noun", "the day after Sunday", "segunda-feira", "See you on Monday.", "Monday")], anki, web))
    [note] = anki.added()
    assert note["fields"]["Key"] == "Monday · the day after Sunday"


LONG_TAIL = " ".join(["and then she waited a little longer by the door"] * 6)
GIVEN_SENTENCES = [
    ("Reluctant as she was, she signed.", "<b>Reluctant</b> as she was, she signed."),
    ('"I\'m reluctant," she said; he wasn\'t.', '"I\'m <b>reluctant</b>," she said; he wasn\'t.'),
    (f"Às 7h, no café — “she was reluctant”, disse João, {LONG_TAIL}.", f"Às 7h, no café — “she was <b>reluctant</b>”, disse João, {LONG_TAIL}."),
    ("He was reluctant, then less reluctant, then gone.", "He was <b>reluctant</b>, then less reluctant, then gone."),
    ("R&D was reluctant\tto pay > 5 % or < 3 %.", "R&D was <b>reluctant</b>\tto pay > 5 % or < 3 %."),
]


@pytest.mark.parametrize(("sentence", "expected"), GIVEN_SENTENCES, ids=["capitalised", "quotes", "non-ascii-long", "twice", "symbols"])
def test_c02_given_sentence_untouched(sentence, expected):
    with servers() as (anki, web):
        out = ok(add([entry(sentence=sentence)], anki, web))
    [note] = anki.added()
    written = note["fields"]["Sentence"]
    assert written.count("<b>") == 1 and written.count("</b>") == 1
    assert written.replace("<b>", "").replace("</b>", "") == sentence
    assert written == expected
    line = out.splitlines()[0]
    assert line.startswith("added "), line
    assert "sentence" not in line, line


WHOLE_WORDS = [
    ("art", "The party had art on every wall.", "The party had <b>art</b> on every wall."),
    ("art", "The smart art dealer left.", "The smart <b>art</b> dealer left."),
    ("art", "Artists love art.", "Artists love <b>art</b>."),
    ("Mr.", "Mrs Smith met Mr. Jones.", "Mrs Smith met <b>Mr.</b> Jones."),
]


@pytest.mark.parametrize(("word", "sentence", "expected"), WHOLE_WORDS, ids=["inside-a-word", "suffix-of-a-word", "prefix-of-a-word", "punctuation"])
def test_c02_whole_word(word, sentence, expected):
    with servers() as (anki, web):
        ok(add([entry(word, "noun", "a definition", "tradução", sentence, word)], anki, web))
    [note] = anki.added()
    assert note["fields"]["Sentence"] == expected


def test_c03_generated_sentence_rule():
    has_all(RULES.read_text("utf-8"), "an entry without a sentence: write one English sentence", "that contains the headword or one of its inflections", "set `found` to the form you used")


def test_c04_inflected_form():
    dwell = entry("dwell", "verb", "to keep thinking or talking about something", "remoer", "She dwelt on it for days", "dwelt", form_note="dwelt: past tense of dwell")
    with servers() as (anki, web):
        ok(add([dwell], anki, web))
    [note] = anki.added()
    assert note["fields"]["Word"] == "dwell"
    assert note["fields"]["Sentence"] == "She <b>dwelt</b> on it for days"
    assert note["fields"]["FormNote"] == "dwelt: past tense of dwell"
    assert sorted(web.texts()) == sorted(["dwell", "She dwelt on it for days"])
    [word_audio] = [p for p in anki.stored("mp3") if base64.b64decode(p["data"]) == MP3 + b"dwell"]
    assert note["fields"]["WordAudio"] == f"[sound:stored-{word_audio['filename']}]"


def test_c05_form_note_empty_for_headword():
    with servers() as (anki, web):
        ok(add([entry(sentence="Reluctant as ever, she left.", found="Reluctant", form_note="Reluctant: capitalised form")], anki, web))
    [note] = anki.added()
    assert note["fields"].get("FormNote", "") == ""


def test_c06_expressions():
    entries = [
        entry("give up", "phrasal verb", "to stop trying", "desistir", "Never give up on a friend.", "give up"),
        entry("a blessing in disguise", "idiom", "something bad that turns out well", "um mal que veio para o bem", "Losing that job was a blessing in disguise.", "a blessing in disguise"),
    ]
    with servers() as (anki, web):
        ok(add(entries, anki, web))
    first, second = anki.added()
    assert first["fields"]["Word"] == "give up"
    assert first["fields"]["Sentence"] == "Never <b>give up</b> on a friend."
    assert second["fields"]["Word"] == "a blessing in disguise"
    assert second["fields"]["Sentence"] == "Losing that job was <b>a blessing in disguise</b>."
    has_all(skill_text(), "a word or an expression")


@pytest.mark.parametrize("found", [None, "hesitant"], ids=["null", "not-in-sentence"])
def test_c07_sentence_without_the_word(found):
    sentence = "She did not want to leave."
    with servers() as (anki, web):
        out = ok(add([entry(sentence=sentence, found=found)], anki, web))
    [note] = anki.added()
    assert note["fields"]["Sentence"] == sentence
    assert 'sentence does not contain "reluctant"' in out.splitlines()[0]


@pytest.mark.parametrize(
    ("args", "variable", "expected"),
    [(["--deck", "Words::Flag"], "Words::Variable", "Words::Flag"), ([], "Words::Variable", "Words::Variable"), ([], None, "English::Vocabulary")],
    ids=["flag", "variable", "default"],
)
def test_c08_deck_precedence(args, variable, expected):
    with servers() as (anki, web):
        ok(add([entry()], anki, web, *args, deck=variable))
    assert anki.params("createDeck") == [{"deck": expected}]
    actions = anki.actions()
    assert actions.index("createDeck") < actions.index("addNote")
    [note] = anki.added()
    assert note["deckName"] == expected


def test_c09_create_model():
    with MockAnki(models=("Basic",)) as anki:
        ok(run_vocab("ensure-model", anki=anki))
    assert anki.actions() == ["modelNames", "createModel"]
    [payload] = anki.params("createModel")
    assert payload["modelName"] == "Learn Vocab"
    assert payload["inOrderFields"] == FIELDS
    [card] = payload["cardTemplates"]
    assert card["Name"] == "Card 1"
    for name in ("Image", "Word", "WordAudio"):
        assert "{{%s}}" % name in card["Front"], name
    for name in BACK_ONLY:
        assert "{{%s}}" % name in card["Back"], name
        assert "{{%s}}" % name not in card["Front"], name
    assert "{{FrontSide}}" in card["Back"]


def test_c10_model_never_modified():
    with MockAnki(models=("Learn Vocab", "Basic")) as anki:
        ok(run_vocab("ensure-model", anki=anki))
    assert anki.actions() == ["modelNames"]


def test_c11_empty_field_renders_nothing():
    card = template()
    assert card["Front"].count("{{Image}}") == 1
    assert re.search(r"\{\{#Image\}\}.*\{\{Image\}\}.*\{\{/Image\}\}", card["Front"], re.S)
    assert card["Back"].count("{{FormNote}}") == 1
    assert re.search(r"\{\{#FormNote\}\}.*\{\{FormNote\}\}.*\{\{/FormNote\}\}", card["Back"], re.S)
    assert 'class="image"' not in re.sub(r"\{\{#Image\}\}.*?\{\{/Image\}\}", "", card["Front"], flags=re.S)
    assert 'class="form-note"' not in re.sub(r"\{\{#FormNote\}\}.*?\{\{/FormNote\}\}", "", card["Back"], flags=re.S)
    assert "{{WordAudio}}" in [line.strip() for line in card["Front"].splitlines()]
    assert "{{SentenceAudio}}" in [line.strip() for line in card["Back"].splitlines()]


# --- S2: image and audio ------------------------------------------------------------


def test_c12_two_tts_requests():
    with servers() as (anki, web):
        ok(add([entry(sentence="She was <i>reluctant</i> to leave.")], anki, web))
    assert len(web.tts) == 2
    for request in web.tts:
        assert request["path"] == f"/v1/text-to-speech/{VOICE}"
        assert request["headers"]["xi-api-key"] == KEY
    bodies = sorted(web.tts, key=lambda r: len(r["body"]["text"]))
    assert [r["body"] for r in bodies] == [{"text": "reluctant"}, {"text": SENTENCE}]


def test_c13_default_endpoint(monkeypatch, capsys):
    wire = Wire(MockAnki())
    run_in_process(monkeypatch, capsys, wire, [entry(image_url=IMAGE_URL)])
    assert [call["url"] for call in wire.tts] == [f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}"] * 2


def test_c14_timeouts(monkeypatch, capsys):
    wire = Wire(MockAnki())
    run_in_process(monkeypatch, capsys, wire, [entry(image_url=IMAGE_URL)])
    assert [call["timeout"] for call in wire.tts] == [30, 30]
    assert [call["timeout"] for call in wire.images] == [30]


def test_c15_audio_stored():
    with servers() as (anki, web):
        ok(add([entry()], anki, web))
    [note] = anki.added()
    audio = {base64.b64decode(p["data"]): p for p in anki.stored("mp3")}
    assert set(audio) == {MP3 + b"reluctant", MP3 + SENTENCE.encode()}
    for params in audio.values():
        assert "url" not in params and "path" not in params
    assert note["fields"]["WordAudio"] == f"[sound:stored-{audio[MP3 + b'reluctant']['filename']}]"
    assert note["fields"]["SentenceAudio"] == f"[sound:stored-{audio[MP3 + SENTENCE.encode()]['filename']}]"


@pytest.mark.parametrize("provider", [None, "", "elevenlabs"], ids=["unset", "empty", "elevenlabs"])
def test_c16_provider_default(provider):
    with servers() as (anki, web):
        env = base_env(VOCAB_TTS_PROVIDER="") if provider == "" else None
        ok(add([entry()], anki, web, env=env, provider=provider or None))
    assert len(web.tts) == 2
    assert len(anki.added()) == 1


SUBCOMMANDS = {
    "ensure-running": (("ensure-running",), ""),
    "ensure-model": (("ensure-model",), ""),
    "lookup": (("lookup", "reluctant"), ""),
    "add": (("add",), json.dumps({"entries": [entry(image_url=None)]})),
    "pending": (("pending",), ""),
    "repair": (("repair",), "{}"),
}


@pytest.mark.parametrize("name", list(SUBCOMMANDS))
def test_c17_unknown_provider(tmp_path, name):
    args, stdin = SUBCOMMANDS[name]
    env, log = fake_open_bin(tmp_path)
    with servers() as (anki, web):
        anki.seed("reluctant", DEFINITION, tags=("vocab", INCOMPLETE), WordAudio="")
        line = refused(run_vocab(*args, anki=anki, web=web, stdin=stdin, env=env, provider="say"))
    assert "say" in line and "elevenlabs" in line, line
    assert anki.requests == []
    assert web.tts == []
    assert not log.exists()


def test_c18_generate_image_instruction():
    text = skill_text()
    has_all(
        text,
        "call `mcp__higgsfield__generate_image` once per entry to write (never for a skipped one)",
        'with `model: "gpt_image_2_5"`, `aspect_ratio: "4:3"` and a `prompt` made of the scene of the entry\'s sentence',
        "followed by the style suffix, unchanged",
    )
    suffix = [line for line in text.splitlines() if "flat illustration" in line.lower()]
    assert suffix, "no style suffix literal"
    has_all(suffix[0], "flat illustration", "solid colours", "simple background", "no text")


def test_c19_image_stored():
    with servers() as (anki, web):
        ok(add([entry()], anki, web))
    assert web.gets == ["/img/scene.png"]
    [image] = anki.stored("image")
    assert base64.b64decode(image["data"]) == PNG
    assert "url" not in image and "path" not in image
    [note] = anki.added()
    assert note["fields"]["Image"] == f'<img src="stored-{image["filename"]}">'


def media_names(fields: dict) -> list[str]:
    text = " ".join(fields.get(name, "") for name in MEDIA_FIELDS)
    return re.findall(r"\[sound:(.+?)\]", text) + re.findall(r'<img src="(.+?)">', text)


def test_c20_media_only_through_store():
    with servers() as (anki, web):
        ok(add([entry()], anki, web))
        pending = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), WordAudio="", SentenceAudio="", Image="")
        ok(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": [{"note_id": pending, "url": web.url + "/img/scene.png"}]})))
    written = anki.added() + [p["note"] for p in anki.params("updateNoteFields")]
    assert len(written) == 2
    for note in written:
        assert not {"audio", "video", "picture"} & set(note), sorted(note)
        names = media_names(note["fields"])
        assert len(names) == 3, note["fields"]
        assert set(names) <= set(anki.returned)


@pytest.mark.parametrize("case", ["ok", "http-401", "voice-unset"])
def test_c21_key_never_printed(case):
    with servers() as (anki, web):
        if case == "http-401":
            web.tts_status = 401
            web.tts_error = json.dumps({"detail": {"status": "invalid_api_key", "message": f"Invalid API key {KEY}"}}).encode()
        proc = add([entry()], anki, web, voice=None if case == "voice-unset" else VOICE)
    out = ok(proc)
    assert KEY not in proc.stdout
    assert KEY not in proc.stderr
    if case == "http-401":
        assert len(web.tts) == 2
        assert "HTTP 401" in out.splitlines()[0]


def media_file_names(content_type: str, data: bytes, item: dict) -> dict[str, str]:
    with servers() as (anki, web):
        web.images["/img/scene.png"] = (200, content_type, data)
        ok(add([item], anki, web))
    [image] = anki.stored("image")
    audio = {base64.b64decode(p["data"])[len(MP3) :].decode(): p["filename"] for p in anki.stored("mp3")}
    return {"word": audio[item["word"]], "sentence": audio[item["sentence"]], "image": image["filename"]}


def test_c22_media_file_names():
    first = media_file_names("image/png", PNG, entry())
    again = media_file_names("image/png", PNG, entry())
    other = media_file_names("image/jpeg", JPEG, entry(definition="slow to agree"))
    assert first == again
    assert len(set(first.values())) == 3
    assert not set(first.values()) & set(other.values())
    assert first["word"].endswith(".mp3") and first["sentence"].endswith(".mp3")
    assert first["image"].endswith(".png")
    assert other["image"].endswith(".jpg")

    with servers() as (anki, web):
        pending = anki.seed("reluctant", DEFINITION, tags=("vocab", INCOMPLETE), Sentence="She was <b>reluctant</b> to leave.", WordAudio="", SentenceAudio="", Image="")
        ok(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": [{"note_id": pending, "url": web.url + "/img/scene.png"}]})))
    assert {p["filename"] for p in anki.params("storeMediaFile")} == set(first.values())


TRANSPORT = {
    "key-ends-in-cr": ("word audio: request failed", "sentence audio: request failed"),
    "image-cut-short": ("image: request failed",),
    "image-empty": ("image: empty answer",),
}


@pytest.mark.parametrize("case", list(TRANSPORT))
def test_c56_transport_failures(case):
    with servers() as (anki, web):
        web.images["/img/broken.png"] = (200, "image/png", b"" if case == "image-empty" else PNG)
        if case == "image-cut-short":
            web.cut_short.add("/img/broken.png")
        broken = entry() if case == "key-ends-in-cr" else entry(image_url=web.url + "/img/broken.png")
        later = entry("dwell", "verb", "to keep thinking about something", "remoer", "She dwelt on it.", "dwelt")
        out = ok(add([broken, later], anki, web, key=KEY + "\r" if case == "key-ends-in-cr" else KEY))
    lines = out.splitlines()
    assert lines[0].startswith("incomplete reluctant"), lines[0]
    for reason in TRANSPORT[case]:
        assert reason in lines[0], lines[0]
    assert lines[1].split()[0] == ("incomplete" if case == "key-ends-in-cr" else "added"), lines[1]
    assert [note["fields"]["Word"] for note in anki.added()] == ["reluctant", "dwell"]
    assert len(anki.notes) == 2
    assert anki.actions().count("sync") == 1
    assert any(TOTAL_LINE.match(line) for line in lines), out


def test_c57_refused_duplicate_keeps_existing_media():
    with servers() as (anki, web):
        web.images["/img/other.png"] = (200, "image/png", PNG + b"-of-the-refused-entry")
        refused_entry = entry(sentence="He seemed reluctant to answer the question.", image_url=web.url + "/img/other.png")
        out = ok(add([entry(), refused_entry], anki, web))
    assert [line.split()[0] for line in out.splitlines()[:2]] == ["added", "failed"]
    stores = anki.params("storeMediaFile")
    assert len(stores) == 6
    assert [p.get("deleteExisting") for p in stores] == [False] * 6
    [note] = anki.notes.values()
    assert note["fields"]["Sentence"] == "She was <b>reluctant</b> to leave."
    [sentence_audio] = re.findall(r"\[sound:(.+?)\]", note["fields"]["SentenceAudio"])
    [image] = re.findall(r'<img src="(.+?)">', note["fields"]["Image"])
    assert anki.media[sentence_audio] == MP3 + SENTENCE.encode()
    assert anki.media[image] == PNG

    with servers() as (anki, web):
        pending = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), WordAudio="", SentenceAudio="", Image="")
        ok(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": [{"note_id": pending, "url": web.url + "/img/scene.png"}]})))
    assert [p.get("deleteExisting") for p in anki.params("storeMediaFile")] == [False] * 3


def test_c58_sentence_audio_keeps_symbols():
    sentence = "Tom & Jerry were reluctant if x < y and y > z, cats&notes too."
    with servers() as (anki, web):
        ok(add([entry(sentence=sentence)], anki, web))
    assert sorted(web.texts()) == sorted(["reluctant", sentence])
    [note] = anki.added()
    assert note["fields"]["Sentence"] == "Tom & Jerry were <b>reluctant</b> if x < y and y > z, cats&notes too."


# --- S3: questions before anything is spent ------------------------------------------


def test_c23_ensure_running_down(tmp_path):
    env, log = fake_open_bin(tmp_path)
    with MockWeb() as web:
        proc = run_vocab("ensure-running", "--wait", "2", web=web, env=env)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert "2055492159" in proc.stdout
    assert "Tools > Add-ons > Get Add-ons..." in proc.stdout
    assert any("/anki-english-vocab" in line and "again" in line for line in proc.stdout.splitlines()), proc.stdout
    assert log.read_text().split() == ["-a", "Anki"]
    assert web.tts == [] and web.gets == []


def test_c24_checks_spend_nothing(tmp_path):
    env, log = fake_open_bin(tmp_path)
    with servers(models=()) as (anki, web):
        anki.seed("draft", "a preliminary version of a text")
        ok(run_vocab("ensure-running", anki=anki, web=web, env=env))
        ok(run_vocab("ensure-model", anki=anki, web=web))
        ok(run_vocab("lookup", "draft", anki=anki, web=web))
    assert {"version", "requestPermission", "modelNames", "createModel", "findNotes"} <= set(anki.actions())
    assert web.tts == [] and web.gets == []
    assert not log.exists()


def test_c25_checks_come_first():
    workflow = section(skill_text(), "## Workflow")
    checks = [workflow.index(f"vocab.py {command}") for command in ("ensure-running", "ensure-model", "lookup")]
    assert checks == sorted(checks)
    assert checks[-1] < workflow.index("mcp__higgsfield__generate_image") < workflow.index("vocab.py add")
    has_all(workflow, "`ensure-running` exit 1: print its stdout as is", "and stop. nothing is generated or written")


def test_c26_lookup_matches():
    with servers() as (anki, web):
        first = anki.seed("draft", "a preliminary version of a text", pos="noun", tags=())
        second = anki.seed("Draft", "a current of cool air in a room", pos="noun", deck="Reading::Novels", tags=("vocab", INCOMPLETE), Image="")
        anki.seed("drafty", "letting cold air in", pos="adjective")
        anki.seed("draft", "a note of another type", model="Other Type")
        found = json.loads(ok(run_vocab("lookup", "draft", anki=anki, web=web)))
    assert isinstance(found, list)
    for item in found:
        assert {"note_id", "word", "part_of_speech", "definition", "deck"} <= set(item)
    assert {(i["note_id"], i["word"], i["part_of_speech"], i["definition"], i["deck"]) for i in found} == {
        (first, "draft", "noun", "a preliminary version of a text", "English::Vocabulary"),
        (second, "Draft", "noun", "a current of cool air in a room", "Reading::Novels"),
    }
    assert len(found) == 2


def test_c27_lookup_no_match():
    with servers() as (anki, web):
        anki.seed("draft", "a preliminary version of a text")
        out = ok(run_vocab("lookup", "reluctant", anki=anki, web=web))
    assert out.strip() == "[]"


def test_c28_sense_question():
    has_all(
        skill_text(),
        "an entry without a sentence whose word has more than one common sense gets a question listing two to four senses, each as part of speech plus a one-line definition",
        "the user picks one or more, and every sense picked becomes its own note",
        "an entry with a sentence gets no sense question: the sense is the one the sentence uses",
    )


def test_c29_already_carded_instruction():
    has_all(
        skill_text(),
        "when `lookup` returns notes for a headword and the entry has no sentence, show the senses already carded and ask whether to add a new one",
        "when `lookup` returns notes for a headword and the entry's sentence uses a sense already carded, the entry is skipped: pass it to `add` with `\"skip\": true`",
        "and generate no image for it",
    )


def test_c30_skipped_entry():
    with servers() as (anki, web):
        out = ok(add([dict(entry(image_url=web.url + "/img/scene.png"), skip=True)], anki, web))
    lines = out.splitlines()
    assert lines[0] == f"skipped already in Anki: reluctant (adjective) - {DEFINITION}"
    assert lines[-1] == "added 0 · incomplete 0 · skipped 1 (already in Anki) · failed 0"
    assert web.tts == [] and web.gets == []
    assert "storeMediaFile" not in anki.actions()
    assert "addNote" not in anki.actions()


def test_c31_one_stop():
    has_all(
        skill_text(),
        "one question or more: stop exactly once, with one message carrying every question of the call, before anything is generated for any entry",
        "no question: print the understood list (one line per entry: headword, part of speech, then `your sentence` or `generated sentence`) and go on without a stop",
    )


def test_c32_empty_input():
    text = skill_text()
    has_all(text, "no entry and no `--repair`: print the usage line and stop")
    assert any(line.startswith("usage: /anki-english-vocab ") for line in text.splitlines())


# --- S4: several entries, one summary --------------------------------------------------

DUPLICATE = "a preliminary version of a text"


def mixed_entries() -> list[dict]:
    return [
        entry(),
        entry("dwell", "verb", "to keep thinking or talking about something", "remoer", "She dwelt on it for days", "dwelt", image_url=None),
        skipped("give up", "phrasal verb", "to stop trying"),
        entry("draft", "noun", DUPLICATE, "rascunho", "The first draft was rough.", "draft"),
    ]


def test_c33_one_line_per_entry():
    with servers() as (anki, web):
        anki.seed("draft", DUPLICATE)
        out = ok(add(mixed_entries(), anki, web))
    lines = out.splitlines()
    assert [line.split()[0] for line in lines[:4]] == ["added", "incomplete", "skipped", "failed"]
    for line, word in zip(lines[:4], ("reluctant", "dwell", "give up", "draft")):
        assert word in line, line
    assert lines[4] == "added 1 · incomplete 1 · skipped 1 (already in Anki) · failed 1"
    assert len(anki.added()) == 3
    assert sorted(note["fields"]["Word"] for note in anki.notes.values()) == ["draft", "dwell", "reluctant"]
    assert "deleteMediaFile" not in anki.actions()


def test_c34_sync_once():
    with servers() as (anki, web):
        ok(add([entry(), entry("dwell", "verb", "to keep thinking about something", "remoer", "She dwelt on it.", "dwelt")], anki, web))
    actions = anki.actions()
    assert actions.count("sync") == 1
    assert actions.index("sync") > max(i for i, action in enumerate(actions) if action == "addNote")


@pytest.mark.parametrize("error", ["auth not configured", "network error\nTraceback (most recent call last):\n  sync failed deep inside"], ids=["one-line", "multi-line"])
def test_c35_sync_error_one_line(error):
    with servers() as (anki, web):
        anki.errors["sync"] = error
        out = ok(add([entry()], anki, web))
    lines = out.splitlines()
    assert len(lines) == 3, out
    assert [line.startswith("sync failed") for line in lines] == [False, True, False]
    assert TOTAL_LINE.match(lines[2]), lines[2]


def test_c36_reminder_line():
    with servers() as (anki, web):
        anki.seed("draft", DUPLICATE, tags=("vocab", INCOMPLETE), WordAudio="")
        out = ok(add([entry(image_url=None)], anki, web))
    assert {"query": "tag:vocab::incomplete"} in anki.params("findNotes")
    actions = anki.actions()
    assert max(i for i, action in enumerate(actions) if action == "findNotes") > actions.index("addNote")
    assert out.splitlines()[-1] == "2 incomplete cards in Anki; run /anki-english-vocab --repair"

    with servers() as (anki, web):
        out = ok(add([entry(image_url=None)], anki, web))
    assert out.splitlines()[-1] == "1 incomplete cards in Anki; run /anki-english-vocab --repair"

    with servers() as (anki, web):
        out = ok(add([entry()], anki, web))
    assert {"query": "tag:vocab::incomplete"} in anki.params("findNotes")
    assert "incomplete cards in Anki" not in out
    assert TOTAL_LINE.match(out.splitlines()[-1]), out


def test_c37_bad_entries_refused():
    with servers() as (anki, web):
        refused(run_vocab("add", anki=anki, web=web, stdin="reluctant: She was reluctant to leave."))
        broken = entry(image_url=None)
        del broken["definition"]
        line = refused(run_vocab("add", anki=anki, web=web, stdin=json.dumps({"entries": [entry(image_url=None, word="dwell"), broken]})))
        unfinished = {"skip": True, "word": "thrive", "part_of_speech": "verb"}
        skip_line = refused(run_vocab("add", anki=anki, web=web, stdin=json.dumps({"entries": [entry(image_url=None, word="dwell"), unfinished]})))
    assert "reluctant" in line and "definition" in line, line
    assert "thrive" in skip_line and "definition" in skip_line, skip_line
    assert web.tts == []
    assert "addNote" not in anki.actions()


# --- S5: incomplete cards and repair -----------------------------------------------------

AUDIO = ("WordAudio", "SentenceAudio")
MISSING = {
    "tts-401": ({"tts_status": 401}, AUDIO, ("word audio: HTTP 401", "sentence audio: HTTP 401")),
    "tts-500": ({"tts_status": 500}, AUDIO, ("word audio: HTTP 500", "sentence audio: HTTP 500")),
    "tts-202": ({"tts_status": 202}, AUDIO, ("word audio: HTTP 202", "sentence audio: HTTP 202")),
    "key-unset": ({"key": None}, AUDIO, ("word audio: ELEVENLABS_API_KEY", "sentence audio: ELEVENLABS_API_KEY")),
    "voice-unset": ({"voice": None}, AUDIO, ("word audio: ELEVENLABS_VOICE_ID", "sentence audio: ELEVENLABS_VOICE_ID")),
    "no-image-url": ({"image_url": None}, ("Image",), ("image: no result URL",)),
    "image-404": ({"image_status": 404}, ("Image",), ("image: HTTP 404",)),
}


@pytest.mark.parametrize("cause", list(MISSING))
def test_c38_missing_medium(cause):
    setup, empty, reasons = MISSING[cause]
    item = entry(image_url=None) if "image_url" in setup else entry()
    with servers() as (anki, web):
        web.tts_status = setup.get("tts_status", 200)
        if "image_status" in setup:
            web.images["/img/scene.png"] = (setup["image_status"], "text/plain", b"gone")
        out = ok(add([item], anki, web, key=setup.get("key", KEY), voice=setup.get("voice", VOICE)))
    [note] = anki.added()
    for name in MEDIA_FIELDS:
        assert (note["fields"].get(name, "") == "") == (name in empty), (name, note["fields"])
    assert note["tags"] == ["vocab", INCOMPLETE]
    assert anki.actions().count("sync") == 1
    line = out.splitlines()[0]
    assert line.startswith("incomplete "), line
    for reason in reasons:
        assert reason in line, line


@pytest.mark.parametrize("raised", [TimeoutError("timed out"), urllib.error.URLError(TimeoutError("timed out"))], ids=["read", "connect"])
def test_c38_tts_timeout(monkeypatch, capsys, raised):
    anki = MockAnki()
    out = run_in_process(monkeypatch, capsys, Wire(anki, tts_raises=raised), [entry(image_url=IMAGE_URL)])
    [note] = anki.added()
    assert note["fields"].get("WordAudio", "") == "" and note["fields"].get("SentenceAudio", "") == ""
    assert note["fields"]["Image"]
    assert note["tags"] == ["vocab", INCOMPLETE]
    line = out.splitlines()[0]
    assert line.startswith("incomplete "), line
    assert "word audio: timed out" in line and "sentence audio: timed out" in line, line


@pytest.mark.parametrize(("unset", "variable"), [("key", "ELEVENLABS_API_KEY"), ("voice", "ELEVENLABS_VOICE_ID")])
def test_c39_unset_variable_line(unset, variable):
    entries = [entry(), entry("dwell", "verb", "to keep thinking about something", "remoer", "She dwelt on it.", "dwelt")]
    with servers() as (anki, web):
        out = ok(add(entries, anki, web, **{unset: None}))
    assert web.tts == []
    assert len(anki.added()) == 2
    hints = [line for line in out.splitlines() if variable in line and "/anki-english-vocab --repair" in line]
    assert len(hints) == 1, out
    assert "export" in hints[0]
    [other] = {"ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID"} - {variable}
    assert other not in hints[0]


def test_c40_pending_list():
    with servers() as (anki, web):
        only_word = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), Sentence="She <b>dwelt</b> on it for days", WordAudio="")
        two = anki.seed("draft", DUPLICATE, tags=("vocab", INCOMPLETE), SentenceAudio="", Image="")
        every = anki.seed("give up", "to stop trying", tags=("vocab", INCOMPLETE), WordAudio="", SentenceAudio="", Image="")
        anki.seed("reluctant", DEFINITION)
        pending = json.loads(ok(run_vocab("pending", anki=anki, web=web)))
    assert {"query": "tag:vocab::incomplete"} in anki.params("findNotes")
    by_id = {item["note_id"]: item for item in pending}
    assert set(by_id) == {only_word, two, every}
    assert len(pending) == 3
    for item in pending:
        assert {"note_id", "word", "definition", "sentence", "missing"} <= set(item)
        assert len(item["missing"]) == len(set(item["missing"]))
    assert by_id[only_word]["word"] == "dwell"
    assert by_id[only_word]["definition"] == "to keep thinking about something"
    assert by_id[only_word]["sentence"] == "She dwelt on it for days"
    assert set(by_id[only_word]["missing"]) == {"word_audio"}
    assert set(by_id[two]["missing"]) == {"sentence_audio", "image"}
    assert set(by_id[every]["missing"]) == {"word_audio", "sentence_audio", "image"}


def test_c41_repair_writes_only_empty_fields():
    with servers() as (anki, web):
        first = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), Sentence="She <b>dwelt</b> on it for days", WordAudio="[sound:kept word.mp3]", SentenceAudio="", Image="")
        second = anki.seed("reluctant", DEFINITION, tags=("vocab", INCOMPLETE), WordAudio="")
        before = dict(anki.notes[second]["fields"])
        ok(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": [{"note_id": first, "url": web.url + "/img/scene.png"}]})))
    updates = {p["note"]["id"]: p["note"]["fields"] for p in anki.params("updateNoteFields")}
    assert len(anki.params("updateNoteFields")) == 2
    assert set(updates[first]) == {"SentenceAudio", "Image"}
    assert set(updates[second]) == {"WordAudio"}
    assert anki.notes[first]["fields"]["WordAudio"] == "[sound:kept word.mp3]"
    for name in FIELDS:
        if name != "WordAudio":
            assert anki.notes[second]["fields"][name] == before[name], name
    assert sorted(web.texts()) == sorted(["She dwelt on it for days", "reluctant"])
    assert web.gets == ["/img/scene.png"]
    [image] = anki.stored("image")
    assert updates[first]["Image"] == f'<img src="stored-{image["filename"]}">'
    assert re.fullmatch(r"\[sound:stored-.+\.mp3\]", updates[first]["SentenceAudio"])
    assert re.fullmatch(r"\[sound:stored-.+\.mp3\]", updates[second]["WordAudio"])


def test_c41_repair_image_follows_its_note_id():
    with servers() as (anki, web):
        web.images["/img/other.jpg"] = (200, "image/jpeg", JPEG)
        first = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), Image="")
        second = anki.seed("thrive", "to grow strong and healthy", tags=("vocab", INCOMPLETE), Image="")
        images = [{"note_id": second, "url": web.url + "/img/other.jpg"}, {"note_id": first, "url": web.url + "/img/scene.png"}]
        ok(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": images})))

    def shown(note_id: int) -> bytes:
        return anki.media[re.fullmatch(r'<img src="(.+)">', anki.notes[note_id]["fields"]["Image"]).group(1)]

    assert shown(first) == PNG
    assert shown(second) == JPEG


def test_c42_repair_image_instruction():
    repair = section(skill_text(), "### Repair")
    has_all(repair, "for every note whose `missing` holds `image`, generate the image with the same call as step 4, its scene taken from the `sentence` that `pending` printed")
    assert "mcp__higgsfield__generate_image" in section(skill_text(), "### Step 4")


def test_c43_repair_tags_and_total():
    with servers() as (anki, web):
        filled = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), SentenceAudio="")
        by_hand = anki.seed("draft", DUPLICATE, tags=("vocab", INCOMPLETE))
        stuck = anki.seed("give up", "to stop trying", tags=("vocab", INCOMPLETE), SentenceAudio="", Image="")
        out = ok(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": [{"note_id": stuck, "error": "generation refused"}]})))
    untagged = set()
    for params in anki.params("removeTags"):
        assert params["tags"] == INCOMPLETE
        untagged |= set(params["notes"])
    assert untagged == {filled, by_hand}
    assert [p["note"]["id"] for p in anki.params("updateNoteFields")] == [filled, stuck]
    assert set(anki.params("updateNoteFields")[1]["note"]["fields"]) == {"SentenceAudio"}
    assert INCOMPLETE not in anki.notes[filled]["tags"]
    assert INCOMPLETE not in anki.notes[by_hand]["tags"]
    assert INCOMPLETE in anki.notes[stuck]["tags"]
    assert out.splitlines()[-1] == "repaired 2 · still incomplete 1"


def test_c44_nothing_to_repair():
    with servers() as (anki, web):
        anki.seed("reluctant", DEFINITION)
        assert ok(run_vocab("pending", anki=anki, web=web)).strip() == "nothing to repair"
        assert ok(run_vocab("repair", anki=anki, web=web)).strip() == "nothing to repair"
    assert web.tts == [] and web.gets == []
    assert "updateNoteFields" not in anki.actions()
    has_all(section(skill_text(), "### Repair"), "when it prints `nothing to repair`, show that line and stop without calling `mcp__higgsfield__generate_image`")


# --- S6: one AnkiConnect client for both skills -------------------------------------------


def code_strings(path: Path) -> list[str]:
    """Every string constant of a file except its docstrings."""
    tree = ast.parse(path.read_text("utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            head = node.body[0]
            if isinstance(head, ast.Expr) and isinstance(head.value, ast.Constant) and isinstance(head.value.value, str):
                docstrings.add(id(head.value))
    return [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings]


def imported_modules(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            names |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_c45_one_client():
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", "shared/ankiconnect.py"], cwd=REPO, capture_output=True, text=True)
    assert tracked.returncode == 0, tracked.stderr
    scripts = sorted([*(REPO / "skills").rglob("*.py"), *(REPO / "shared").rglob("*.py")])
    assert VOCAB in scripts and ANKI_CARDS in scripts
    holders = {p.relative_to(REPO).as_posix() for p in scripts if any("ANKICONNECT_URL" in s or "127.0.0.1:8765" in s for s in code_strings(p))}
    assert holders == {"shared/ankiconnect.py"}
    assert "urllib" not in imported_modules(ANKI_CARDS)
    assert "ankiconnect" in imported_modules(ANKI_CARDS)
    assert "ankiconnect" in imported_modules(VOCAB)
    with servers() as (anki, web):
        ok(add([entry()], anki, web, env=base_env(ANKICONNECT_API_KEY="proof-anki-key")))
    assert anki.requests
    assert [r["action"] for r in anki.requests if r.get("key") != "proof-anki-key"] == []


def test_c46_installed_scripts_run(tmp_path):
    dest = tmp_path / "claude-skills"
    dest.mkdir()
    env = base_env(CLAUDE_SKILLS_DIR=str(dest), HOME=str(tmp_path))
    installed = subprocess.run(["bash", str(INSTALL)], capture_output=True, text=True, env=env)
    assert installed.returncode == 0, installed.stdout + installed.stderr
    assert (dest / "anki-english-vocab").is_symlink() and (dest / "anki-cards").is_symlink()
    models = subprocess.run([sys.executable, str(dest / "anki-cards" / "scripts" / "anki.py"), "models"], capture_output=True, text=True, env=base_env())
    assert models.returncode == 0, models.stderr
    usage = subprocess.run([sys.executable, str(dest / "anki-english-vocab" / "scripts" / "vocab.py"), "--help"], capture_output=True, text=True, env=base_env())
    assert usage.returncode == 0, usage.stderr


# --- S7: spike and skill files --------------------------------------------------------------


def real_anki(action: str, **params):
    body = json.dumps({"action": action, "version": 6, "params": params}).encode("utf-8")
    request = urllib.request.Request(REAL_ANKI, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=15) as response:
        payload = json.loads(response.read())
    assert payload["error"] is None, payload["error"]
    return payload["result"]


IMAGE_HEADERS = {".png": b"\x89PNG", ".jpg": b"\xff\xd8\xff", ".jpeg": b"\xff\xd8\xff", ".webp": b"RIFF", ".gif": b"GIF8"}


@anki_live
def test_c49_live_note():
    complete = real_anki("findNotes", query='"note:Learn Vocab" tag:vocab -tag:vocab::incomplete')
    assert complete, "no complete Learn Vocab note in the real collection; run the skill once first"
    [info] = real_anki("notesInfo", notes=[max(complete)])
    fields = {name: value["value"] for name, value in info["fields"].items()}
    assert "vocab" in info["tags"] and INCOMPLETE not in info["tags"]
    names = {}
    for name, pattern in (("WordAudio", r"\[sound:(.+)\]"), ("SentenceAudio", r"\[sound:(.+)\]"), ("Image", r'<img src="(.+)">')):
        match = re.fullmatch(pattern, fields[name])
        assert match, (name, fields[name])
        names[name] = match.group(1)
    assert len(set(names.values())) == 3
    for name, filename in names.items():
        stored = real_anki("retrieveMediaFile", filename=filename)
        assert stored, (name, filename)
        data = base64.b64decode(stored)
        if name == "Image":
            assert data.startswith(IMAGE_HEADERS[Path(filename).suffix.lower()]), (filename, data[:12])
        else:
            assert data.startswith(b"ID3") or (data[0] == 0xFF and data[1] & 0xE0 == 0xE0), (filename, data[:12])


def test_c50_readme_records_the_image():
    lines = [line for line in README.read_text("utf-8").splitlines() if "`image/png`" in line]
    assert lines, "the README does not name the content type observed"
    assert any("998,240 bytes" in line for line in lines), lines


def test_c51_skill_frontmatter():
    data, raw, _ = skill_frontmatter()
    assert data["name"] == "anki-english-vocab"
    assert isinstance(data["argument-hint"], str) and data["argument-hint"].strip()
    assert "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)" in data["allowed-tools"]
    assert "mcp__higgsfield__generate_image" in data["allowed-tools"]
    assert data["license"] == "MIT"
    assert data["metadata"]["author"] == "Carlos Eduardo Ribeiro"
    assert data["metadata"]["version"] == "1.0.0"
    description_lines = [line for line in raw.splitlines() if line.startswith("description:")]
    assert len(description_lines) == 1
    assert data["description"] == description_lines[0][len("description:") :].strip()
    assert len(data["description"]) <= 1024


def test_c59_image_url_comes_from_the_finished_job():
    data, _, _ = skill_frontmatter()
    assert "mcp__higgsfield__jobs_wait" in data["allowed-tools"]
    has_all(
        section(skill_text(), "### Step 4"),
        'each call answers at once with a job, not with the image: `results[0].id` and `status: "pending"`',
        "after the last call, wait for all of them together with `mcp__higgsfield__jobs_wait`",
        "and call it again while `all_terminal` is `false`",
        "the `result_url` of a `completed` job is that entry's `image_url`",
    )
    has_all(section(skill_text(), "### Repair"), "and wait for the jobs the same way")


def test_c52_validate_skill():
    _, _, body = skill_frontmatter()
    assert len(body) <= 500
    assert VALIDATE_SKILL.is_file(), VALIDATE_SKILL
    proc = subprocess.run([sys.executable, str(VALIDATE_SKILL), str(SKILL)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_c53_note_types_reference():
    text = NOTE_TYPES.read_text("utf-8")
    block = re.search(r"```json\n(.*?)\n```", text[text.index("## `createModel` payload") :], re.S)
    assert block, "no json block under the createModel payload heading"
    reference = json.loads(block.group(1))
    assert reference == model_payload()
    with MockAnki(models=()) as anki:
        ok(run_vocab("ensure-model", anki=anki))
    assert anki.params("createModel") == [reference]
    assert isinstance(reference["css"], str) and reference["css"].strip()
    [card] = reference["cardTemplates"]
    assert "{{Word}}" in card["Front"] and "{{Definition}}" in card["Back"]


def test_c54_drafting_rules():
    has_all(
        RULES.read_text("utf-8"),
        "`word` is the dictionary form",
        "when `found` is an inflected form, write `form_note` as",
        "`definition` is one line of plain English",
        "`translation` is the PT-BR equivalent of that sense",
        "never rewrite the user's sentence. send it character for character",
        "write one English sentence of 8 to 16 words that contains the headword or one of its inflections",
        "list two to four senses, the most frequent first, each as part of speech plus a one-line definition",
        "end the prompt with the style suffix, unchanged: `flat illustration, solid colours, simple background, no text in the image.`",
    )


def test_c55_readme():
    text = README.read_text("utf-8")
    has_all(section(text, "## Prerequisites"), "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "Higgsfield MCP")
    assert any(line.startswith("| `/anki-english-vocab") for line in section(text, "## Commands").splitlines())
    has_all(text, "install with `install.sh`, not by copying a skill folder: `anki-cards` and `anki-english-vocab` reach `shared/ankiconnect.py` through the symlink")


# --- extra tests beyond the checks -----------------------------------------------------


def test_failure_does_not_stop_the_run():
    with servers() as (anki, web):
        anki.seed("draft", DUPLICATE)
        out = ok(add([entry("draft", "noun", DUPLICATE, "rascunho", "The first draft was rough.", "draft"), entry()], anki, web))
    lines = out.splitlines()
    assert [line.split()[0] for line in lines[:2]] == ["failed", "added"]
    assert "duplicate" in lines[0]
    assert [note["fields"]["Word"] for note in anki.added()] == ["draft", "reluctant"]
    assert len(anki.notes) == 2


def test_no_sync_when_nothing_was_written():
    with servers() as (anki, web):
        ok(add([skipped()], anki, web))
    assert "sync" not in anki.actions()


def test_lookup_several_headwords():
    with servers() as (anki, web):
        draft = anki.seed("draft", DUPLICATE)
        give_up = anki.seed("give up", "to stop trying", pos="phrasal verb")
        anki.seed("reluctant", DEFINITION)
        found = json.loads(ok(run_vocab("lookup", "draft", "Give Up", "dwell", anki=anki, web=web)))
    assert {item["note_id"] for item in found} == {draft, give_up}


def test_image_error_is_the_reason():
    with servers() as (anki, web):
        out = ok(add([entry(image_url=None, image_error="job failed:\ncontent policy")], anki, web))
    lines = out.splitlines()
    assert "image: job failed: content policy" in lines[0]
    assert len(lines) == 3, out


def test_wrong_types_refused():
    with servers() as (anki, web):
        line = refused(run_vocab("add", anki=anki, web=web, stdin=json.dumps({"entries": [entry(image_url=None), entry("dwell", found=True, image_url=None)]})))
        refused(run_vocab("add", anki=anki, web=web, stdin=json.dumps({"entries": [entry(image_url=7)]})))
        anki.seed("thrive", "to grow strong", tags=("vocab", INCOMPLETE), Image="")
        refused(run_vocab("repair", anki=anki, web=web, stdin=json.dumps({"images": 5})))
    assert "dwell" in line and "found" in line, line
    assert web.tts == [] and web.gets == []
    assert "addNote" not in anki.actions() and "updateNoteFields" not in anki.actions()


def test_note_deleted_between_two_requests_is_ignored():
    with servers() as (anki, web):
        kept = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), WordAudio="")
        anki.ghosts.append(kept + 500)
        found = json.loads(ok(run_vocab("lookup", "dwell", anki=anki, web=web)))
        pending = json.loads(ok(run_vocab("pending", anki=anki, web=web)))
    assert [item["note_id"] for item in found] == [kept]
    assert [item["note_id"] for item in pending] == [kept]


def test_add_with_anki_down():
    with MockWeb() as web:
        proc = run_vocab("add", web=web, stdin=json.dumps({"entries": [entry(image_url=None)]}))
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert len(proc.stderr.splitlines()) == 1
    assert web.tts == []


def test_repair_without_the_key():
    with servers() as (anki, web):
        stuck = anki.seed("dwell", "to keep thinking about something", tags=("vocab", INCOMPLETE), WordAudio="", SentenceAudio="")
        out = ok(run_vocab("repair", anki=anki, web=web, key=None))
    assert web.tts == []
    assert "updateNoteFields" not in anki.actions()
    assert INCOMPLETE in anki.notes[stuck]["tags"]
    assert out.splitlines()[-1] == "repaired 0 · still incomplete 1"
    assert any("ELEVENLABS_API_KEY" in line and "export" in line for line in out.splitlines())


if __name__ == "__main__":
    markers = "markers=anki: reads the real AnkiConnect on 127.0.0.1:8765"
    options = ["-v", "-p", "no:cacheprovider", "-o", markers]
    sys.exit(pytest.main([*options, __file__, *sys.argv[1:]]))
