#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "pyyaml", "playwright"]
# ///
"""Proofs for .checks/anki-cards.md, one test per check.

    uv run --script tests/test_anki_cards.py                  # every proof
    uv run --script tests/test_anki_cards.py -k test_c13      # one proof
    uv run --script tests/test_anki_cards.py -m "not anki"    # leave the real Anki alone

Tests marked `browser` drive the system Google Chrome headless through Playwright. The test
marked `anki` talks to the real AnkiConnect on 127.0.0.1:8765, opens Anki through
`anki.py ensure-running` when it is closed, adds one untagged note to a deck `learn-flow-test`
it creates, and deletes both again. Every other AnkiConnect call goes to a mock on ANKICONNECT_URL.
"""

from __future__ import annotations

import filecmp
import importlib.util
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "anki-cards"
SCRIPTS = SKILL / "scripts"
PREPARE = SCRIPTS / "prepare.py"
BUILD = SCRIPTS / "build_approval.py"
ANKI = SCRIPTS / "anki.py"
SERVE = SCRIPTS / "serve_and_wait.py"
QUIZ_SERVE = REPO / "skills" / "quiz-me" / "scripts" / "serve_and_wait.py"
SKILL_MD = SKILL / "SKILL.md"
QUIZ_ME_SKILL = REPO / "skills" / "quiz-me" / "SKILL.md"
CARD_RULES = SKILL / "references" / "card-rules.md"
NOTE_TYPES = SKILL / "references" / "note-types.md"
README = REPO / "README.md"
VALIDATE_SKILL = Path.home() / ".claude" / "skills" / "skill-architect" / "scripts" / "validate_skill.py"

SLUG = "llm-intro"
VIDEO = "https://youtu.be/zjkBMFhNj_g"
TAGS = ["learn-flow", f"src::{SLUG}"]
REAL_ANKI = "http://127.0.0.1:8765"
ISO_WITH_OFFSET = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)$")
REPORT_LINE = re.compile(r"^added \d+ · skipped \d+ \(already in Anki\) · rejected \d+ \(duplicate in deck\) · failed \d+$")

browser = pytest.mark.browser
anki_live = pytest.mark.anki

QUESTIONS = [
    {
        "id": "q1",
        "type": "mcq",
        "prompt": "In Karpathy's description, how many files make up a large language model?",
        "options": ["1", "2", "3", "4"],
        "answer": "2",
        "explanation": "The parameters file and the run file.",
        "source_ref": {"label": "00:58", "url": f"{VIDEO}?t=58"},
    },
    {
        "id": "q2",
        "type": "free",
        "prompt": "Name the training stages of an assistant model, in order.",
        "answer": "pretraining, fine-tuning, RLHF",
        "accept": ["pretraining then finetuning then RLHF"],
        "hint": "The first one is the expensive one.",
        "explanation": "Pretraining builds the base model; fine-tuning and RLHF make the assistant.",
        "source_ref": {"label": "12:34", "url": f"{VIDEO}?t=754"},
    },
    {
        "id": "q3",
        "type": "mcq",
        "prompt": "How many GPUs trained Llama 2 70B?",
        "options": ["600", "6,000", "60,000", "600,000"],
        "answer": "6,000",
        "explanation": "About 6,000 GPUs for 12 days.",
        "source_ref": {"label": "07:12", "url": f"{VIDEO}?t=432"},
    },
    {
        "id": "q4",
        "type": "free",
        "prompt": "What does the run file of an LLM contain?",
        "answer": "The code that runs the parameters",
        "accept": ["the inference code"],
        "hint": "About 500 lines of C.",
        "explanation": "The run file is the code that runs the neural network.",
        "source_ref": {"label": "§ Intro"},
    },
    {
        "id": "q5",
        "type": "mcq",
        "prompt": "What is jailbreaking?",
        "options": ["A", "B", "C", "D"],
        "answer": "B",
        "explanation": "Getting around the safety training.",
        "source_ref": {"label": "45:00", "url": f"{VIDEO}?t=2700"},
    },
]
BY_ID = {q["id"]: q for q in QUESTIONS}
DEFAULT_FLAGS = {"q1": "keep", "q2": "keep", "q3": "drop", "q4": "keep", "q5": "drop"}


# --- helpers ---------------------------------------------------------------


def expected_source(qid: str) -> str:
    ref = BY_ID[qid]["source_ref"]
    return f"{ref['label']} — {ref.get('url') or VIDEO}"


def card(cid: str, qid: str, ctype: str = "basic", **fields) -> dict:
    front = f"Front of {cid}: what about {qid}?" if ctype == "basic" else f"Stages of {cid}: {{{{c1::pretraining}}}}, {{{{c2::fine-tuning}}}}"
    data = {
        "id": cid,
        "question_id": qid,
        "type": ctype,
        "front": front,
        "back": f"Back of {cid}.",
        "source": expected_source(qid),
        "tags": list(TAGS),
    }
    data.update(fields)
    return data


def valid_draft(deck: str = "Learn") -> dict:
    return {
        "slug": SLUG,
        "deck": deck,
        "cards": [card("c1", "q1"), card("c2", "q2", "cloze"), card("c3", "q2"), card("c4", "q4")],
    }


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text("utf-8"))


def make_study(root: Path, *, flags: dict | None = None, cards: dict | None = None, draft: dict | None = None, deck: str = "Learn", meta_lang: str = "en", q_lang: str = "en", results: bool = True) -> Path:
    folder = root / SLUG
    folder.mkdir(parents=True)
    write_json(
        folder / "meta.json",
        {
            "slug": SLUG,
            "source_type": "youtube",
            "source": VIDEO,
            "title": "Intro to Large Language Models",
            "lang": meta_lang,
            "fetched_at": "2026-09-16T14:02:00-03:00",
            "words": 9800,
            "duration_s": 3599,
            "outline": [{"id": "s1", "title": "Intro", "anchor": "00:00"}],
            "anki": {"deck": deck},
        },
    )
    write_json(folder / "questions.json", {"slug": SLUG, "generated_at": "2026-09-16T14:05:00-03:00", "scope": "all", "lang": q_lang, "questions": QUESTIONS})
    flags = flags or DEFAULT_FLAGS
    if results:
        answers = [
            {
                "id": q["id"],
                "user_answer": None if flags[q["id"]] == "keep" else q["answer"],
                "skipped": flags[q["id"]] == "keep",
                "guessed": False,
                "hint_used": False,
                "correct": flags[q["id"]] == "drop",
                "grader_note": "graded" if q["type"] == "free" else None,
                "flag": flags[q["id"]],
            }
            for q in QUESTIONS
        ]
        write_json(folder / "results.json", {"slug": SLUG, "submitted_at": "2026-09-16T14:30:00-03:00", "answers": answers})
    if cards is not None:
        write_json(folder / "cards.json", cards)
    if draft is not None:
        write_json(folder / "cards.draft.json", draft)
    return folder


