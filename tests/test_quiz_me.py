#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "pyyaml", "playwright"]
# ///
"""Proofs for .checks/quiz-me.md, one test per check.

    uv run --script tests/test_quiz_me.py                    # every proof
    uv run --script tests/test_quiz_me.py -k test_c20        # one proof
    uv run --script tests/test_quiz_me.py -m "not browser"   # leave Chrome alone

Tests marked `browser` drive the system Google Chrome headless through Playwright against the
real serve_and_wait.py. Every script runs as a subprocess on study folders under tmp_path.
"""

from __future__ import annotations

import filecmp
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import textwrap
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "quiz-me"
SCRIPTS = SKILL / "scripts"
PREFLIGHT = SCRIPTS / "preflight.py"
BUILD = SCRIPTS / "build_quiz.py"
SERVE = SCRIPTS / "serve_and_wait.py"
REPORT = SCRIPTS / "report.py"
ANKI_SERVE = REPO / "skills" / "anki-cards" / "scripts" / "serve_and_wait.py"
SKILL_MD = SKILL / "SKILL.md"
RULES = SKILL / "references" / "question-rules.md"
CONTRACTS = REPO / "docs" / "contracts.md"
DESIGN = REPO / ".design" / "learning-flow.md"
INSTALL = REPO / "install.sh"
README = REPO / "README.md"
VALIDATE_SKILL = Path.home() / ".claude" / "skills" / "skill-architect" / "scripts" / "validate_skill.py"

SLUG = "llm-intro"
VID = "zjkBMFhNj_g"
VIDEO = f"https://youtu.be/{VID}"
WEB = "https://example.com/llm-article"
GENERATED_AT = "2026-09-16T14:05:00-03:00"
ISO_WITH_OFFSET = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)$")
ANSWER_KEYS = {"id", "user_answer", "skipped", "guessed", "hint_used", "correct", "grader_note", "flag"}

browser = pytest.mark.browser

HEADINGS = ["Alpha", "Beta", "Gamma", "Delta"]
OUTLINE_TITLES = ["Opening", "Two files", "Training", "Security"]

# Eight questions, six mcq and two free, in quiz order; source_ref is added per source type.
SPEC = [
    {"id": "q1", "type": "mcq", "prompt": "How many files make up a large language model?", "options": ["1", "2", "3", "4"], "answer": "2", "explanation": "EXPL-1: the parameters file and the run file."},
    {"id": "q2", "type": "mcq", "prompt": "How many parameters does Llama 2 70B have?", "options": ["7 billion", "13 billion", "70 billion", "700 billion"], "answer": "70 billion", "explanation": "EXPL-2: the name carries the parameter count."},
    {"id": "q3", "type": "free", "prompt": "Which stage turns a base model into an assistant?", "answer": "Fine-tuning", "accept": ["Finetuning", "Alignment"], "hint": "HINT-3: it comes after pretraining.", "explanation": "EXPL-3: fine-tuning on conversations makes the assistant."},
    {"id": "q4", "type": "mcq", "prompt": "How many GPUs trained Llama 2 70B?", "options": ["600", "6,000", "60,000", "600,000"], "answer": "6,000", "explanation": "EXPL-4: about 6,000 GPUs."},
    {"id": "q5", "type": "mcq", "prompt": "How long did the training run take?", "options": ["12 hours", "12 days", "12 weeks", "12 months"], "answer": "12 days", "explanation": "EXPL-5: twelve days of compute."},
    {"id": "q6", "type": "free", "prompt": "What is an attack that bypasses safety training called?", "answer": "Jailbreak", "accept": ["Jailbreaking", "Jailbreak attack"], "hint": "HINT-6: think of a phone.", "explanation": "EXPL-6: a jailbreak gets around the refusals."},
    {"id": "q7", "type": "mcq", "prompt": "What does the run file hold?", "options": ["Weights", "Code", "Data", "Logs"], "answer": "Code", "explanation": "EXPL-7: about 500 lines of C."},
    {"id": "q8", "type": "mcq", "prompt": "Roughly how much text was Llama 2 trained on?", "options": ["1 TB", "10 TB", "100 TB", "1 PB"], "answer": "10 TB", "explanation": "EXPL-8: a chunk of the internet."},
]
BY_ID = {q["id"]: q for q in SPEC}


# --- study folders -----------------------------------------------------------


def write_json(path: Path, data) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path):
    return json.loads(path.read_text("utf-8"))


def content_for(source_type: str) -> str:
    if source_type == "youtube":
        lines = ["# Intro to Large Language Models", "", f"Source: {VIDEO}", ""]
        for minute in range(8):
            lines += [f"[{minute:02d}:00]({VIDEO}?t={minute * 60}) Paragraph {minute} of the talk about language models.", ""]
    elif source_type == "pdf":
        lines = []
        for page in range(1, 9):
            lines += [f"<!-- p.{page} -->", f"Text of page {page}.", ""]
    else:
        lines = ["# Fixture article", ""]
        for heading in HEADINGS:
            lines += [f"## {heading}", "", f"Text under {heading}.", "", f"More text under {heading}.", ""]
    return "\n".join(lines)


def outline_for(source_type: str) -> list[dict]:
    if source_type == "youtube":
        anchors = ["00:00", "02:00", "04:00", "06:00"]
    elif source_type == "pdf":
        anchors = ["p.1", "p.3", "p.5", "p.7"]
    else:
        anchors = HEADINGS
    return [{"id": f"s{i + 1}", "title": OUTLINE_TITLES[i], "anchor": anchor} for i, anchor in enumerate(anchors)]


def yt_ref(minute: int) -> dict:
    return {"label": f"{minute:02d}:00", "url": f"{VIDEO}?t={minute * 60}"}


def refs_for(source_type: str) -> list[dict]:
    if source_type == "youtube":
        return [yt_ref(minute) for minute in range(8)]
    if source_type == "pdf":
        return [{"label": f"p.{page}"} for page in range(1, 9)]
    refs = [{"label": f"§ {HEADINGS[i // 2]}"} for i in range(8)]
    if source_type == "web":
        for ref in refs:
            ref["url"] = WEB
    return refs


def source_for(source_type: str, folder: Path) -> str:
    return {"youtube": VIDEO, "web": WEB, "pdf": str(folder / "paper.pdf"), "markdown": str(folder / "notes.md")}[source_type]


def make_study(root: Path, slug: str = SLUG, *, source_type: str = "youtube", words: int = 9800, duration_s: int | None = None, lang: str = "en") -> Path:
    folder = root / slug
    folder.mkdir(parents=True)
    meta = {
        "slug": slug,
        "source_type": source_type,
        "source": source_for(source_type, folder),
        "title": "Intro to Large Language Models",
        "lang": lang,
        "fetched_at": "2026-09-16T14:02:00-03:00",
        "words": words,
        "outline": outline_for(source_type),
        "anki": {"deck": "Learn"},
    }
    if duration_s is not None:
        meta["duration_s"] = duration_s
    write_json(folder / "meta.json", meta)
    (folder / "content.md").write_text(content_for(source_type), encoding="utf-8")
    return folder


