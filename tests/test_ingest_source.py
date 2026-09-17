#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pytest", "pyyaml", "pymupdf", "youtube-transcript-api", "yt-dlp"]
# ///
"""Proofs for .checks/ingest-source.md, one test per check.

    uv run --script tests/test_ingest_source.py                # every proof
    uv run --script tests/test_ingest_source.py -k test_c07    # one proof
    uv run --script tests/test_ingest_source.py -m "not network"

Tests marked `network` reach YouTube or docs.astral.sh.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.dont_write_bytecode = True

REPO = Path(__file__).resolve().parent.parent
SKILL = REPO / "skills" / "ingest-source"
INGEST_PY = SKILL / "scripts" / "ingest.py"
INGEST_SH = SKILL / "scripts" / "ingest.sh"
QUIZ_ME_SKILL = REPO / "skills" / "quiz-me" / "SKILL.md"
VALIDATE_SKILL = Path.home() / ".claude" / "skills" / "skill-architect" / "scripts" / "validate_skill.py"

VIDEO_ID = "zjkBMFhNj_g"
VIDEO_URL = f"https://youtu.be/{VIDEO_ID}"
WEB_URL = "https://docs.astral.sh/uv/"
NO_TEXT_LINE = re.compile(r"^no text: .+\. Save the text as \.md and run /quiz-me file\.md$")
ISO_WITH_OFFSET = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?([+-]\d{2}:\d{2}|Z)$")
YT_ANCHOR = re.compile(r"\[(\d{2,}:\d{2})\]\(https://youtu\.be/([A-Za-z0-9_-]{11})\?t=(\d+)\)")
HEADING = re.compile(r"^#{1,2}[ \t]+(.+?)[ \t]*#*[ \t]*$")

network = pytest.mark.network


def load_ingest():
    spec = importlib.util.spec_from_file_location("ingest", INGEST_PY)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


ingest = load_ingest()


# --- helpers ---------------------------------------------------------------


def mmss(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def words(n: int, prefix: str = "word") -> str:
    return " ".join(f"{prefix}{i}" for i in range(1, n + 1))


def write_md(path: Path, title: str | None, body_words: int = 150, extra: str = "") -> Path:
    head = f"# {title}\n\n" if title else ""
    path.write_text(head + words(body_words) + "\n" + extra, encoding="utf-8")
    return path


def write_pdf(path: Path, pages: int, title: str | None = None, text: bool = True) -> Path:
    import pymupdf

    doc = pymupdf.open()
    for n in range(1, pages + 1):
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), f"Page {n} " + words(9, f"p{n}w"))
    if title:
        doc.set_metadata({"title": title})
    doc.save(path)
    return path


def markdown_headings(text: str) -> list[str]:
    """`#` and `##` heading texts outside code fences, in order."""
    found, in_fence = [], False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and (match := HEADING.match(line)):
            found.append(match.group(1).strip())
    return found


def base_env(**overrides: str | None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "STUDY_DIR"}
    env.update({k: v for k, v in overrides.items() if v is not None})
    return env


def run_py(*args: str, study: Path | None = None, env: dict | None = None) -> subprocess.CompletedProcess:
    env = env if env is not None else base_env(STUDY_DIR=str(study) if study else None)
    return subprocess.run([sys.executable, str(INGEST_PY), *args], capture_output=True, text=True, env=env)


def run_sh(*args: str, env: dict) -> subprocess.CompletedProcess:
    return subprocess.run([str(INGEST_SH), *args], capture_output=True, text=True, env=env)


def ok(proc: subprocess.CompletedProcess) -> str:
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def refused(proc: subprocess.CompletedProcess, code: int) -> str:
    """The single stderr line of a run that must fail with `code` and print nothing on stdout."""
    assert proc.returncode == code, (proc.returncode, proc.stderr)
    assert proc.stdout == "", proc.stdout
    lines = proc.stderr.splitlines()
    assert len(lines) == 1, proc.stderr
    return lines[0]


def ingested(study: Path, slug: str) -> tuple[dict, str]:
    folder = study / slug
    return json.loads((folder / "meta.json").read_text("utf-8")), (folder / "content.md").read_text("utf-8")


def quizme_step(number: int) -> str:
    text = QUIZ_ME_SKILL.read_text("utf-8")
    start = text.index(f"### Step {number}")
    end = text.find("\n### ", start + 1)
    return text[start : end if end != -1 else None]


def skill_frontmatter() -> tuple[dict, str, list[str]]:
    text = (SKILL / "SKILL.md").read_text("utf-8")
    assert text.startswith("---\n")
    end = text.index("\n---\n", 4)
    raw = text[4:end]
    return yaml.safe_load(raw), raw, text[end + 5 :].splitlines()


# --- session fixtures (network) ---------------------------------------------


@pytest.fixture(scope="session")
def youtube_study(tmp_path_factory) -> tuple[Path, str]:
    study = tmp_path_factory.mktemp("youtube")
    return study, ok(run_py(VIDEO_URL, study=study))


@pytest.fixture(scope="session")
def youtube_expected():
    """Title, chapters and transcript of the spike video, fetched independently of ingest.py."""
    import yt_dlp
    from youtube_transcript_api import YouTubeTranscriptApi

    options = {"quiet": True, "no_warnings": True, "skip_download": True, "noplaylist": True}
    with yt_dlp.YoutubeDL(options) as ydl:
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={VIDEO_ID}", download=False)
    fetched = YouTubeTranscriptApi().list(VIDEO_ID).find_transcript(["en"]).fetch()
    return info, fetched


@pytest.fixture(scope="session")
def web_study(tmp_path_factory) -> tuple[Path, str]:
    study = tmp_path_factory.mktemp("web")
    return study, ok(run_py(WEB_URL, study=study))


@pytest.fixture(scope="session")
def web_expected() -> dict:
    run = subprocess.run(["defuddle", "parse", WEB_URL, "--markdown", "--json"], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    return json.loads(run.stdout)


# --- S1: a study folder from any source ------------------------------------


def test_c01_default_study_dir(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    source = write_md(tmp_path / "notes.md", "Default study dir")
    proc = run_py(str(source), env=base_env(HOME=str(home)))
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.splitlines() == ["default-study-dir"]
    folder = home / "study" / "default-study-dir"
    assert (folder / "content.md").is_file()
    assert (folder / "meta.json").is_file()


def test_c02_dir_precedence(tmp_path):
    home, by_env, by_flag = (tmp_path / name for name in ("home", "env", "flag"))
    home.mkdir()
    source = write_md(tmp_path / "notes.md", "Precedence")

    ok(run_py(str(source), "--dir", str(by_flag), env=base_env(HOME=str(home), STUDY_DIR=str(by_env))))
    assert (by_flag / "precedence" / "meta.json").is_file()
    assert not by_env.exists()
    assert not (home / "study").exists()

    ok(run_py(str(source), env=base_env(HOME=str(home), STUDY_DIR=str(by_env))))
    assert (by_env / "precedence" / "meta.json").is_file()
    assert not (home / "study").exists()

    ok(run_py(str(source), env=base_env(HOME=str(home))))
    assert (home / "study" / "precedence" / "meta.json").is_file()


def test_c03_meta_contract(tmp_path):
    study = tmp_path / "study"
    source = write_md(tmp_path / "contract.md", "Meta contract", extra="\n## Second\n\ntext\n\n## Third\n\ntext\n")
    slug = ok(run_py(str(source), study=study))
    meta, content = ingested(study, slug)
    assert set(meta) == {"slug", "source_type", "source", "title", "lang", "fetched_at", "words", "outline", "anki"}
    assert meta["slug"] == slug == (study / slug).name
    assert meta["source_type"] in ("youtube", "web", "pdf", "markdown")
    assert meta["source"] == str(source.resolve())
    assert meta["title"] == "Meta contract"
    assert isinstance(meta["lang"], str) and meta["lang"]
    assert ISO_WITH_OFFSET.match(meta["fetched_at"]), meta["fetched_at"]
    assert meta["words"] == len(content.split())
    assert [item["id"] for item in meta["outline"]] == ["s1", "s2", "s3"]
    assert all(set(item) == {"id", "title", "anchor"} for item in meta["outline"])
    assert meta["anki"] == {"deck": "Learn"}
    assert "duration_s" not in meta


@pytest.mark.parametrize(
    ("title", "slug"),
    [
        ("Ação: Ünïcode & Punctuation!!!  Test", "acao-unicode-punctuation-test"),
        (" ".join(["word"] * 30), "-".join(["word"] * 12)),
    ],
)
def test_c04_slug_rule(tmp_path, title, slug):
    study = tmp_path / "study"
    printed = ok(run_py(str(write_md(tmp_path / "source.md", title)), study=study))
    assert printed == slug
    assert len(printed) <= 60
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", printed)
    assert (study / printed / "meta.json").is_file()


def test_c05_collision_suffix(tmp_path):
    study = tmp_path / "study"
    sources = []
    for n in (1, 2, 3):
        folder = tmp_path / f"copy{n}"
        folder.mkdir()
        sources.append(write_md(folder / "same.md", "Same Title", 100 + n))
    first = ok(run_py(str(sources[0]), study=study))
    snapshot = {p.name: p.read_bytes() for p in (study / first).iterdir()}
    second = ok(run_py(str(sources[1]), study=study))
    third = ok(run_py(str(sources[2]), study=study))
    assert [first, second, third] == ["same-title", "same-title-2", "same-title-3"]
    assert {p.name: p.read_bytes() for p in (study / first).iterdir()} == snapshot
    assert json.loads((study / third / "meta.json").read_text())["source"] == str(sources[2].resolve())


def test_c06_reingest_reuses_folder(tmp_path):
    study = tmp_path / "study"
    source = write_md(tmp_path / "again.md", "Re-ingest", 120)
    slug = ok(run_py(str(source), study=study))
    folder = study / slug
    others = {"cards.json": b'{"cards": []}\n', "results.json": b"{}\n", "quiz.html": b"<html></html>"}
    for name, data in others.items():
        (folder / name).write_bytes(data)
    before = {name: (folder / name).read_bytes() for name in ("content.md", "meta.json")}

    write_md(source, "Re-ingest", 140)
    assert ok(run_py(str(source), study=study)) == slug
    assert [p.name for p in study.iterdir()] == [slug]
    meta, content = ingested(study, slug)
    assert content == source.read_text("utf-8") != before["content.md"].decode()
    assert (folder / "meta.json").read_bytes() != before["meta.json"]
    assert meta["words"] == len(content.split())
    for name, data in others.items():
        assert (folder / name).read_bytes() == data, name


def test_reingest_keeps_anki_block(tmp_path):
    study = tmp_path / "study"
    source = write_md(tmp_path / "deck.md", "Deck memory")
    slug = ok(run_py(str(source), study=study))
    meta_path = study / slug / "meta.json"
    meta = json.loads(meta_path.read_text())
    meta["anki"] = {"deck": "Chosen::Later"}
    meta_path.write_text(json.dumps(meta))
    assert ok(run_py(str(source), study=study)) == slug
    assert json.loads(meta_path.read_text())["anki"] == {"deck": "Chosen::Later"}


# --- S2: YouTube -----------------------------------------------------------


@network
def test_c07_youtube_meta(youtube_study, youtube_expected):
    study, slug = youtube_study
    info, fetched = youtube_expected
    meta, content = ingested(study, slug)
    first, second = [line for line in content.splitlines() if line.strip()][:2]
    assert first == f"# {info['title']}"
    assert second == f"Source: {VIDEO_URL}"
    assert meta["source_type"] == "youtube"
    assert meta["source"] == VIDEO_URL
    assert meta["title"] == info["title"]
    assert meta["lang"] == fetched.language_code
    last = fetched.to_raw_data()[-1]
    assert meta["duration_s"] == round(last["start"] + last["duration"])


@network
def test_c08_youtube_outline_chapters(youtube_study, youtube_expected):
    study, slug = youtube_study
    info, _ = youtube_expected
    meta, _ = ingested(study, slug)
    chapters = info["chapters"]
    assert len(chapters) > 1
    assert meta["outline"] == [
        {"id": f"s{i}", "title": c["title"], "anchor": mmss(int(c["start_time"]))} for i, c in enumerate(chapters, 1)
    ]


@network
def test_c09_youtube_anchors(youtube_study, youtube_expected):
    study, slug = youtube_study
    info, _ = youtube_expected
    _, content = ingested(study, slug)
    anchors = [(m.group(1), m.group(2), int(m.group(3))) for m in YT_ANCHOR.finditer(content)]
    assert anchors
    for label, video_id, seconds in anchors:
        assert video_id == VIDEO_ID
        assert label == mmss(seconds)
    lines = content.splitlines()
    for chapter in info["chapters"]:
        start = int(chapter["start_time"])
        anchor = f"[{mmss(start)}]({VIDEO_URL}?t={start}) "
        assert any(line.startswith(anchor) and line[len(anchor) :].strip() for line in lines), anchor
    seconds = [a[2] for a in anchors]
    assert seconds == sorted(seconds)
    assert max(b - a for a, b in zip(seconds, seconds[1:])) <= 60


def test_c10_youtube_without_chapters(monkeypatch):
    segments = [{"text": f"w{t} a b", "start": float(t), "duration": 2.0} for t in range(0, 1500, 2)]
    monkeypatch.setattr(ingest, "youtube_info", lambda video_id: {"title": "No chapters", "language": "en"})
    monkeypatch.setattr(ingest, "fetch_transcript", lambda video_id, declared_lang: (segments, "en"))
    doc = ingest.youtube_doc("https://youtu.be/abcdefghijk")
    assert doc.outline == [
        {"id": "s1", "title": "00:00", "anchor": "00:00"},
        {"id": "s2", "title": "10:00", "anchor": "10:00"},
        {"id": "s3", "title": "20:00", "anchor": "20:00"},
    ]
    for item in doc.outline:
        minutes, secs = item["anchor"].split(":")
        assert f"[{item['anchor']}](https://youtu.be/abcdefghijk?t={int(minutes) * 60 + int(secs)})" in doc.content


@network
def test_youtube_url_forms_share_folder(youtube_study):
    study, slug = youtube_study
    assert ok(run_py(f"https://www.youtube.com/watch?v={VIDEO_ID}", study=study)) == slug
    assert [p.name for p in study.iterdir()] == [slug]


@pytest.mark.parametrize(
    ("url", "video_id"),
    [
        ("https://youtu.be/zjkBMFhNj_g", "zjkBMFhNj_g"),
        ("https://www.youtube.com/watch?v=zjkBMFhNj_g&t=30s", "zjkBMFhNj_g"),
        ("https://m.youtube.com/watch?v=zjkBMFhNj_g", "zjkBMFhNj_g"),
        ("https://www.youtube.com/shorts/zjkBMFhNj_g", "zjkBMFhNj_g"),
        ("https://www.youtube.com/live/zjkBMFhNj_g", "zjkBMFhNj_g"),
        ("https://www.youtube.com/embed/zjkBMFhNj_g", "zjkBMFhNj_g"),
        ("https://www.youtube.com/", None),
        ("https://www.youtube.com/watch?v=short", None),
    ],
)
def test_youtube_id_forms(url, video_id):
    assert ingest.youtube_id(url) == video_id


# --- S3: web ---------------------------------------------------------------


@network
def test_c11_web_defuddle(web_study, web_expected):
    study, slug = web_study
    meta, content = ingested(study, slug)
    assert content.strip() == web_expected["content"].strip()
    assert meta["title"] == web_expected["title"]
    assert meta["lang"] == web_expected["language"]
    assert meta["source"] == WEB_URL


@network
def test_c12_web_outline(web_study, web_expected):
    study, slug = web_study
    meta, _ = ingested(study, slug)
    headings = markdown_headings(web_expected["content"])
    assert headings
    assert meta["outline"] == [{"id": f"s{i}", "title": h, "anchor": h} for i, h in enumerate(headings, 1)]
    assert meta["source_type"] == "web"
    assert "duration_s" not in meta


@network
def test_web_fetch_failure(tmp_path):
    study = tmp_path / "study"
    line = refused(run_py("https://nonexistent.invalid/article", study=study), 3)
    assert NO_TEXT_LINE.match(line), line
    assert not study.exists()


# --- S4: PDF, Markdown and text --------------------------------------------


def test_c13_pdf_pages_outline(tmp_path):
    study = tmp_path / "study"
    source = write_pdf(tmp_path / "paper.pdf", 23, title="Fixture Paper")
    slug = ok(run_py(str(source), study=study))
    meta, content = ingested(study, slug)
    for n in range(1, 24):
        assert f"<!-- p.{n} -->\nPage {n} " in content, n
    assert [int(m.group(1)) for m in re.finditer(r"<!-- p\.(\d+) -->", content)] == list(range(1, 24))
    assert meta["outline"] == [
        {"id": "s1", "title": "Pages 1-10", "anchor": "p.1"},
        {"id": "s2", "title": "Pages 11-20", "anchor": "p.11"},
        {"id": "s3", "title": "Pages 21-23", "anchor": "p.21"},
    ]
    assert meta["title"] == "Fixture Paper"
    assert meta["source_type"] == "pdf"
    assert meta["source"] == str(source.resolve())


def test_c14_pdf_title_stem(tmp_path):
    study = tmp_path / "study"
    source = write_pdf(tmp_path / "untitled-scan-notes.pdf", 12)
    slug = ok(run_py(str(source), study=study))
    meta, _ = ingested(study, slug)
    assert meta["title"] == "untitled-scan-notes"
    assert slug == "untitled-scan-notes"


def test_c15_markdown_verbatim(tmp_path):
    study = tmp_path / "study"
    text = (
        "# Verbatim Notes  \n\n" + words(60) + "\r\n\n## Second part\n\n" + words(50)
        + "\n\n### Deeper\n\n```\n# not a heading\n```\n\n## Third part   \n\ntail without newline"
    )
    source = tmp_path / "verbatim.md"
    source.write_bytes(text.encode("utf-8"))
    slug = ok(run_py(str(source), study=study))
    meta, _ = ingested(study, slug)
    assert (study / slug / "content.md").read_bytes() == text.encode("utf-8")
    assert meta["outline"] == [
        {"id": "s1", "title": "Verbatim Notes", "anchor": "Verbatim Notes"},
        {"id": "s2", "title": "Second part", "anchor": "Second part"},
        {"id": "s3", "title": "Third part", "anchor": "Third part"},
    ]
    assert meta["title"] == "Verbatim Notes"
    assert meta["source_type"] == "markdown"


def test_c16_text_and_headless_markdown(tmp_path):
    study = tmp_path / "study"
    headless = tmp_path / "loose-notes.md"
    headless.write_text("## only a level-two heading\n\n" + words(120) + "\n", encoding="utf-8")
    slug = ok(run_py(str(headless), study=study))
    meta, _ = ingested(study, slug)
    assert meta["title"] == "loose-notes"
    assert meta["outline"] == [{"id": "s1", "title": "only a level-two heading", "anchor": "only a level-two heading"}]

    plain = tmp_path / "plain-text.txt"
    data = ("# looks like a heading\n" + words(110) + "\n").encode("utf-8")
    plain.write_bytes(data)
    slug = ok(run_py(str(plain), study=study))
    meta, _ = ingested(study, slug)
    assert (study / slug / "content.md").read_bytes() == data
    assert meta["outline"] == []
    assert meta["title"] == "plain-text"
    assert meta["source_type"] == "markdown"


# --- S5: empty and failed sources ------------------------------------------


@pytest.mark.parametrize("captions", ["disabled", "absent"])
def test_c17_no_captions(monkeypatch, capsys, tmp_path, captions):
    import youtube_transcript_api as yta

    study = tmp_path / "study"
    monkeypatch.setenv("STUDY_DIR", str(study))
    monkeypatch.setattr(sys, "argv", ["ingest.py", "https://youtu.be/abcdefghijk"])
    monkeypatch.setattr(ingest, "youtube_info", lambda video_id: {"title": "Silent video", "language": "en"})

    def fake_list(self, video_id):
        if captions == "disabled":
            raise yta.TranscriptsDisabled(video_id)
        return []

    monkeypatch.setattr(yta.YouTubeTranscriptApi, "list", fake_list)
    with pytest.raises(SystemExit) as exit_info:
        ingest.main()
    assert exit_info.value.code == 3
    captured = capsys.readouterr()
    assert captured.out == ""
    assert len(captured.err.splitlines()) == 1
    assert NO_TEXT_LINE.match(captured.err.splitlines()[0]), captured.err
    assert not study.exists()


@network
def test_c17_unavailable_video(tmp_path):
    study = tmp_path / "study"
    line = refused(run_py("https://youtu.be/aaaaaaaaaaa", study=study), 3)
    assert NO_TEXT_LINE.match(line), line
    assert not study.exists()


def test_c18_short_text(tmp_path):
    study = tmp_path / "study"
    short = tmp_path / "short.txt"
    short.write_text(words(99) + "\n", encoding="utf-8")
    line = refused(run_py(str(short), study=study), 3)
    assert NO_TEXT_LINE.match(line), line
    assert not study.exists()

    enough = tmp_path / "enough.txt"
    enough.write_text(words(100) + "\n", encoding="utf-8")
    assert ok(run_py(str(enough), study=study)) == "enough"


def test_c19_scanned_pdf(tmp_path):
    study = tmp_path / "study"
    source = write_pdf(tmp_path / "scan.pdf", 3, text=False)
    line = refused(run_py(str(source), study=study), 3)
    assert NO_TEXT_LINE.match(line), line
    assert not study.exists()


def test_c20_missing_defuddle(tmp_path):
    study = tmp_path / "study"
    empty_path = tmp_path / "bin"
    empty_path.mkdir()
    proc = run_py("https://example.com/article", env=base_env(STUDY_DIR=str(study), PATH=str(empty_path)))
    line = refused(proc, 4)
    assert "defuddle" in line
    assert "npm install -g defuddle" in line
    assert not study.exists()


def test_c21_missing_uv(tmp_path):
    study = tmp_path / "study"
    without_uv = tmp_path / "bin"
    without_uv.mkdir()
    for tool in ("dirname", "pwd"):
        if found := shutil.which(tool):
            (without_uv / tool).symlink_to(found)
    source = write_md(tmp_path / "notes.md", "Needs uv")
    proc = run_sh(str(source), env=base_env(STUDY_DIR=str(study), PATH=str(without_uv)))
    line = refused(proc, 4)
    assert re.search(r"\buv\b", line)
    assert "astral.sh/uv/install.sh" in line
    assert not study.exists()


@pytest.mark.parametrize(
    "case", ["bare word", "missing file", "docx", "unknown flag", "no argument", "youtube without id"]
)
def test_c22_bad_argument(tmp_path, case):
    study = tmp_path / "study"
    docx = tmp_path / "notes.docx"
    docx.write_bytes(b"PK\x03\x04")
    md = write_md(tmp_path / "notes.md", "Fine")
    args = {
        "bare word": ["notes"],
        "missing file": [str(tmp_path / "missing.md")],
        "docx": [str(docx)],
        "unknown flag": ["--frobnicate", str(md)],
        "no argument": [],
        "youtube without id": ["https://www.youtube.com/"],
    }[case]
    line = refused(run_py(*args, study=study), 2)
    assert "<url | file.pdf | file.md" in line
    assert "--dir <study dir>" in line
    assert not study.exists()


# --- S6: quiz-me takes raw sources -----------------------------------------


def test_c23_quizme_step0_ingest():
    text = QUIZ_ME_SKILL.read_text("utf-8")
    assert text.index("### Step 0") < text.index("### Step 1: Preflight")
    step0 = quizme_step(0)
    for needle in ("http://", "https://", ".pdf", ".md", ".txt", "`ingest-source` skill", "slug"):
        assert needle in step0, needle
    assert re.search(r"slug.*every step below", step0, re.S)


def test_c24_quizme_stops_on_ingest_failure():
    step0 = quizme_step(0)
    assert "2, 3 or 4" in step0
    assert "stderr" in step0
    assert "stop" in step0
    assert "questions.json" in step0


# --- S7: skill files -------------------------------------------------------


def test_c25_skill_frontmatter():
    data, raw, _ = skill_frontmatter()
    assert data["name"] == "ingest-source"
    assert data["argument-hint"] == "<url | file.pdf | file.md> [--dir <study dir>]"
    assert data["allowed-tools"] == "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)"
    assert data["license"]
    assert data["metadata"]["author"]
    assert data["metadata"]["version"] == "1.0.0"
    description_lines = [line for line in raw.splitlines() if line.startswith("description:")]
    assert len(description_lines) == 1
    description = data["description"]
    assert description == description_lines[0][len("description:") :].strip()
    assert "\n" not in description
    assert len(description) <= 1024
    for phrase in ("ingest", "fetch the transcript", "extract this article", "normalize this source"):
        assert phrase in description, phrase


def test_c26_validate_skill():
    _, _, body = skill_frontmatter()
    assert len(body) <= 500
    assert VALIDATE_SKILL.is_file(), VALIDATE_SKILL
    run = subprocess.run([sys.executable, str(VALIDATE_SKILL), str(SKILL)], capture_output=True, text=True)
    assert run.returncode == 0, run.stdout + run.stderr


def test_c27_anchors_reference():
    text = (SKILL / "references" / "anchors.md").read_text("utf-8")
    sections = {}
    for name in ("youtube", "web", "pdf", "markdown"):
        start = text.index(f"\n## {name}\n")
        end = text.find("\n## ", start + 1)
        sections[name] = text[start : end if end != -1 else None]
        assert "```" in sections[name], name
    assert "chapter" in sections["youtube"] and "60 s" in sections["youtube"]
    assert "<!-- p.N -->" in sections["pdf"]
    assert "`#`" in sections["web"] and "`##`" in sections["web"]
    assert "outline: []" in sections["markdown"]


def test_c28_pep723_block():
    source = INGEST_PY.read_text("utf-8")
    lines = source.splitlines()
    if lines[0].startswith("#!"):
        lines = lines[1:]
    assert lines[0] == "# /// script"
    close = lines.index("# ///")
    block = "\n".join(line[2:] for line in lines[1:close])
    dependencies = ast.literal_eval(re.search(r"dependencies\s*=\s*(\[.*?\])", block, re.S).group(1))
    assert {"youtube-transcript-api", "pymupdf"} <= set(dependencies)
    wrapper = INGEST_SH.read_text("utf-8")
    assert "uv run" in wrapper and "ingest.py" in wrapper
    assert "pip install" not in wrapper
    assert "pip install" not in source


if __name__ == "__main__":
    options = ["-v", "-p", "no:cacheprovider", "-o", "markers=network: reaches YouTube or docs.astral.sh"]
    sys.exit(pytest.main([*options, __file__, *sys.argv[1:]]))