def base_env(**overrides: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("STUDY_DIR", "ANKICONNECT_URL", "ANKICONNECT_API_KEY")}
    env.update({k: v for k, v in overrides.items() if v is not None})
    return env


def run(script: Path, *args: str, env: dict | None = None, timeout: float = 60) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, env=env or base_env(), timeout=timeout)


def run_prepare(root: Path, *args: str) -> subprocess.CompletedProcess:
    return run(PREPARE, *args, env=base_env(STUDY_DIR=str(root)))


def run_build(folder: Path, decks: list[str]) -> subprocess.CompletedProcess:
    return run(BUILD, str(folder), "--decks", json.dumps(decks))


def run_anki(*args: str, url: str, key: str | None = None, env: dict | None = None, timeout: float = 60) -> subprocess.CompletedProcess:
    env = dict(env or base_env())
    env["ANKICONNECT_URL"] = url
    if key is not None:
        env["ANKICONNECT_API_KEY"] = key
    return run(ANKI, *args, env=env, timeout=timeout)


def ok(proc: subprocess.CompletedProcess) -> str:
    assert proc.returncode == 0, (proc.returncode, proc.stdout, proc.stderr)
    return proc.stdout


def refused(proc: subprocess.CompletedProcess, code: int = 1) -> str:
    """The single stderr line of a run that must fail with `code` and print nothing on stdout."""
    assert proc.returncode == code, (proc.returncode, proc.stdout, proc.stderr)
    assert proc.stdout == "", proc.stdout
    lines = proc.stderr.splitlines()
    assert len(lines) == 1, proc.stderr
    return lines[0]


def skill_section(path: Path, heading: str) -> str:
    text = path.read_text("utf-8")
    start = text.index(heading)
    end = text.find("\n### ", start + 1)
    return text[start : end if end != -1 else None]


def skill_frontmatter() -> tuple[dict, str, list[str]]:
    text = SKILL_MD.read_text("utf-8")
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    raw = text[4:end]
    return yaml.safe_load(raw), raw, text[end + 5 :].splitlines()


def note_type_payloads() -> list[dict]:
    text = NOTE_TYPES.read_text("utf-8")
    section = text[text.index("## `createModel` payloads") :]
    block = re.search(r"```json\n(.*?)\n```", section, re.S)
    assert block, "no json block under the createModel payloads heading"
    return json.loads(block.group(1))