def questions_doc(slug: str = SLUG, source_type: str = "youtube", *, scope="all", lang: str = "en", generated_at: str = GENERATED_AT, refs: list[dict] | None = None) -> dict:
    refs = refs or refs_for(source_type)
    questions = []
    for spec, ref in zip(SPEC, refs):
        question = json.loads(json.dumps(spec))
        question["source_ref"] = dict(ref)
        questions.append(question)
    return {"slug": slug, "generated_at": generated_at, "scope": scope, "lang": lang, "questions": questions}


def write_questions(folder: Path, doc: dict) -> None:
    write_json(folder / "questions.json", doc)


def page_study(root: Path, slug: str = SLUG) -> Path:
    folder = make_study(root, slug)
    write_questions(folder, questions_doc(slug))
    ok(run(BUILD, str(folder)))
    return folder


def skipped_body(slug: str = SLUG, **answered) -> dict:
    """A valid /results body: every question skipped unless given as qid=(user_answer, correct, flag)."""
    answers = []
    for q in SPEC:
        entry = {"id": q["id"], "user_answer": None, "skipped": True, "guessed": False, "hint_used": False, "correct": False if q["type"] == "mcq" else None, "grader_note": None, "flag": "keep"}
        if q["id"] in answered:
            user_answer, correct, flag = answered[q["id"]]
            entry.update(user_answer=user_answer, skipped=False, correct=correct, flag=flag)
        answers.append(entry)
    return {"slug": slug, "submitted_at": "2026-09-23T10:00:00-03:00", "answers": answers}


# --- processes ----------------------------------------------------------------


def base_env(**overrides: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("STUDY_DIR", "CLAUDE_SKILLS_DIR", "BROWSER")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.update({k: v for k, v in overrides.items() if v is not None})
    return env


def run(script: Path, *args: str, env: dict | None = None, stdin: str | None = None, timeout: float = 60) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), *args], capture_output=True, text=True, env=env or base_env(), input=stdin, timeout=timeout)


def run_preflight(root: Path, *args: str) -> subprocess.CompletedProcess:
    return run(PREFLIGHT, *args, env=base_env(STUDY_DIR=str(root)))


def preflight(root: Path, *args: str) -> dict:
    return json.loads(ok(run_preflight(root, *args)))


def run_install(home: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["bash", str(INSTALL), *args], capture_output=True, text=True, env=base_env(HOME=str(home)), timeout=60)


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


@contextmanager
def serving(folder: Path, *, timeout: int = 60, env: dict | None = None, open_browser: bool = False):
    args = [sys.executable, str(SERVE), "--dir", str(folder), "--page", "quiz.html", "--post", "/results", "--out", "results.json", "--timeout", str(timeout)]
    if not open_browser:
        args.append("--no-browser")
    log = open(folder.parent / f"server-{folder.name}-{time.monotonic_ns()}.log", "w", encoding="utf-8")
    proc = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=log, text=True, env=env or base_env())
    try:
        url = proc.stdout.readline().strip()
        assert url.startswith("http://127.0.0.1:"), url
        base = url.rsplit("/", 1)[0]
        yield SimpleNamespace(proc=proc, url=url, base=base, port=int(base.rsplit(":", 1)[1]))
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)
        log.close()


def post_raw(base: str, data: bytes, path: str = "/results") -> tuple[int, dict]:
    request = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


def post_json(base: str, body) -> tuple[int, dict]:
    return post_raw(base, json.dumps(body).encode("utf-8"))


def port_free(port: int) -> bool:
    with socket.socket() as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
        except OSError:
            return False
    return True


def first_free_port(start: int = 8000, skip: tuple[int, ...] = ()) -> int:
    return next(port for port in range(start, 9000) if port not in skip and port_free(port))


# --- skill text ---------------------------------------------------------------


def section(path: Path, heading: str, level: str = "### ") -> str:
    text = path.read_text("utf-8")
    start = text.index(heading)
    end = text.find("\n" + level, start + 1)
    return text[start : end if end != -1 else None]


def frontmatter(path: Path) -> tuple[dict, list[str], list[str]]:
    text = path.read_text("utf-8")
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    raw = text[4:end]
    return yaml.safe_load(raw), raw.splitlines(), text[end + 5 :].splitlines()


def json_blocks(text: str) -> list:
    return [json.loads(textwrap.dedent(block)) for block in re.findall(r"```json\n(.*?)```", text, re.S)]


def block_with(blocks: list, key: str) -> dict:
    found = [b for b in blocks if isinstance(b, dict) and key in b]
    assert len(found) == 1, (key, found)
    return found[0]


# --- the page -------------------------------------------------------------------


@pytest.fixture(scope="session")
def chrome():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(channel="chrome", headless=True)
        yield instance
        instance.close()