def load_anki():
    spec = importlib.util.spec_from_file_location("anki_cards_anki", ANKI)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def fake_open_bin(tmp_path: Path) -> tuple[dict, Path]:
    """An `open` on PATH that records its arguments instead of launching anything."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    log = tmp_path / "open.log"
    script = bin_dir / "open"
    script.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n', encoding="utf-8")
    script.chmod(0o755)
    return base_env(PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}"), log


def dead_url() -> str:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    return f"http://127.0.0.1:{port}"


# --- mock AnkiConnect ---------------------------------------------------------


class MockAnki:
    """AnkiConnect v6 on a free loopback port; records every request body."""

    def __init__(self, models=(), decks=("Default",)):
        self.models = set(models)
        self.decks = list(decks)
        self.requests: list[dict] = []
        self.errors: dict[str, str] = {}
        self.can_add = None
        self.add_ids = None
        self.next_id = 1726500000001
        self.version = 6
        self.permission = {"permission": "granted", "requireApikey": False, "version": 6}

    def answer(self, body: dict) -> dict:
        self.requests.append(body)
        action = body.get("action")
        params = body.get("params") or {}
        if action in self.errors:
            return {"result": None, "error": self.errors[action]}
        if action == "version":
            result = self.version
        elif action == "requestPermission":
            result = self.permission
        elif action == "deckNames":
            result = list(self.decks)
        elif action == "createDeck":
            if params["deck"] not in self.decks:
                self.decks.append(params["deck"])
            result = 1
        elif action == "modelNames":
            result = sorted(self.models)
        elif action == "createModel":
            self.models.add(params["modelName"])
            result = {"id": 1, "name": params["modelName"]}
        elif action == "canAddNotes":
            result = self.can_add(params["notes"]) if self.can_add else [True] * len(params["notes"])
        elif action == "addNotes":
            if self.add_ids:
                result = self.add_ids(params["notes"])
            else:
                result = list(range(self.next_id, self.next_id + len(params["notes"])))
        elif action == "sync":
            result = None
        else:
            return {"result": None, "error": f"unsupported action {action}"}
        return {"result": result, "error": None}

    def actions(self) -> list[str]:
        return [r.get("action") for r in self.requests]

    def params(self, action: str) -> list[dict]:
        return [r.get("params") for r in self.requests if r.get("action") == action]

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
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        self.server.shutdown()
        self.server.server_close()


# --- approval page ----------------------------------------------------------


PAGE_CARDS = {
    "slug": SLUG,
    "deck": "Learn",
    "cards": [dict(card("c1", "q1"), approved=True, note_id=1726400000000, added_at="2026-09-15T10:00:00-03:00")],
}


def page_draft() -> dict:
    return {"slug": SLUG, "deck": "Learn", "cards": [card("c2", "q2", "cloze"), card("c3", "q2"), card("c4", "q4")]}


def page_study(root: Path, decks: list[str], draft: dict | None = None) -> Path:
    folder = make_study(root, cards=PAGE_CARDS, draft=draft or page_draft())
    ok(run_build(folder, decks))
    return folder


@contextmanager
def serving(folder: Path, timeout: int = 60):
    log = open(folder.parent / "server.log", "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(SERVE), "--dir", str(folder), "--page", "approve.html", "--post", "/approve", "--out", "cards.json", "--timeout", str(timeout), "--no-browser"],
        stdout=subprocess.PIPE,
        stderr=log,
        text=True,
    )
    try:
        url = proc.stdout.readline().strip()
        assert url.startswith("http://127.0.0.1:"), url
        yield SimpleNamespace(proc=proc, url=url, base=url.rsplit("/", 1)[0] + "/")
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
        log.close()


def rows(page):
    return page.locator(".row")


def post_json(url: str, body) -> tuple[int, dict]:
    request = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


@pytest.fixture(scope="session")
def chrome():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(channel="chrome", headless=True)
        yield instance
        instance.close()


def approval_flow(chrome, root: Path, *, typed: str | None = None, select: str | None = None, edits: dict | None = None, drop: tuple[str, ...] = ()):
    folder = page_study(root, ["Default", "Learn::ML"])
    before = read_json(folder / "cards.json")
    draft = page_draft()
    ids = [c["id"] for c in draft["cards"]]
    with serving(folder) as server:
        context = chrome.new_context()
        page = context.new_page()
        seen: list[str] = []
        page.on("request", lambda request: seen.append(request.url))
        page.goto(server.url)
        for cid, changes in (edits or {}).items():
            row = rows(page).nth(ids.index(cid))
            for field, value in changes.items():
                target = row.locator("textarea").nth(0 if field == "front" else 1) if field in ("front", "back") else row.locator("input[type=text]")
                target.fill(value)
        for cid in drop:
            rows(page).nth(ids.index(cid)).locator("input[type=checkbox]").uncheck()
        if select is not None:
            page.locator("select").select_option(select)
        if typed is not None:
            page.locator("#new-deck").fill(typed)
        with page.expect_response(lambda response: response.request.method == "POST") as info:
            page.locator("button").click()
        response = info.value
        exit_code = server.proc.wait(timeout=15)
        result = SimpleNamespace(
            body=response.request.post_data_json,
            status=response.status,
            exit_code=exit_code,
            before=before,
            after=read_json(folder / "cards.json"),
            requests=seen,
            base=server.base,
            html=(folder / "approve.html").read_text("utf-8"),
            draft=draft,
        )
        context.close()
    return result


EDITED_FRONT = "Edited: the stages are {{c1::pretraining}} then {{c2::fine-tuning}}"
EDITED_BACK = "Edited back of c3."
EDITED_SOURCE = "12:35 — https://youtu.be/zjkBMFhNj_g?t=755"
CARD_KEYS = {"id", "question_id", "type", "front", "back", "source", "tags"}


@pytest.fixture(scope="module")
def typed_flow(chrome, tmp_path_factory):
    return approval_flow(
        chrome,
        tmp_path_factory.mktemp("typed"),
        typed="Learn::Typed",
        edits={"c2": {"front": EDITED_FRONT, "source": EDITED_SOURCE}, "c3": {"back": EDITED_BACK}},
        drop=("c4",),
    )


@pytest.fixture(scope="module")
def dropdown_flow(chrome, tmp_path_factory):
    return approval_flow(chrome, tmp_path_factory.mktemp("dropdown"), select="Default")


# --- S1: draft from the triage ------------------------------------------------


def test_c01_prepare_lists_keep_answers(tmp_path):
    make_study(tmp_path, deck="Learn::ML")
    out = json.loads(ok(run_prepare(tmp_path, SLUG)))
    assert out["mode"] == "draft"
    assert out["deck"] == "Learn::ML"
    assert [entry["question_id"] for entry in out["keep"]] == ["q1", "q2", "q4"]


def test_c02_source_line(tmp_path):
    make_study(tmp_path)
    out = json.loads(ok(run_prepare(tmp_path, SLUG)))
    sources = {entry["question_id"]: entry["source"] for entry in out["keep"]}
    assert sources["q1"] == f"00:58 — {VIDEO}?t=58"
    assert sources["q2"] == f"12:34 — {VIDEO}?t=754"
    assert sources["q4"] == f"§ Intro — {VIDEO}"


def test_c03_valid_draft_accepted(tmp_path):
    folder = make_study(tmp_path, draft=valid_draft())
    out = ok(run_build(folder, ["Default", "Learn"]))
    assert out.strip() == str(folder / "approve.html")
    assert (folder / "approve.html").is_file()


def _wrong_slug(folder, draft):
    draft["slug"] = "other-slug"


def _wrong_deck(folder, draft):
    draft["deck"] = "Default"


def _bad_id(folder, draft):
    draft["cards"][0]["id"] = "card1"


def _id_in_cards_json(folder, draft):
    write_json(folder / "cards.json", {"slug": SLUG, "deck": "Learn", "cards": [dict(card("c9", "q5"), approved=True, note_id=5)]})
    draft["cards"][0]["id"] = "c9"


def _keep_without_card(folder, draft):
    draft["cards"] = [c for c in draft["cards"] if c["question_id"] != "q4"]


def _card_for_drop(folder, draft):
    draft["cards"].insert(3, card("c5", "q3"))


def _bad_type(folder, draft):
    draft["cards"][0]["type"] = "reversed"


def _other_source(folder, draft):
    draft["cards"][0]["source"] = "00:58 — https://example.org"


def _other_tags(folder, draft):
    draft["cards"][0]["tags"] = ["learn-flow"]


def _approved(folder, draft):
    draft["cards"][0]["approved"] = True


def _note_id(folder, draft):
    draft["cards"][0]["note_id"] = None


def _added_at(folder, draft):
    draft["cards"][0]["added_at"] = "2026-09-16T14:40:00-03:00"


CONTRACT_BREAKS = [_wrong_slug, _wrong_deck, _bad_id, _id_in_cards_json, _keep_without_card, _card_for_drop, _bad_type, _other_source, _other_tags, _approved, _note_id, _added_at]


@pytest.mark.parametrize("breaks", CONTRACT_BREAKS, ids=[f.__name__.strip("_") for f in CONTRACT_BREAKS])
def test_c04_contract_breaks_rejected(tmp_path, breaks):
    folder = make_study(tmp_path)
    draft = valid_draft()
    breaks(folder, draft)
    write_json(folder / "cards.draft.json", draft)
    line = refused(run_build(folder, ["Default", "Learn"]))
    assert line.startswith("cards.draft.json invalid:"), line
    assert not (folder / "approve.html").exists()


def test_c05_carded_questions_excluded(tmp_path):
    flags = {"q1": "keep", "q2": "keep", "q3": "keep", "q4": "keep", "q5": "drop"}
    cards = {
        "slug": SLUG,
        "deck": "Learn",
        "cards": [dict(card("c1", "q2"), approved=True, note_id=1726400000000), dict(card("c2", "q3"), approved=True, note_id=None)],
    }
    folder = make_study(tmp_path, flags=flags, cards=cards)
    out = json.loads(ok(run_prepare(tmp_path, SLUG)))
    assert out["excluded"] == ["q2"]
    assert [entry["question_id"] for entry in out["keep"]] == ["q1", "q3", "q4"]

    draft = {"slug": SLUG, "deck": "Learn", "cards": [card("c3", "q1"), card("c4", "q2"), card("c5", "q3"), card("c6", "q4")]}
    write_json(folder / "cards.draft.json", draft)
    line = refused(run_build(folder, []))
    assert "q2" in line, line
    assert not (folder / "approve.html").exists()


def _cloze_without_marker(draft):
    draft["cards"][1]["front"] = "The stages are pretraining and fine-tuning."


def _cloze_empty_back(draft):
    draft["cards"][1]["back"] = ""


def _empty_source(draft):
    draft["cards"][0]["source"] = ""


def _out_of_order(draft):
    draft["cards"][0], draft["cards"][3] = draft["cards"][3], draft["cards"][0]


CARD_RULE_BREAKS = [_cloze_without_marker, _cloze_empty_back, _empty_source, _out_of_order]


@pytest.mark.parametrize("breaks", CARD_RULE_BREAKS, ids=[f.__name__.strip("_") for f in CARD_RULE_BREAKS])
def test_c06_card_rules_rejected(tmp_path, breaks):
    draft = valid_draft()
    breaks(draft)
    folder = make_study(tmp_path, draft=draft)
    line = refused(run_build(folder, []))
    assert line.startswith("cards.draft.json invalid:"), line
    assert not (folder / "approve.html").exists()


def test_c07_card_language(tmp_path):
    make_study(tmp_path, meta_lang="en", q_lang="pt")
    out = json.loads(ok(run_prepare(tmp_path, SLUG)))
    assert out["lang"] == "pt"
    assert "the language `lang`" in skill_section(SKILL_MD, "### Step 3")
    assert "Every card is written in `questions.json.lang`" in CARD_RULES.read_text("utf-8")


# --- S2: approve in the browser ------------------------------------------------


def test_c08_decks():
    with MockAnki(decks=["Default", "Learn::ML"]) as mock:
        out = ok(run_anki("decks", url=mock.url))
    lines = out.splitlines()
    assert len(lines) == 1, out
    assert json.loads(lines[0]) == ["Default", "Learn::ML"]


@browser
def test_c09_page_self_contained(typed_flow):
    html = typed_flow.html
    assert re.findall(r"""(?:src|href)\s*=\s*["']?\s*(?:https?:)?//""", html, re.I) == []
    assert "@import" not in html
    assert "url(" not in html
    assert typed_flow.requests, "the page made no request at all"
    outside = [url for url in typed_flow.requests if not url.startswith(typed_flow.base)]
    assert outside == []