@contextmanager
def browser_page(chrome, context=None):
    own = context is None
    context = context or chrome.new_context(viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.set_default_timeout(10000)
    try:
        yield page
    finally:
        page.close()
        if own:
            context.close()


def btn(page, name: str):
    return page.get_by_role("button", name=name, exact=True)


def main_text(page) -> str:
    return page.locator("main").text_content()


def answer_mcq(page, option: str) -> None:
    btn(page, option).click()
    btn(page, "SUBMIT").click()


def answer_free(page, text: str) -> None:
    page.get_by_role("textbox").fill(text)
    btn(page, "SUBMIT").click()


def stored(page, slug: str = SLUG):
    return page.evaluate("slug => localStorage.getItem('quiz:' + slug)", slug)


def play_scenario(page) -> None:
    """q1 right · q2 wrong · q3 free · q4 right+guessed · q5 skipped · q6 free with hint · q7, q8 right."""
    answer_mcq(page, "2")
    btn(page, "NEXT QUESTION →").click()
    answer_mcq(page, "7 billion")
    btn(page, "NEXT QUESTION →").click()
    answer_free(page, "fine tuning")
    btn(page, "NEXT QUESTION →").click()
    btn(page, "I GUESSED").click()
    answer_mcq(page, "6,000")
    btn(page, "NEXT QUESTION →").click()
    btn(page, "SKIP →").click()
    btn(page, "NEXT QUESTION →").click()
    btn(page, "SHOW HINT").click()
    answer_free(page, "jailbreak")
    btn(page, "NEXT QUESTION →").click()
    answer_mcq(page, "Code")
    btn(page, "NEXT QUESTION →").click()
    answer_mcq(page, "10 TB")
    btn(page, "RESULTS →").click()
    page.get_by_role("heading", name="Quiz Results").wait_for()


SCENARIO_KEEP = {"q1": False, "q2": True, "q3": True, "q4": True, "q5": True, "q6": True, "q7": False, "q8": False}
SCENARIO_BADGE = {"q1": "CORRECT", "q2": "INCORRECT", "q3": "PENDING", "q4": "CORRECT", "q5": "SKIPPED", "q6": "PENDING", "q7": "CORRECT", "q8": "CORRECT"}
SCENARIO_ANSWER = {"q1": "2", "q2": "7 billion", "q3": "fine tuning", "q4": "6,000", "q5": "Skipped", "q6": "jailbreak", "q7": "Code", "q8": "10 TB"}


def keep_box(page, index: int):
    return page.get_by_role("checkbox", name=f"Keep question {index}", exact=True)


def result_rows(page):
    return page.locator(".row")


def assert_correct_answer_shown(q: dict, text: str):
    assert f"Correct answer: {q['answer']}" in text, (q["id"], text)
    if q["type"] == "free":
        assert f"Also accepted: {', '.join(q['accept'])}" in text, (q["id"], text)
    else:
        assert "Also accepted" not in text, (q["id"], text)


def submit_results(page):
    with page.expect_request(lambda request: request.method == "POST") as info:
        btn(page, "SUBMIT").click()
    return info.value


# --- S1: questions from a study folder ---------------------------------------------


def test_c01_default_count(tmp_path):
    for words in (1500, 9800):
        slug = f"w{words}"
        make_study(tmp_path, slug, words=words, lang="en")
        out = preflight(tmp_path, slug)
        assert (out["n"], out["mcq"], out["free"]) == (15, 10, 5), (words, out)
        assert out["scope"] == "all"
        assert out["slug"] == slug
        assert out["quiz_lang"] == "en"
        assert ISO_WITH_OFFSET.match(out["generated_at"]), out["generated_at"]


def test_c02_short_count_and_n_flag(tmp_path):
    make_study(tmp_path, "short", words=1499)
    make_study(tmp_path, "long", words=9800)
    out = preflight(tmp_path, "short")
    assert (out["n"], out["mcq"], out["free"]) == (8, 6, 2)
    for slug in ("short", "long"):
        out = preflight(tmp_path, slug, "--n", "20")
        assert (out["n"], out["mcq"], out["free"]) == (20, 14, 6), (slug, out)


def test_c03_generation_step():
    step1 = section(SKILL_MD, "### Step 1")
    assert "Use `n`, `mcq`, `free` and `generated_at` exactly as printed. Do not recompute the counts." in step1
    step3 = section(SKILL_MD, "### Step 3")
    assert "Write `<folder>/questions.json`: `slug` (folder name), `generated_at` (from preflight), `scope`, `lang` (`quiz_lang`), and `n` questions of which `mcq` are `mcq` and `free` are `free`" in step3


@pytest.mark.parametrize("source_type", ["youtube", "web", "pdf", "markdown"])
def test_c04_valid_questions_accepted(tmp_path, source_type):
    folder = make_study(tmp_path, source_type=source_type)
    doc = questions_doc(source_type=source_type)
    refs = [q["source_ref"] for q in doc["questions"]]
    if source_type == "youtube":
        assert refs[3] == {"label": "03:00", "url": f"{VIDEO}?t=180"}
    elif source_type == "web":
        assert all(ref["url"] == WEB for ref in refs)
    else:
        assert all("url" not in ref for ref in refs)
    write_questions(folder, doc)
    out = ok(run(BUILD, str(folder)))
    assert out.strip() == str((folder / "quiz.html").resolve())
    assert (folder / "quiz.html").is_file()


def _mcq_to_free(doc):
    q = doc["questions"][0]
    del q["options"]
    q.update(type="free", hint="A hint.", accept=["two"])


BREAKS = {
    "slug": ("youtube", lambda d: d.update(slug="another-slug")),
    "generated_at_without_offset": ("youtube", lambda d: d.update(generated_at="2026-09-16T14:05:00")),
    "five_mcq_in_eight": ("youtube", _mcq_to_free),
    "three_options": ("youtube", lambda d: d["questions"][0].update(options=["1", "2", "3"])),
    "answer_outside_options": ("youtube", lambda d: d["questions"][0].update(answer="5")),
    "mcq_with_hint": ("youtube", lambda d: d["questions"][0].update(hint="A hint.")),
    "free_empty_hint": ("youtube", lambda d: d["questions"][2].update(hint="")),
    "free_without_accept": ("youtube", lambda d: d["questions"][2].pop("accept")),
    "free_empty_accept": ("youtube", lambda d: d["questions"][2].update(accept=[])),
    "empty_explanation": ("youtube", lambda d: d["questions"][0].update(explanation="")),
    "missing_source_ref": ("youtube", lambda d: d["questions"][0].pop("source_ref")),
    "label_not_an_anchor": ("youtube", lambda d: d["questions"][0].update(source_ref={"label": "13:02", "url": f"{VIDEO}?t=782"})),
    "youtube_url_not_the_anchor": ("youtube", lambda d: d["questions"][0]["source_ref"].update(url=f"{VIDEO}?t=999")),
    "web_url_not_the_source": ("web", lambda d: d["questions"][0]["source_ref"].update(url="https://example.com/other")),
    "pdf_url": ("pdf", lambda d: d["questions"][0]["source_ref"].update(url="https://example.com/paper.pdf")),
    "markdown_url": ("markdown", lambda d: d["questions"][0]["source_ref"].update(url="https://example.com/notes")),
}


@pytest.mark.parametrize("name", list(BREAKS))
def test_c05_contract_breaks_rejected(tmp_path, name):
    source_type, mutate = BREAKS[name]
    folder = make_study(tmp_path, source_type=source_type)
    doc = questions_doc(source_type=source_type)
    mutate(doc)
    write_questions(folder, doc)
    line = refused(run(BUILD, str(folder)))
    assert line.startswith("questions.json invalid:"), line
    assert not (folder / "quiz.html").exists()


def test_c06_lang(tmp_path):
    make_study(tmp_path, lang="en")
    assert preflight(tmp_path, SLUG, "--lang", "pt")["quiz_lang"] == "pt"
    assert preflight(tmp_path, SLUG)["quiz_lang"] == "en"
    language = section(RULES, "## Language", "## ")
    assert "are in `meta.json.lang`, the language of the source, unless `--lang xx` was passed; then everything is in that language and `questions.json.lang` is `xx`" in language


CARDS = {
    "slug": SLUG,
    "deck": "Learn",
    "cards": [
        {"id": "c1", "question_id": "q2", "type": "basic", "front": "Llama 2 70B parameters?", "back": "70 billion", "source": "01:00 — x", "tags": ["learn-flow"], "approved": True, "note_id": 1726500000001, "added_at": "2026-09-16T14:40:00-03:00"},
        {"id": "c2", "question_id": "q3", "type": "cloze", "front": "{{c1::Fine-tuning}} makes the assistant", "back": "", "source": "02:00 — x", "tags": ["learn-flow"], "approved": True, "note_id": None},
    ],
}


def test_c07_exclusion_list(tmp_path):
    folder = make_study(tmp_path)
    write_json(folder / "cards.json", CARDS)
    out = preflight(tmp_path, SLUG)
    assert out["exclude"] == [{"question_id": c["question_id"], "type": c["type"], "front": c["front"], "back": c["back"]} for c in CARDS["cards"]]
    assert "When `exclude` is non-empty, do not ask about the facts on those cards." in section(SKILL_MD, "### Step 3")


def test_c08_requiz_overwrites_and_keeps_cards(tmp_path):
    folder = make_study(tmp_path)
    write_json(folder / "cards.json", CARDS)
    (folder / "quiz.html").write_text("<!-- old page -->", encoding="utf-8")
    write_json(folder / "results.json", {"slug": SLUG, "submitted_at": "2026-09-01T10:00:00-03:00", "answers": [], "old": True})
    cards_bytes = (folder / "cards.json").read_bytes()

    out = preflight(tmp_path, SLUG)
    assert len(out["exclude"]) == 2
    doc = questions_doc(generated_at=out["generated_at"])
    write_questions(folder, doc)
    ok(run(BUILD, str(folder)))
    page = (folder / "quiz.html").read_text("utf-8")
    assert "old page" not in page and out["generated_at"] in page

    body = skipped_body(q1=("2", True, "drop"), q3=("finetuning", None, "keep"))
    with serving(folder) as server:
        assert post_json(server.base, body)[0] == 200
        assert server.proc.wait(timeout=10) == 0
    assert read_json(folder / "results.json") == body
    grades = json.dumps([{"id": "q3", "correct": True, "grader_note": "Matches 'Finetuning'."}])
    ok(run(REPORT, str(folder), "--grades", "-", stdin=grades))

    assert (folder / "cards.json").read_bytes() == cards_bytes
    assert "This overwrites the previous `questions.json`; `cards.json` is never written by this skill." in section(SKILL_MD, "### Step 3")


def test_c09_missing_folder(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    line = refused(run(PREFLIGHT, "missing-slug", env=base_env(HOME=str(home))))
    assert str(home / "study" / "missing-slug") in line, line
    assert list(home.iterdir()) == []
    assert "- Exit 1: print its stderr line to the user and stop." in section(SKILL_MD, "### Step 1")


# --- S2: scope for long sources --------------------------------------------------------


def test_c10_long_source_asks(tmp_path):
    make_study(tmp_path, "by-words", words=6001)
    make_study(tmp_path, "by-duration", words=2000, duration_s=1801)
    for slug in ("by-words", "by-duration"):
        out = preflight(tmp_path, slug)
        assert out["ask_scope"] is True, slug
        assert out["scope"] == "all"
        assert out["outline"] == [{"id": f"s{i + 1}", "title": title} for i, title in enumerate(OUTLINE_TITLES)]


def test_c11_short_source_does_not_ask(tmp_path):
    make_study(tmp_path, "at-edges", words=6000, duration_s=1800)
    make_study(tmp_path, "short", words=1499)
    for slug in ("at-edges", "short"):
        out = preflight(tmp_path, slug)
        assert out["ask_scope"] is False, slug
        assert out["scope"] == "all"


def test_c12_scope_question_step():
    step2 = section(SKILL_MD, "### Step 2")
    assert "Only when `ask_scope` is `true`" in step2
    assert "ask exactly one question with AskUserQuestion" in step2
    assert "Put every outline item in the question text as `<id> <title>`, one per line." in step2
    assert "Options: `all` first, marked recommended" in step2
    assert "- `all`: `scope` stays `\"all\"`." in step2
    assert "`scope` is the list it prints, for example `[\"s1\", \"s3\"]`." in step2
    assert "When `ask_scope` is `false`, ask nothing." in step2


def test_c13_sections_flag(tmp_path):
    folder = make_study(tmp_path)
    lines = (folder / "content.md").read_text("utf-8").splitlines()
    for flag in ("1,3", "s1,s3"):
        out = preflight(tmp_path, SLUG, "--sections", flag)
        assert out["ask_scope"] is False
        assert out["scope"] == ["s1", "s3"]
        by_id = {s["id"]: s for s in out["sections"]}
        assert list(by_id) == ["s1", "s3"]
        assert by_id["s1"]["labels"] == ["00:00", "01:00"]
        assert by_id["s3"]["labels"] == ["04:00", "05:00"]
        s1 = "\n".join(lines[by_id["s1"]["line_start"] - 1 : by_id["s1"]["line_end"]])
        assert s1.startswith("[00:00]") and "[01:00]" in s1 and "[02:00]" not in s1
        s3 = "\n".join(lines[by_id["s3"]["line_start"] - 1 : by_id["s3"]["line_end"]])
        assert s3.startswith("[04:00]") and "[05:00]" in s3 and "[06:00]" not in s3
    line = refused(run_preflight(tmp_path, SLUG, "--sections", "9"))
    assert "'9'" in line, line


def test_c14_labels_inside_sections(tmp_path):
    folder = make_study(tmp_path)
    inside = [yt_ref(m) for m in (0, 1, 4, 5, 0, 1, 4, 5)]
    write_questions(folder, questions_doc(scope=["s1", "s3"], refs=inside))
    ok(run(BUILD, str(folder)))
    (folder / "quiz.html").unlink()
    for minute in (2, 3, 7):
        refs = [yt_ref(minute)] + inside[1:]
        write_questions(folder, questions_doc(scope=["s1", "s3"], refs=refs))
        line = refused(run(BUILD, str(folder)))
        assert "outside the chosen sections" in line, (minute, line)
        assert not (folder / "quiz.html").exists()


# --- S3: the quiz page ---------------------------------------------------------------


def test_c15_single_file_verbatim(tmp_path):
    folder = page_study(tmp_path)
    html = (folder / "quiz.html").read_text("utf-8")
    assert not re.search(r"<script[^>]*\ssrc\s*=", html, re.I)
    assert not re.search(r"<link[^>]*\shref\s*=", html, re.I)
    assert "@import" not in html and "url(" not in html
    embedded = re.search(r'<script id="quiz-data" type="application/json">(.*?)</script>', html, re.S)
    assert embedded, "no quiz-data script"
    assert embedded.group(1) == (folder / "questions.json").read_text("utf-8")


@browser
def test_c16_no_other_request(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server:
        with browser_page(chrome) as page:
            seen: list[str] = []
            page.on("request", lambda request: seen.append(request.url))
            page.goto(server.url)
            play_scenario(page)
            assert seen == [server.url], seen
        with browser_page(chrome) as page:
            seen = []
            page.on("request", lambda request: seen.append(f"{request.method} {request.url}"))
            page.goto(server.url)
            answer_mcq(page, "2")
            btn(page, "FINISH NOW").click()
            page.get_by_role("heading", name="Quiz Results").wait_for()
            assert seen == [f"GET {server.url}"], seen
            submit_results(page)
            assert server.proc.wait(timeout=15) == 0
            assert seen == [f"GET {server.url}", f"POST {server.base}/results"], seen


def test_c17_missing_or_broken_questions(tmp_path):
    folder = make_study(tmp_path)
    refused(run(BUILD, str(folder)))
    assert not (folder / "quiz.html").exists()
    (folder / "questions.json").write_text("{not json", encoding="utf-8")
    refused(run(BUILD, str(folder)))
    assert not (folder / "quiz.html").exists()


@browser
def test_c18_mcq_question_view(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        page.get_by_text("QUESTION 1 OF 8", exact=True).wait_for()
        assert page.get_by_role("heading", name=SPEC[0]["prompt"], exact=True).is_visible()
        boxes = [btn(page, option).bounding_box() for option in SPEC[0]["options"]]
        top_left, top_right, bottom_left, bottom_right = boxes
        assert top_left["y"] == top_right["y"] < bottom_left["y"] == bottom_right["y"]
        assert top_left["x"] == bottom_left["x"] < top_right["x"] == bottom_right["x"]
        assert len({round(b["width"]) for b in boxes}) == 1
        content = page.evaluate(
            """() => { const el = document.querySelector('main'); const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
              return { left: r.left + parseFloat(s.borderLeftWidth) + parseFloat(s.paddingLeft), right: r.right - parseFloat(s.borderRightWidth) - parseFloat(s.paddingRight) }; }"""
        )
        assert abs(top_left["x"] - content["left"]) <= 1
        assert abs(top_right["x"] + top_right["width"] - content["right"]) <= 1
        assert page.evaluate(
            """() => { const b = [...document.querySelectorAll('button')]; const s = b.find(x => x.textContent === 'SUBMIT'); const g = b.find(x => x.textContent === 'I GUESSED');
              return s.nextElementSibling === g || s.previousElementSibling === g; }"""
        )
        for name in ("SUBMIT", "I GUESSED", "SKIP →", "← PREVIOUS", "NEXT QUESTION →"):
            assert btn(page, name).is_visible(), name
        text = main_text(page)
        assert "Correct answer" not in text and SPEC[0]["explanation"] not in text
        looks = page.evaluate("opts => opts.map(o => { const b = [...document.querySelectorAll('button')].find(x => x.textContent === o); const s = getComputedStyle(b); return [b.className, s.backgroundColor, s.color, s.boxShadow].join('|'); })", SPEC[0]["options"])
        assert len(set(looks)) == 1, looks


@browser
def test_c19_free_question_view(chrome, tmp_path):
    folder = page_study(tmp_path)
    q = BY_ID["q3"]
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        btn(page, "NEXT QUESTION →").click()
        btn(page, "NEXT QUESTION →").click()
        page.get_by_text("QUESTION 3 OF 8", exact=True).wait_for()
        assert page.get_by_role("textbox").is_visible()
        assert btn(page, "SHOW HINT").is_visible()
        text = main_text(page)
        for hidden in (q["hint"], q["answer"], *q["accept"], q["explanation"]):
            assert hidden not in text, hidden
        btn(page, "SHOW HINT").click()
        assert page.get_by_text(q["hint"]).is_visible()
        text = main_text(page)
        for hidden in (q["answer"], *q["accept"], q["explanation"]):
            assert hidden not in text, hidden


@browser
def test_c20_answer_band(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        cases = [
            ("q1", lambda: answer_mcq(page, "2"), "Correct!"),
            ("q2", lambda: answer_mcq(page, "7 billion"), "Incorrect"),
            ("q3", lambda: answer_free(page, "fine tuning"), "Pending review"),
            ("q4", lambda: btn(page, "SKIP →").click(), "Skipped"),
            ("q6", lambda: btn(page, "SKIP →").click(), "Skipped"),
        ]
        for qid, act, title in cases:
            index = int(qid[1:])
            while not page.get_by_text(f"QUESTION {index} OF 8", exact=True).is_visible():
                btn(page, "NEXT QUESTION →").click()
            act()
            q = BY_ID[qid]
            assert page.get_by_text(title, exact=True).is_visible(), qid
            text = main_text(page)
            assert_correct_answer_shown(q, text)
            assert q["explanation"] in text, qid
            assert btn(page, "I GUESSED").is_disabled(), qid


@browser
def test_c21_navigation(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        page.get_by_text("QUESTION 1 OF 8", exact=True).wait_for()
        assert btn(page, "← PREVIOUS").is_disabled()
        for i in range(1, 8):
            btn(page, "NEXT QUESTION →").click()
            page.get_by_text(f"QUESTION {i + 1} OF 8", exact=True).wait_for()
            assert page.get_by_role("heading", name=SPEC[i]["prompt"], exact=True).is_visible()
        assert btn(page, "NEXT QUESTION →").count() == 0
        btn(page, "← PREVIOUS").click()
        page.get_by_text("QUESTION 7 OF 8", exact=True).wait_for()
        assert btn(page, "← PREVIOUS").is_enabled()
        btn(page, "NEXT QUESTION →").click()
        btn(page, "RESULTS →").click()
        page.get_by_role("heading", name="Quiz Results").wait_for()


@browser
def test_c22_local_storage_restore(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        before = stored(page)
        events = [
            ("option", lambda: btn(page, "2").click()),
            ("submit", lambda: btn(page, "SUBMIT").click()),
            ("next", lambda: btn(page, "NEXT QUESTION →").click()),
            ("guessed", lambda: btn(page, "I GUESSED").click()),
            ("skip", lambda: btn(page, "SKIP →").click()),
            ("next", lambda: btn(page, "NEXT QUESTION →").click()),
            ("typing", lambda: page.get_by_role("textbox").fill("partial answer")),
            ("hint", lambda: btn(page, "SHOW HINT").click()),
        ]
        for name, act in events:
            act()
            now = stored(page)
            assert now is not None and now != before, name
            before = now
        page.reload()
        page.get_by_text("QUESTION 3 OF 8", exact=True).wait_for()
        assert page.get_by_role("textbox").input_value() == "partial answer"
        assert page.get_by_text(BY_ID["q3"]["hint"]).is_visible()
        btn(page, "← PREVIOUS").click()
        assert page.get_by_text("Skipped", exact=True).is_visible()
        assert btn(page, "I GUESSED").get_attribute("aria-pressed") == "true"
        btn(page, "← PREVIOUS").click()
        assert page.get_by_text("Correct!", exact=True).is_visible()
        colours = page.evaluate("opts => opts.map(o => getComputedStyle([...document.querySelectorAll('button')].find(x => x.textContent === o)).backgroundColor)", SPEC[0]["options"])
        assert colours.count(colours[1]) == 1 and len(set(colours)) == 2, colours


@browser
def test_c23_results_view(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        play_scenario(page)
        for label in ("YOUR SCORE", "4 / 6", "67% · 1 skipped", "2 free answers pending review", "QUESTION BREAKDOWN", "SELECT ALL", "5 of 8 selected"):
            assert page.get_by_text(label, exact=True).is_visible(), label
        rows = result_rows(page)
        assert rows.count() == 8
        for index, q in enumerate(SPEC, 1):
            row = rows.nth(index - 1)
            assert keep_box(page, index).is_visible()
            assert row.get_by_text(f"Question {index}", exact=True).is_visible()
            assert row.get_by_text(SCENARIO_BADGE[q["id"]], exact=True).is_visible(), q["id"]
            text = row.text_content()
            assert f"Your answer: {SCENARIO_ANSWER[q['id']]}" in text, text
            assert_correct_answer_shown(q, text)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        answer_mcq(page, "2")
        btn(page, "FINISH NOW").click()
        for label in ("1 / 6", "17% · 7 skipped", "0 free answers pending review"):
            assert page.get_by_text(label, exact=True).is_visible(), label


@browser
def test_c24_default_flags(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        play_scenario(page)
        checked = {q["id"]: keep_box(page, i).is_checked() for i, q in enumerate(SPEC, 1)}
        assert checked == SCENARIO_KEEP


@browser
def test_c25_selection_counter(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        play_scenario(page)
        keep_box(page, 2).uncheck()
        assert page.get_by_text("4 of 8 selected", exact=True).is_visible()
        select_all = page.get_by_role("checkbox", name="SELECT ALL")
        select_all.check()
        assert page.get_by_text("8 of 8 selected", exact=True).is_visible()
        assert all(keep_box(page, i).is_checked() for i in range(1, 9))
        page.get_by_role("checkbox", name="SELECT ALL").uncheck()
        assert page.get_by_text("0 of 8 selected", exact=True).is_visible()
        assert not any(keep_box(page, i).is_checked() for i in range(1, 9))


@browser
def test_c26_results_actions(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server:
        with browser_page(chrome) as page:
            page.goto(server.url)
            play_scenario(page)
            assert page.locator("main button").all_text_contents() == ["SUBMIT"]
        with browser_page(chrome) as page:
            page.goto(server.url)
            answer_mcq(page, "2")
            for _ in range(7):
                btn(page, "NEXT QUESTION →").click()
            btn(page, "RESULTS →").click()
            page.get_by_role("heading", name="Quiz Results").wait_for()
            assert sorted(page.locator("main button").all_text_contents()) == ["FINISH NOW", "SUBMIT"]


@browser
def test_c27_finish_now(chrome, tmp_path):
    for entry in ("question view", "results view"):
        root = tmp_path / entry.replace(" ", "-")
        folder = page_study(root)
        with serving(folder) as server, browser_page(chrome) as page:
            page.goto(server.url)
            answer_mcq(page, "2")
            if entry == "results view":
                for _ in range(7):
                    btn(page, "NEXT QUESTION →").click()
                btn(page, "RESULTS →").click()
                page.get_by_role("heading", name="Quiz Results").wait_for()
            btn(page, "FINISH NOW").click()
            page.get_by_role("heading", name="Quiz Results").wait_for()
            rows = result_rows(page)
            for index in range(2, 9):
                assert rows.nth(index - 1).get_by_text("SKIPPED", exact=True).is_visible(), (entry, index)
            body = submit_results(page).post_data_json
            assert server.proc.wait(timeout=15) == 0
        answers = {a["id"]: a for a in body["answers"]}
        assert (answers["q1"]["user_answer"], answers["q1"]["skipped"], answers["q1"]["correct"]) == ("2", False, True), entry
        for qid in [q["id"] for q in SPEC[1:]]:
            assert answers[qid]["skipped"] is True and answers[qid]["user_answer"] is None, (entry, qid)


@browser
def test_c28_post_body(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        play_scenario(page)
        keep_box(page, 2).uncheck()
        request = submit_results(page)
        assert request.url == server.base + "/results"
        body = request.post_data_json
        assert server.proc.wait(timeout=15) == 0
    assert set(body) == {"slug", "submitted_at", "answers"}
    assert body["slug"] == SLUG
    assert ISO_WITH_OFFSET.match(body["submitted_at"]), body["submitted_at"]
    assert [a["id"] for a in body["answers"]] == [q["id"] for q in SPEC]
    flags = dict(SCENARIO_KEEP, q2=False)
    for answer in body["answers"]:
        q = BY_ID[answer["id"]]
        assert set(answer) == ANSWER_KEYS, answer
        assert answer["skipped"] is (answer["id"] == "q5")
        assert answer["user_answer"] == (None if answer["id"] == "q5" else SCENARIO_ANSWER[answer["id"]])
        assert answer["guessed"] is (answer["id"] == "q4")
        assert answer["hint_used"] is (answer["id"] == "q6")
        if q["type"] == "mcq":
            assert answer["correct"] is (answer["id"] in ("q1", "q4", "q7", "q8")), answer
        else:
            assert answer["correct"] is None, answer
        assert answer["grader_note"] is None
        assert answer["flag"] == ("keep" if flags[answer["id"]] else "drop"), answer
    assert read_json(folder / "results.json") == body


@browser
def test_c29_server_closed_message(chrome, tmp_path):
    folder = page_study(tmp_path)
    with serving(folder) as server, browser_page(chrome) as page:
        page.goto(server.url)
        play_scenario(page)
        before = stored(page)
        server.proc.terminate()
        server.proc.wait(timeout=10)
        btn(page, "SUBMIT").click()
        page.get_by_text(f"Server closed. Run /quiz-me --resume {SLUG}", exact=True).wait_for()
        after = stored(page)
    assert after == before
    for typed in ("7 billion", "fine tuning", "jailbreak", "10 TB"):
        assert typed in after, typed


# --- S4: the local server ------------------------------------------------------------


def test_c30_bind_and_url(tmp_path):
    folder = page_study(tmp_path)
    held_port = first_free_port()
    expected = first_free_port(skip=(held_port,))
    with socket.socket() as held:
        held.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        held.bind(("127.0.0.1", held_port))
        held.listen()
        with serving(folder, timeout=3) as server:
            assert server.url == f"http://127.0.0.1:{expected}/quiz.html"
            listening = subprocess.run(["lsof", "-nP", "-a", "-p", str(server.proc.pid), "-iTCP", "-sTCP:LISTEN"], capture_output=True, text=True).stdout
            addresses = re.findall(r"TCP (\S+) \(LISTEN\)", listening)
            assert addresses == [f"127.0.0.1:{expected}"], listening
            assert server.proc.wait(timeout=10) == 2
            assert server.proc.stdout.read() == ""


def test_c31_opens_browser(tmp_path):
    folder = page_study(tmp_path)
    log = tmp_path / "browser.log"
    fake = tmp_path / "fake-browser"
    fake.write_text(f'#!/bin/sh\necho "$@" >> "{log}"\n', encoding="utf-8")
    fake.chmod(0o755)
    with serving(folder, env=base_env(BROWSER=str(fake)), open_browser=True) as server:
        deadline = time.monotonic() + 10
        while not log.exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        time.sleep(0.5)
        assert log.read_text("utf-8").splitlines() == [server.url]


def test_c32_serves_only_the_folder(tmp_path):
    folder = page_study(tmp_path)
    (tmp_path / "secret.txt").write_text("TOP-SECRET", encoding="utf-8")
    (folder / "sub").mkdir()
    (folder / "sub" / "note.txt").write_text("inside", encoding="utf-8")
    with serving(folder) as server:
        def get(path: str) -> tuple[int, bytes]:
            connection = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
            connection.request("GET", path)
            response = connection.getresponse()
            data = response.read()
            connection.close()
            return response.status, data

        assert get("/quiz.html")[0] == 200
        for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/sub/"):
            status, data = get(path)
            assert status == 404, (path, status)
            assert b"TOP-SECRET" not in data and b"note.txt" not in data, path


def test_c33_valid_post(tmp_path):
    folder = page_study(tmp_path)
    body = skipped_body(q1=("2", True, "drop"))
    with serving(folder) as server:
        status, _ = post_json(server.base, body)
        assert status == 200
        assert server.proc.wait(timeout=10) == 0
    assert read_json(folder / "results.json") == body


def test_c34_invalid_posts(tmp_path):
    folder = page_study(tmp_path)
    good = skipped_body()
    missing = json.loads(json.dumps(good))
    missing["answers"].pop()
    twice = json.loads(json.dumps(good))
    twice["answers"].append(dict(twice["answers"][0]))
    unknown = json.loads(json.dumps(good))
    unknown["answers"].append(dict(unknown["answers"][0], id="q99"))
    invalid = {
        "not JSON": b"{not json",
        "JSON array": b"[]",
        "slug of another folder": json.dumps(dict(good, slug="other-slug")).encode(),
        "answers not a list": json.dumps(dict(good, answers="all")).encode(),
        "one id missing": json.dumps(missing).encode(),
        "one id twice": json.dumps(twice).encode(),
        "one unknown id": json.dumps(unknown).encode(),
    }
    with serving(folder) as server:
        for name, data in invalid.items():
            status, reply = post_raw(server.base, data)
            assert status == 400, (name, status, reply)
            assert isinstance(reply.get("error"), str) and reply["error"].strip(), (name, reply)
            assert not (folder / "results.json").exists(), name
            assert server.proc.poll() is None, name
        assert post_json(server.base, good)[0] == 200
        assert server.proc.wait(timeout=10) == 0


def test_c35_timeout(tmp_path):
    folder = page_study(tmp_path)
    started = time.monotonic()
    with serving(folder, timeout=2) as server:
        assert server.proc.wait(timeout=10) == 2
    assert time.monotonic() - started < 6
    assert not (folder / "results.json").exists()
    assert "Exit 2 (timeout): print `Quiz not submitted. Run /quiz-me --resume <slug> to reopen it" in section(SKILL_MD, "### Step 6")


def test_c36_resume_regenerates_nothing(tmp_path):
    folder = page_study(tmp_path)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    out = preflight(tmp_path, "--resume", SLUG)
    assert out["resume"] is True
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
    (folder / "quiz.html").unlink()
    line = refused(run_preflight(tmp_path, "--resume", SLUG))
    assert line.startswith("nothing to resume"), line
    assert "- `resume: true`: jump to Step 5." in section(SKILL_MD, "### Step 1")


@browser
def test_c37_resume_restores_answers(chrome, tmp_path):
    folder = page_study(tmp_path)
    context = chrome.new_context(viewport={"width": 1280, "height": 900})
    with browser_page(chrome, context) as page:
        with serving(folder) as first:
            page.goto(first.url)
            answer_mcq(page, "2")
            btn(page, "NEXT QUESTION →").click()
            btn(page, "SKIP →").click()
            btn(page, "NEXT QUESTION →").click()
            page.get_by_role("textbox").fill("partial answer")
        with serving(folder) as second:
            assert second.base == first.base, "the new server must reuse the origin for this proof to mean anything"
            page.goto(second.url)
            page.get_by_text("QUESTION 3 OF 8", exact=True).wait_for()
            assert page.get_by_role("textbox").input_value() == "partial answer"
            btn(page, "← PREVIOUS").click()
            assert page.get_by_text("Skipped", exact=True).is_visible()
            btn(page, "← PREVIOUS").click()
            assert page.get_by_text("Correct!", exact=True).is_visible()
    context.close()


@browser
def test_c38_two_slugs_at_once(chrome, tmp_path):
    folders = {slug: page_study(tmp_path, slug) for slug in ("slug-a", "slug-b")}
    picks = {"slug-a": "2", "slug-b": "3"}
    context = chrome.new_context(viewport={"width": 1280, "height": 900})
    with serving(folders["slug-a"]) as server_a, serving(folders["slug-b"]) as server_b:
        servers = {"slug-a": server_a, "slug-b": server_b}
        assert server_a.port != server_b.port
        for slug, server in servers.items():
            with browser_page(chrome, context) as page:
                page.goto(server.url)
                answer_mcq(page, picks[slug])
                keys = page.evaluate("() => Object.keys(localStorage)")
                assert keys == [f"quiz:{slug}"], (slug, keys)
                btn(page, "FINISH NOW").click()
                submit_results(page)
                assert server.proc.wait(timeout=15) == 0
    context.close()
    for slug, folder in folders.items():
        results = read_json(folder / "results.json")
        assert results["slug"] == slug
        assert results["answers"][0]["user_answer"] == picks[slug]


def test_c39_same_slug_first_post_wins(tmp_path):
    folder = page_study(tmp_path)
    first_body = skipped_body(q1=("2", True, "drop"))
    second_body = skipped_body(q1=("1", False, "keep"))
    with serving(folder) as first, serving(folder) as second:
        assert first.port != second.port
        assert post_json(first.base, first_body)[0] == 200
        assert first.proc.wait(timeout=10) == 0
        written = (folder / "results.json").read_bytes()
        assert second.proc.poll() is None
        status, reply = post_json(second.base, second_body)
        assert status == 400, (status, reply)
        assert (folder / "results.json").read_bytes() == written
        time.sleep(0.3)
        assert second.proc.poll() is None
    assert read_json(folder / "results.json") == first_body


def test_c57_serve_step_timeout_and_background():
    step5 = section(SKILL_MD, "### Step 5")
    assert "${CLAUDE_SKILL_DIR}/scripts/serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200\n" in step5
    assert "Use the Bash tool with `run_in_background: true`." in step5


def test_c40_server_copies_identical():
    assert filecmp.cmp(SERVE, ANKI_SERVE, shallow=False)


# --- S5: grading and report --------------------------------------------------------------


def graded_study(root: Path, flags: dict | None = None) -> Path:
    folder = make_study(root)
    write_questions(folder, questions_doc())
    flags = flags or {"q1": "drop", "q2": "keep", "q3": "keep", "q4": "keep", "q5": "keep", "q6": "keep", "q7": "drop", "q8": "drop"}
    answered = {"q1": ("2", True), "q2": ("7 billion", False), "q3": ("fine tuning", None), "q4": ("6,000", True), "q7": ("Code", True), "q8": ("10 TB", True)}
    body = skipped_body(**{qid: (*value, flags[qid]) for qid, value in answered.items()})
    for answer in body["answers"]:
        answer["flag"] = flags[answer["id"]]
    body["answers"][3]["guessed"] = True
    write_json(folder / "results.json", body)
    return folder


Q3_GRADE = json.dumps([{"id": "q3", "correct": True, "grader_note": "Matches the accepted 'Finetuning'."}])


def test_c41_grades_written(tmp_path):
    folder = graded_study(tmp_path)
    before = {a["id"]: a for a in read_json(folder / "results.json")["answers"]}
    out = ok(run(REPORT, str(folder), "--grades", "-", stdin=Q3_GRADE))
    after = {a["id"]: a for a in read_json(folder / "results.json")["answers"]}
    assert (after["q3"]["correct"], after["q3"]["grader_note"]) == (True, "Matches the accepted 'Finetuning'.")
    assert (after["q6"]["correct"], after["q6"]["grader_note"]) == (False, "Skipped.")
    for qid in ("q1", "q2", "q4", "q5", "q7", "q8"):
        assert after[qid] == before[qid], qid
    assert out.splitlines()[0] == "Score: 5 / 8"
    wrong = graded_study(tmp_path / "wrong")
    grade = json.dumps([{"id": "q3", "correct": False, "grader_note": "Pretraining is not fine-tuning."}])
    out = ok(run(REPORT, str(wrong), "--grades", "-", stdin=grade))
    q3 = next(a for a in read_json(wrong / "results.json")["answers"] if a["id"] == "q3")
    assert (q3["correct"], q3["grader_note"]) == (False, "Pretraining is not fine-tuning.")
    assert out.splitlines()[0] == "Score: 4 / 8"


def test_c42_gap_list(tmp_path):
    folder = graded_study(tmp_path)
    lines = ok(run(REPORT, str(folder), "--grades", "-", stdin=Q3_GRADE)).splitlines()
    labels = {q["id"]: q["source_ref"]["label"] for q in questions_doc()["questions"]}
    keep = ["q2", "q3", "q4", "q5", "q6"]
    assert lines[1:] == [f"Gap list ({len(keep)} keep):"] + [f"{qid} {labels[qid]} — {BY_ID[qid]['prompt']}" for qid in keep]


def test_c43_missing_grade_refused(tmp_path):
    folder = graded_study(tmp_path)
    before = (folder / "results.json").read_bytes()
    line = refused(run(REPORT, str(folder), "--grades", "-", stdin="[]"))
    assert "q3" in line, line
    assert (folder / "results.json").read_bytes() == before
    empty_note = json.dumps([{"id": "q3", "correct": True, "grader_note": " "}])
    line = refused(run(REPORT, str(folder), "--grades", "-", stdin=empty_note))
    assert "q3" in line, line
    assert (folder / "results.json").read_bytes() == before


def test_c44_grading_step():
    step7 = section(SKILL_MD, "### Step 7")
    assert "For every answer whose question is `free` and that is not skipped, judge `user_answer` against `answer` and `accept` with the grading rules at the end of `references/question-rules.md`" in step7
    assert "Show that output to the user as printed." in step7
    grading = section(RULES, "## Grading free answers", "## ")
    assert "`grader_note` is one sentence: what matched, or what is missing. Never empty." in grading


def test_c45_offer_next_step(tmp_path):
    folder = graded_study(tmp_path, flags={q["id"]: "drop" for q in SPEC})
    lines = ok(run(REPORT, str(folder), "--grades", "-", stdin=Q3_GRADE)).splitlines()
    assert lines[1:] == ["Gap list: nothing to card (every answer is flagged drop)."]
    step8 = section(SKILL_MD, "### Step 8", "## ")
    assert "- `Gap list: nothing to card`: the report already says so. Stop without asking." in step8
    assert "- Gap list non-empty: ask exactly one yes/no question with AskUserQuestion: run `/anki-cards <slug>` now?" in step8


# --- S6: skill files, contracts, install, README ---------------------------------------------


def test_c46_skill_frontmatter():
    data, raw_lines, _ = frontmatter(SKILL_MD)
    assert data["name"] == "quiz-me"
    assert data["argument-hint"] == "<url | file | slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]"
    assert data["allowed-tools"] == "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)"
    assert data["license"] == "MIT"
    assert isinstance(data["metadata"]["author"], str) and data["metadata"]["author"].strip()
    assert str(data["metadata"]["version"]) == "1.0.0"
    description = data["description"]
    assert isinstance(description, str) and "\n" not in description and len(description) <= 1024
    at = next(i for i, line in enumerate(raw_lines) if line.startswith("description:"))
    assert re.match(r"^[a-z-]+:", raw_lines[at + 1]), "description must fit on one line"
    for phrase in ("quiz me", "test me on this", "check what I remember"):
        assert phrase in description, phrase
    assert data.get("disable-model-invocation", False) is not True
    assert data.get("user-invocable", True) is not False


def test_c47_validate_skill():
    _, _, body = frontmatter(SKILL_MD)
    assert len(body) <= 500, len(body)
    assert VALIDATE_SKILL.is_file(), VALIDATE_SKILL
    proc = subprocess.run([sys.executable, str(VALIDATE_SKILL), str(SKILL)], capture_output=True, text=True)
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_c48_contracts_file():
    design = json_blocks(DESIGN.read_text("utf-8"))
    contracts_text = CONTRACTS.read_text("utf-8")
    contracts = json_blocks(contracts_text)
    for key in ("source_type", "questions", "answers"):
        assert block_with(contracts, key) == block_with(design, key), key
    assert "`[mm:ss](https://youtu.be/<id>?t=<seconds>)`" in contracts_text
    assert "`<!-- p.N -->`" in contracts_text
    assert "the heading text is the anchor" in contracts_text


def test_c49_question_rules():
    text = RULES.read_text("utf-8").lower()
    for phrase in (
        "70% multiple choice (`mcq`), 30% free response (`free`)",
        "one fact per question",
        "distractors are plausible",
        "`hint` is non-empty",
        "`accept` is a non-empty list",
        "every question carries `source_ref`",
        "15 questions by default; 8 when `meta.json.words` is under 1,500",
        "the language of the source, unless `--lang xx` was passed",
    ):
        assert phrase in text, phrase


def repo_skills() -> list[str]:
    return sorted(p.name for p in (REPO / "skills").iterdir() if (p / "SKILL.md").is_file())


def link_state(dest: Path) -> dict:
    return {p.name: (os.readlink(p) if p.is_symlink() else None, p.lstat().st_ino, p.lstat().st_mtime_ns) for p in dest.iterdir()}


def test_c50_install_links(tmp_path):
    ok(run_install(tmp_path))
    dest = tmp_path / ".claude" / "skills"
    assert sorted(p.name for p in dest.iterdir()) == repo_skills()
    for name in repo_skills():
        link = dest / name
        assert link.is_symlink(), name
        assert Path(os.readlink(link)).resolve() == (REPO / "skills" / name).resolve(), name


def test_c51_install_twice(tmp_path):
    ok(run_install(tmp_path))
    dest = tmp_path / ".claude" / "skills"
    before = link_state(dest)
    time.sleep(0.05)
    ok(run_install(tmp_path))
    assert link_state(dest) == before


def test_c52_uninstall_only_own_links(tmp_path):
    ok(run_install(tmp_path))
    dest = tmp_path / ".claude" / "skills"
    elsewhere = tmp_path / "elsewhere" / "ingest-source"
    elsewhere.mkdir(parents=True)
    (dest / "ingest-source").unlink()
    (dest / "ingest-source").symlink_to(elsewhere)
    (dest / "unrelated").mkdir()
    ok(run_install(tmp_path, "--uninstall"))
    for name in repo_skills():
        if name != "ingest-source":
            assert not (dest / name).is_symlink() and not (dest / name).exists(), name
    assert os.readlink(dest / "ingest-source") == str(elsewhere)
    assert (dest / "unrelated").is_dir()


def test_c53_real_directory_untouched(tmp_path):
    dest = tmp_path / ".claude" / "skills"
    real = dest / "quiz-me"
    real.mkdir(parents=True)
    (real / "SKILL.md").write_text("mine", encoding="utf-8")
    for args in ((), ("--uninstall",)):
        proc = run_install(tmp_path, *args)
        assert proc.returncode == 0, (args, proc.stderr)
        assert str(real) in proc.stderr, (args, proc.stderr)
        assert real.is_dir() and not real.is_symlink()
        assert [p.name for p in real.iterdir()] == ["SKILL.md"] and (real / "SKILL.md").read_text("utf-8") == "mine"


def test_c54_readme_flow():
    flow = section(README, "## Flow", "## ")
    lines = [line for line in flow.splitlines()[1:] if line.strip()]
    assert 0 < len(lines) <= 10, lines


def test_c55_readme_prerequisites():
    prerequisites = section(README, "## Prerequisites", "## ")
    for needed in ("`uv`", "`defuddle`", "Anki", "AnkiConnect", "2055492159"):
        assert needed in prerequisites, needed


def test_c56_readme_commands():
    readme = README.read_text("utf-8").replace("\\|", "|")
    for name in ("ingest-source", "quiz-me", "anki-cards"):
        data, _, _ = frontmatter(REPO / "skills" / name / "SKILL.md")
        assert f"/{name} {data['argument-hint']}" in readme, name


if __name__ == "__main__":
    markers = "markers=browser: drives the system Google Chrome through Playwright"
    options = ["-v", "-p", "no:cacheprovider", "-o", markers]
    sys.exit(pytest.main([*options, __file__, *sys.argv[1:]]))