@browser
@pytest.mark.parametrize(
    "decks, options",
    [
        (["Default", "Learn::ML"], ["Default", "Learn::ML", "Learn"]),
        (["Default", "Learn"], ["Default", "Learn"]),
        ([], ["Learn"]),
    ],
    ids=["deck-missing", "deck-listed", "anki-down"],
)
def test_c10_deck_select(chrome, tmp_path, decks, options):
    folder = page_study(tmp_path, decks)
    with serving(folder) as server:
        page = chrome.new_page()
        page.goto(server.url)
        select = page.locator("select")
        assert select.count() == 1
        assert select.locator("option").all_inner_texts() == options
        assert select.input_value() == "Learn"
        new_deck = page.locator("input#new-deck[type=text]")
        assert new_deck.count() == 1 and new_deck.is_editable()
        page.close()


@browser
def test_c11_card_rows(chrome, tmp_path):
    folder = page_study(tmp_path, ["Default"])
    draft = page_draft()
    with serving(folder) as server:
        page = chrome.new_page()
        page.goto(server.url)
        assert rows(page).count() == len(draft["cards"])
        for index, expected in enumerate(draft["cards"]):
            row = rows(page).nth(index)
            assert row.locator(".badge").inner_text() == expected["type"].upper()
            front, back = row.locator("textarea").nth(0), row.locator("textarea").nth(1)
            source = row.locator("input[type=text]")
            assert front.input_value() == expected["front"] and front.is_editable()
            assert back.input_value() == expected["back"] and back.is_editable()
            assert source.input_value() == expected["source"] and source.is_editable()
            assert row.locator("input[type=checkbox]").is_checked()
        page.close()


@browser
def test_c12_approve_button_live_count(chrome, tmp_path):
    folder = page_study(tmp_path, ["Default"])
    with serving(folder) as server:
        page = chrome.new_page()
        page.goto(server.url)
        buttons = page.locator("button")
        assert buttons.count() == 1
        # text_content is the label; the rendered text is uppercased by the reference UI's button style
        assert buttons.text_content() == "Approve 3 cards"
        boxes = rows(page).locator("input[type=checkbox]")
        boxes.nth(1).uncheck()
        assert buttons.text_content() == "Approve 2 cards"
        boxes.nth(0).uncheck()
        assert buttons.text_content() == "Approve 1 cards"
        boxes.nth(1).check()
        assert buttons.text_content() == "Approve 2 cards"
        page.close()


@browser
def test_c13_post_body(typed_flow):
    body = typed_flow.body
    assert set(body) == {"deck", "cards"}
    assert [c["id"] for c in body["cards"]] == ["c2", "c3"]
    drafted = {c["id"]: c for c in typed_flow.draft["cards"]}
    expected = {"c2": dict(drafted["c2"], front=EDITED_FRONT, source=EDITED_SOURCE), "c3": dict(drafted["c3"], back=EDITED_BACK)}
    for posted in body["cards"]:
        assert set(posted) == CARD_KEYS, posted
        assert posted == expected[posted["id"]], posted["id"]


@browser
def test_c14_posted_deck(typed_flow, dropdown_flow):
    assert typed_flow.body["deck"] == "Learn::Typed"
    assert dropdown_flow.body["deck"] == "Default"
    assert [c["id"] for c in dropdown_flow.body["cards"]] == ["c2", "c3", "c4"]


@browser
def test_c15_server_appends_approved(typed_flow):
    assert typed_flow.status == 200
    assert typed_flow.exit_code == 0
    after = typed_flow.after
    assert after["slug"] == SLUG
    assert after["deck"] == "Learn::Typed"
    existing = typed_flow.before["cards"]
    assert after["cards"][: len(existing)] == existing
    assert after["cards"][len(existing) :] == [dict(c, approved=True) for c in typed_flow.body["cards"]]


def test_c16_second_post_refused(tmp_path):
    folder = make_study(tmp_path, cards=PAGE_CARDS, draft=page_draft())
    ok(run_build(folder, []))
    before = (folder / "cards.json").read_bytes()
    with serving(folder) as server:
        status, answer = post_json(server.base + "approve", {"deck": "Other", "cards": [card("c1", "q1")]})
        assert status == 400, answer
        assert (folder / "cards.json").read_bytes() == before
        assert server.proc.poll() is None, "the server must keep waiting after a refused POST"


@browser
def test_c17_server_closed_message(chrome, tmp_path):
    folder = page_study(tmp_path, ["Default"])
    with serving(folder) as server:
        page = chrome.new_page()
        page.goto(server.url)
        server.proc.terminate()
        server.proc.wait(timeout=10)
        page.locator("button").click()
        page.get_by_text(f"Server closed. Run /anki-cards --resume {SLUG}", exact=True).wait_for(timeout=10000)
        page.close()


def test_c18_shared_server():
    assert filecmp.cmp(SERVE, QUIZ_SERVE, shallow=False)
    assert "serve_and_wait.py --dir <folder> --page approve.html --post /approve --out cards.json --timeout 7200" in SKILL_MD.read_text("utf-8")


def test_c19_resume(tmp_path):
    folder = make_study(tmp_path, draft=valid_draft())
    ok(run_build(folder, []))
    draft_bytes = (folder / "cards.draft.json").read_bytes()
    page_bytes = (folder / "approve.html").read_bytes()
    out = json.loads(ok(run_prepare(tmp_path, "--resume", SLUG)))
    assert out["mode"] == "resume"
    assert (folder / "cards.draft.json").read_bytes() == draft_bytes
    assert (folder / "approve.html").read_bytes() == page_bytes
    assert "`mode: resume`: jump to Step 5." in skill_section(SKILL_MD, "### Step 1")
    step5 = skill_section(SKILL_MD, "### Step 5")
    assert step5.startswith("### Step 5: Serve")
    assert "--page approve.html" in step5


def test_c44_results_written_as_posted(tmp_path):
    folder = make_study(tmp_path)
    (folder / "quiz.html").write_text("<!DOCTYPE html><title>quiz</title>", encoding="utf-8")
    write_json(folder / "results.json", {"slug": SLUG, "submitted_at": "2026-09-01T10:00:00-03:00", "answers": [], "older": True})
    posted = {
        "slug": SLUG,
        "submitted_at": "2026-09-23T10:00:00-03:00",
        "answers": [{"id": q["id"], "user_answer": None, "skipped": True, "correct": False, "flag": "keep"} for q in QUESTIONS],
    }
    proc = subprocess.Popen(
        [sys.executable, str(QUIZ_SERVE), "--dir", str(folder), "--page", "quiz.html", "--post", "/results", "--out", "results.json", "--timeout", "30", "--no-browser"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        base = proc.stdout.readline().strip().rsplit("/", 1)[0]
        status, _ = post_json(base + "/results", posted)
        assert status == 200
        assert proc.wait(timeout=10) == 0
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
    assert read_json(folder / "results.json") == posted


# --- S3: write to Anki ----------------------------------------------------------


def test_c20_ensure_running_up(tmp_path):
    env, log = fake_open_bin(tmp_path)
    with MockAnki() as mock:
        started = time.monotonic()
        ok(run_anki("ensure-running", "--slug", SLUG, url=mock.url, env=env))
        elapsed = time.monotonic() - started
    assert elapsed < 2, elapsed
    assert not log.exists(), log.read_text()


def test_c21_ensure_running_poll_cadence(monkeypatch, capsys):
    anki = load_anki()
    clock = {"now": 0.0}
    sleeps: list[float] = []
    probes: list[float] = []
    launched: list[list[str]] = []

    def sleep(seconds):
        sleeps.append(seconds)
        clock["now"] += seconds

    def alive():
        probes.append(clock["now"])
        return False

    monkeypatch.setattr(anki, "time", SimpleNamespace(monotonic=lambda: clock["now"], sleep=sleep))
    monkeypatch.setattr(anki, "subprocess", SimpleNamespace(run=lambda cmd, **kwargs: launched.append(cmd)))
    monkeypatch.setattr(anki, "platform", SimpleNamespace(system=lambda: "Darwin"))
    monkeypatch.setattr(anki, "alive", alive)
    monkeypatch.setattr(sys, "argv", ["anki.py", "ensure-running", "--slug", SLUG])
    with pytest.raises(SystemExit) as stopped:
        anki.main()
    assert stopped.value.code == 1
    assert launched == [["open", "-a", "Anki"]]
    assert sleeps == [1] * 30
    assert probes == [float(second) for second in range(0, 31)]


def test_c22_ensure_running_down(tmp_path):
    folder = make_study(tmp_path, cards=PAGE_CARDS)
    before = (folder / "cards.json").read_bytes()
    env, log = fake_open_bin(tmp_path)
    proc = run_anki("ensure-running", "--slug", SLUG, "--wait", "2", url=dead_url(), env=env)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert "2055492159" in proc.stdout
    assert "Tools > Add-ons > Get Add-ons..." in proc.stdout
    assert f"/anki-cards --retry {SLUG}" in proc.stdout.splitlines()
    assert log.read_text().split() == ["-a", "Anki"]
    assert (folder / "cards.json").read_bytes() == before


def test_c45_ensure_running_old_version(tmp_path):
    env, log = fake_open_bin(tmp_path)
    with MockAnki() as mock:
        mock.version = 5
        proc = run_anki("ensure-running", "--slug", SLUG, "--wait", "2", url=mock.url, env=env)
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert log.read_text().split() == ["-a", "Anki"]
    assert mock.actions().count("version") >= 2
    assert "2055492159" in proc.stdout
    assert f"/anki-cards --retry {SLUG}" in proc.stdout.splitlines()


def test_c46_ensure_running_key_required(tmp_path):
    env, log = fake_open_bin(tmp_path)
    with MockAnki() as mock:
        mock.errors["version"] = "valid api key must be provided"
        mock.permission = {"permission": "granted", "requireApikey": True, "version": 6}
        started = time.monotonic()
        proc = run_anki("ensure-running", "--slug", SLUG, url=mock.url, env=env)
        elapsed = time.monotonic() - started
    assert proc.returncode == 1, (proc.stdout, proc.stderr)
    assert elapsed < 2, elapsed
    assert not log.exists(), log.read_text()
    assert "ANKICONNECT_API_KEY" in proc.stdout
    assert f"/anki-cards --retry {SLUG}" in proc.stdout


@pytest.mark.parametrize("present", [[], ["Learn Basic"], ["Learn Cloze"]], ids=["none", "basic-only", "cloze-only"])
def test_c23_ensure_models_creates_missing(present):
    reference = {payload["modelName"]: payload for payload in note_type_payloads()}
    missing = [name for name in ("Learn Basic", "Learn Cloze") if name not in present]
    with MockAnki(models=present) as mock:
        ok(run_anki("ensure-models", url=mock.url))
    assert mock.actions() == ["modelNames"] + ["createModel"] * len(missing)
    created = mock.params("createModel")
    assert created == [reference[name] for name in missing]
    for params in created:
        if params["modelName"] == "Learn Basic":
            assert params["inOrderFields"] == ["Front", "Back", "Source"]
            assert [t["Name"] for t in params["cardTemplates"]] == ["Card 1"]
            assert not params.get("isCloze")
        else:
            assert params["modelName"] == "Learn Cloze"
            assert params["isCloze"] is True
            assert params["inOrderFields"] == ["Text", "Extra", "Source"]


def test_c24_ensure_models_never_modifies():
    with MockAnki(models=["Learn Basic", "Learn Cloze", "Basic"]) as mock:
        ok(run_anki("ensure-models", url=mock.url))
    assert mock.actions() == ["modelNames"]


ADD_DECK = "Learn::Typed"
ADD_CARDS = {
    "slug": SLUG,
    "deck": ADD_DECK,
    "cards": [
        dict(card("c1", "q1"), approved=True, note_id=1726400000000, added_at="2026-09-15T10:00:00-03:00"),
        dict(card("c2", "q2"), approved=True),
        dict(card("c3", "q2", "cloze"), approved=True, note_id=None),
        dict(card("c4", "q4", front="Front the deck already holds"), approved=True),
        card("c5", "q5"),
    ],
}
ADDED_ID = 1726500000042


def note_of(c: dict) -> dict:
    model, names = ("Learn Basic", ("Front", "Back", "Source")) if c["type"] == "basic" else ("Learn Cloze", ("Text", "Extra", "Source"))
    return {
        "deckName": ADD_DECK,
        "modelName": model,
        "fields": dict(zip(names, (c["front"], c["back"], c["source"]))),
        "tags": c["tags"],
        "options": {"allowDuplicate": False, "duplicateScope": "deck"},
    }


def first_field(note: dict) -> str:
    return next(iter(note["fields"].values()))


@pytest.fixture(scope="module")
def add_run(tmp_path_factory):
    folder = make_study(tmp_path_factory.mktemp("add"), cards=ADD_CARDS)
    meta_before = read_json(folder / "meta.json")
    with MockAnki(models=["Learn Basic", "Learn Cloze"]) as mock:
        mock.can_add = lambda notes: [first_field(n) != "Front the deck already holds" for n in notes]
        mock.add_ids = lambda notes: [None if n["modelName"] == "Learn Cloze" else ADDED_ID for n in notes]
        proc = run_anki("add", str(folder / "cards.json"), url=mock.url)
    return SimpleNamespace(mock=mock, proc=proc, after=read_json(folder / "cards.json"), meta_before=meta_before, meta_after=read_json(folder / "meta.json"))


def test_c25_add_checks_pending_cards(add_run):
    ok(add_run.proc)
    actions = add_run.mock.actions()
    assert actions[:2] == ["createDeck", "canAddNotes"]
    assert add_run.mock.params("createDeck") == [{"deck": ADD_DECK}]
    checked = add_run.mock.params("canAddNotes")
    assert len(checked) == 1
    pending = [c for c in ADD_CARDS["cards"] if c["id"] in ("c2", "c3", "c4")]
    assert [first_field(n) for n in checked[0]["notes"]] == [c["front"] for c in pending]


def test_c26_add_notes_payload(add_run):
    ok(add_run.proc)
    sent = add_run.mock.params("addNotes")
    assert len(sent) == 1
    by_id = {c["id"]: c for c in ADD_CARDS["cards"]}
    assert sent[0]["notes"] == [note_of(by_id["c2"]), note_of(by_id["c3"])]


def test_c27_note_ids_written(add_run):
    ok(add_run.proc)
    cards = {c["id"]: c for c in add_run.after["cards"]}
    assert cards["c2"]["note_id"] == ADDED_ID
    assert ISO_WITH_OFFSET.match(cards["c2"]["added_at"]), cards["c2"]["added_at"]
    assert cards["c3"]["note_id"] is None
    assert "added_at" not in cards["c3"]
    assert cards["c1"] == ADD_CARDS["cards"][0]


def test_c28_sync_and_report_line(add_run):
    out = ok(add_run.proc)
    actions = add_run.mock.actions()
    assert actions[-1] == "sync"
    assert actions.index("sync") > actions.index("addNotes")
    assert out.splitlines()[-1] == "added 1 · skipped 1 (already in Anki) · rejected 1 (duplicate in deck) · failed 1"


def test_c29_deck_written_to_meta(add_run):
    ok(add_run.proc)
    assert add_run.meta_after["anki"]["deck"] == ADD_DECK
    rest_after = {k: v for k, v in add_run.meta_after.items() if k != "anki"}
    rest_before = {k: v for k, v in add_run.meta_before.items() if k != "anki"}
    assert rest_after == rest_before


def test_c30_add_notes_error_keeps_files(tmp_path):
    folder = make_study(tmp_path, cards=ADD_CARDS)
    cards_before = (folder / "cards.json").read_bytes()
    meta_before = (folder / "meta.json").read_bytes()
    with MockAnki(models=["Learn Basic", "Learn Cloze"]) as mock:
        mock.errors["addNotes"] = "['cannot create note because it is a duplicate']"
        proc = run_anki("add", str(folder / "cards.json"), url=mock.url)
    refused(proc, 1)
    assert (folder / "cards.json").read_bytes() == cards_before
    assert (folder / "meta.json").read_bytes() == meta_before


@pytest.mark.parametrize("error", ["auth not configured", "network error\nTraceback (most recent call last):\n  sync failed deep inside"], ids=["one-line", "multi-line"])
def test_c31_sync_error_one_line(tmp_path, error):
    folder = make_study(tmp_path, cards=ADD_CARDS)
    with MockAnki(models=["Learn Basic", "Learn Cloze"]) as mock:
        mock.errors["sync"] = error
        out = ok(run_anki("add", str(folder / "cards.json"), url=mock.url))
    lines = out.splitlines()
    assert len(lines) == 2, out
    assert lines[0].startswith("sync failed"), lines[0]
    assert REPORT_LINE.match(lines[1]), lines[1]


def run_every_subcommand(folder: Path, url: str, key: str | None) -> None:
    ok(run_anki("decks", url=url, key=key))
    ok(run_anki("ensure-running", "--slug", SLUG, url=url, key=key))
    ok(run_anki("ensure-models", url=url, key=key))
    ok(run_anki("add", str(folder / "cards.json"), url=url, key=key))


def test_c32_api_key(tmp_path):
    with MockAnki() as mock:
        run_every_subcommand(make_study(tmp_path / "with", cards=ADD_CARDS), mock.url, "secret")
    assert {"deckNames", "version", "requestPermission", "modelNames", "createModel", "createDeck", "canAddNotes", "addNotes", "sync"} <= set(mock.actions())
    assert [body.get("key") for body in mock.requests] == ["secret"] * len(mock.requests)

    with MockAnki() as mock:
        run_every_subcommand(make_study(tmp_path / "without", cards=ADD_CARDS), mock.url, None)
    assert mock.requests
    assert [body for body in mock.requests if "key" in body] == []


def test_c33_retry(tmp_path):
    folder = make_study(tmp_path, cards=ADD_CARDS)
    before = (folder / "cards.json").read_bytes()
    out = json.loads(ok(run_prepare(tmp_path, "--retry", SLUG)))
    assert out["mode"] == "retry"
    assert not (folder / "cards.draft.json").exists()
    assert not (folder / "approve.html").exists()
    assert (folder / "cards.json").read_bytes() == before
    assert "`mode: retry`: jump to Step 7." in skill_section(SKILL_MD, "### Step 1")
    step7 = skill_section(SKILL_MD, "### Step 7")
    order = [step7.index(f"anki.py {command}") for command in ("ensure-running", "ensure-models", "add")]
    assert order == sorted(order)


def test_c34_quizme_invokes_anki_cards():
    text = QUIZ_ME_SKILL.read_text("utf-8")
    assert "On yes, invoke the `anki-cards` skill with the slug in the same turn." in text


# --- S4: empty and missing input -------------------------------------------------


def test_c35_nothing_to_card(tmp_path):
    folder = make_study(tmp_path, flags={q["id"]: "drop" for q in QUESTIONS})
    line = refused(run_prepare(tmp_path, SLUG))
    assert line.startswith("nothing to card"), line
    assert not (folder / "cards.draft.json").exists()
    assert "Exit 1: print its stderr line to the user and stop." in skill_section(SKILL_MD, "### Step 1")


def test_c36_results_missing(tmp_path):
    folder = make_study(tmp_path, results=False)
    line = refused(run_prepare(tmp_path, SLUG))
    assert str(folder / "results.json") in line, line
    assert not (folder / "cards.draft.json").exists()


def test_c37_draft_missing(tmp_path):
    folder = make_study(tmp_path)
    refused(run_build(folder, []))
    assert not (folder / "approve.html").exists()


# --- S5: spike and skill files ------------------------------------------------------


def test_c38_skill_frontmatter():
    data, raw, _ = skill_frontmatter()
    assert data["name"] == "anki-cards"
    assert data["argument-hint"] == "<slug> [--resume] [--retry]"
    assert data["allowed-tools"] == "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)"
    assert data["license"]
    assert data["metadata"]["author"]
    assert data["metadata"]["version"] == "1.0.0"
    description_lines = [line for line in raw.splitlines() if line.startswith("description:")]
    assert len(description_lines) == 1
    description = data["description"]
    assert description == description_lines[0][len("description:") :].strip()
    assert len(description) <= 1024
    for phrase in ("make the cards", "send to Anki", "create flashcards from the quiz"):
        assert phrase in description, phrase


def test_c39_validate_skill():
    _, _, body = skill_frontmatter()
    assert len(body) <= 500
    assert VALIDATE_SKILL.is_file(), VALIDATE_SKILL
    proc = subprocess.run([sys.executable, str(VALIDATE_SKILL), str(SKILL)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_c40_card_rules():
    text = CARD_RULES.read_text("utf-8").lower()
    for phrase in ("one fact per card", "unambiguous", "never a yes/no question", "do not translate"):
        assert phrase in text, phrase
    lines = text.splitlines()
    assert any("cloze" in line and "lists" in line and "sequences" in line for line in lines)
    assert any("source" in line and "never empty" in line for line in lines)


def test_c41_note_types_reference():
    payloads = note_type_payloads()
    assert payloads == json.loads(ok(run(ANKI, "models")))
    by_name = {p["modelName"]: p for p in payloads}
    assert set(by_name) == {"Learn Basic", "Learn Cloze"}
    for payload in payloads:
        assert isinstance(payload["css"], str) and payload["css"].strip()
    [basic] = by_name["Learn Basic"]["cardTemplates"]
    assert basic["Name"] == "Card 1"
    assert "{{Front}}" in basic["Front"]
    assert "{{Back}}" in basic["Back"] and "{{Source}}" in basic["Back"]
    [cloze] = by_name["Learn Cloze"]["cardTemplates"]
    assert "{{cloze:Text}}" in cloze["Front"]
    assert "{{cloze:Text}}" in cloze["Back"] and "{{Extra}}" in cloze["Back"] and "{{Source}}" in cloze["Back"]


def test_c42_readme_first_contact():
    text = README.read_text("utf-8")
    assert "granted without a dialog and without an API key" in text
    assert "ANKICONNECT_API_KEY" in text and "apiKey" in text


LIVE_DECK = "learn-flow-test"


@anki_live
def test_c43_first_contact_live(monkeypatch):
    proc = run_anki("ensure-running", "--slug", LIVE_DECK, url=REAL_ANKI, timeout=90)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    anki = load_anki()
    monkeypatch.setattr(anki, "URL", REAL_ANKI)
    monkeypatch.delenv("ANKICONNECT_API_KEY", raising=False)
    permission = anki.request("requestPermission")
    assert permission["permission"] == "granted"
    assert permission.get("requireApikey", permission.get("requireApiKey")) is False
    assert "Learn Basic" in anki.request("modelNames"), "run anki.py ensure-models once before this proof"
    assert LIVE_DECK not in anki.request("deckNames"), f"deck {LIVE_DECK} exists; this proof only deletes a deck it created"

    note_ids: list = []
    try:
        anki.request("createDeck", {"deck": LIVE_DECK})
        probe = {"type": "basic", "front": f"learn-flow live proof {time.time_ns()}", "back": "Deleted by the proof.", "source": "tests/test_anki_cards.py", "tags": []}
        note_ids = anki.request("addNotes", {"notes": [anki.note_for(probe, LIVE_DECK)]})
        assert len(note_ids) == 1 and isinstance(note_ids[0], int), note_ids
        [info] = anki.request("notesInfo", {"notes": note_ids})
        assert info["modelName"] == "Learn Basic"
        assert anki.request("findNotes", {"query": f'"deck:{LIVE_DECK}"'}) == note_ids
    finally:
        created = [note_id for note_id in note_ids if isinstance(note_id, int)]
        if created:
            anki.request("deleteNotes", {"notes": created})
        anki.request("deleteDecks", {"decks": [LIVE_DECK], "cardsToo": True})
    assert LIVE_DECK not in anki.request("deckNames")
    assert anki.request("findNotes", {"query": f"nid:{note_ids[0]}"}) == []


# --- extra tests beyond the checks -----------------------------------------------------


def test_ensure_running_waits_for_anki(monkeypatch):
    anki = load_anki()
    clock = {"now": 0.0}
    answers = iter([False, False, False, True])

    def sleep(seconds):
        clock["now"] += seconds

    monkeypatch.setattr(anki, "time", SimpleNamespace(monotonic=lambda: clock["now"], sleep=sleep))
    monkeypatch.setattr(anki, "subprocess", SimpleNamespace(run=lambda cmd, **kwargs: None))
    monkeypatch.setattr(anki, "platform", SimpleNamespace(system=lambda: "Darwin"))
    monkeypatch.setattr(anki, "alive", lambda: next(answers))
    monkeypatch.setattr(anki, "check_permission", lambda slug: None)
    monkeypatch.setattr(sys, "argv", ["anki.py", "ensure-running", "--slug", SLUG])
    anki.main()
    assert clock["now"] == 3


def test_decks_with_anki_down():
    refused(run_anki("decks", url=dead_url()), 1)


def test_retry_without_pending_cards(tmp_path):
    cards = {"slug": SLUG, "deck": "Learn", "cards": [ADD_CARDS["cards"][0]]}
    make_study(tmp_path, cards=cards)
    assert refused(run_prepare(tmp_path, "--retry", SLUG)).startswith("nothing to retry")


def test_first_approval_creates_cards_json(tmp_path):
    folder = make_study(tmp_path, draft=valid_draft())
    ok(run_build(folder, []))
    with serving(folder) as server:
        posted = [card("c1", "q1")]
        status, _ = post_json(server.base + "approve", {"deck": "Learn", "cards": posted})
        assert status == 200
        assert server.proc.wait(timeout=10) == 0
    assert read_json(folder / "cards.json") == {"slug": SLUG, "deck": "Learn", "cards": [dict(posted[0], approved=True)]}


def test_duplicate_ids_in_one_post_refused(tmp_path):
    folder = make_study(tmp_path, draft=valid_draft())
    ok(run_build(folder, []))
    with serving(folder) as server:
        status, _ = post_json(server.base + "approve", {"deck": "Learn", "cards": [card("c1", "q1"), card("c1", "q2")]})
        assert status == 400
    assert not (folder / "cards.json").exists()


@browser
def test_saved_edits_follow_the_draft(chrome, tmp_path):
    """Edits survive a reload of the same draft and never leak into a new draft with the same ids."""
    folder = page_study(tmp_path, ["Default"])
    context = chrome.new_context()
    with serving(folder) as server:
        first_origin = server.base
        page = context.new_page()
        page.goto(server.url)
        rows(page).nth(0).locator("textarea").nth(0).fill("An edit kept in the browser")
        page.reload()
        assert rows(page).nth(0).locator("textarea").nth(0).input_value() == "An edit kept in the browser"
    redraft = page_draft()
    redraft["cards"][0]["front"] = "A new draft {{c1::front}}"
    write_json(folder / "cards.draft.json", redraft)
    ok(run_build(folder, ["Default"]))
    with serving(folder) as server:
        assert server.base == first_origin, "the second server must reuse the origin for this test to mean anything"
        page.goto(server.url)
        assert rows(page).nth(0).locator("textarea").nth(0).input_value() == "A new draft {{c1::front}}"
    context.close()


if __name__ == "__main__":
    markers = "markers=browser: drives the system Google Chrome through Playwright\nanki: talks to the real AnkiConnect on 127.0.0.1:8765"
    options = ["-v", "-p", "no:cacheprovider", "-o", markers]
    sys.exit(pytest.main([*options, __file__, *sys.argv[1:]]))
