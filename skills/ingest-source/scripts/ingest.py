#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["youtube-transcript-api", "pymupdf", "yt-dlp"]
# ///
"""Write $STUDY_DIR/<slug>/content.md and meta.json from one source and print the slug.

Usage:
    ingest.py <url | file.pdf | file.md | file.txt> [--dir <study dir>]

The study dir is --dir, else $STUDY_DIR, else ~/study.

Exit codes:
    0  slug on stdout
    2  bad argument
    3  no text obtainable; stderr: "no text: <reason>. Save the text as .md and run /quiz-me file.md"
    4  defuddle not on PATH (uv itself is checked by ingest.sh)
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ARGUMENT_HINT = "<url | file.pdf | file.md | file.txt> [--dir <study dir>]"
MIN_WORDS = 100
ANCHOR_EVERY_S = 60
BUCKET_S = 600
PAGES_PER_SECTION = 10
SLUG_MAX = 60
DEFUDDLE_TIMEOUT_S = 120
NO_TEXT_HINT = "Save the text as .md and run /quiz-me file.md"

OUTLINE_HEADING = re.compile(r"^#{1,2}[ \t]+(.+?)[ \t]*#*[ \t]*$")
H1 = re.compile(r"^#[ \t]+(.+?)[ \t]*#*[ \t]*$")
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
TRANSCRIPT_REASONS = {
    "TranscriptsDisabled": "captions are disabled for this video",
    "NoTranscriptFound": "no captions on this video",
    "VideoUnavailable": "video unavailable",
    "VideoUnplayable": "video unplayable",
    "AgeRestricted": "video is age-restricted",
    "IpBlocked": "YouTube blocked this IP address",
    "RequestBlocked": "YouTube blocked the request",
    "PoTokenRequired": "YouTube requires a proof-of-origin token from this network",
}


@dataclass
class Doc:
    source_type: str
    source: str
    title: str
    lang: str
    content: str
    outline: list[dict]
    duration_s: int | None = None


def die(code: int, message: str) -> None:
    print(message, file=sys.stderr)
    sys.exit(code)


def no_text(reason: str) -> None:
    die(3, f"no text: {reason}. {NO_TEXT_HINT}")


def first_line(text: str) -> str:
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def mmss(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def base_lang(code: str | None) -> str | None:
    return code.split("-")[0].lower() if code else None


def heading_outline(content: str) -> list[dict]:
    outline: list[dict] = []
    in_fence = False
    for line in content.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = OUTLINE_HEADING.match(line)
        if match:
            text = match.group(1).strip()
            outline.append({"id": f"s{len(outline) + 1}", "title": text, "anchor": text})
    return outline


def is_youtube(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in ("youtu.be", "youtube.com") or host.endswith(".youtube.com")


def youtube_id(url: str) -> str | None:
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    for prefix in ("www.", "m.", "music."):
        host = host.removeprefix(prefix)
    segments = parts.path.strip("/").split("/")
    candidate = ""
    if host == "youtu.be":
        candidate = segments[0]
    elif host == "youtube.com":
        if segments[0] == "watch":
            candidate = parse_qs(parts.query).get("v", [""])[0]
        elif len(segments) >= 2 and segments[0] in ("shorts", "live", "embed", "v"):
            candidate = segments[1]
    return candidate if VIDEO_ID.match(candidate) else None


class _Silent:
    def debug(self, message): ...

    def info(self, message): ...

    def warning(self, message): ...

    def error(self, message): ...


def youtube_info(video_id: str) -> dict:
    import yt_dlp

    options = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noprogress": True,
        "noplaylist": True,
        "ignore_no_formats_error": True,
        "logger": _Silent(),
    }
    try:
        with yt_dlp.YoutubeDL(options) as ydl:
            return ydl.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=False) or {}
    except yt_dlp.utils.DownloadError as exc:
        no_text(f"yt-dlp: {first_line(str(exc)).removeprefix('ERROR: ')}")


def pick_transcript(available: list, declared_lang: str | None):
    """Spoken language first (declared by the video, else the auto captions), manual captions before generated."""
    manual = [t for t in available if not t.is_generated]
    generated = [t for t in available if t.is_generated]
    spoken = base_lang(declared_lang) or (base_lang(generated[0].language_code) if generated else None)
    for transcript in manual + generated:
        if spoken and base_lang(transcript.language_code) == spoken:
            return transcript
    return (manual or generated or [None])[0]


def fetch_transcript(video_id: str, declared_lang: str | None) -> tuple[list[dict], str]:
    from youtube_transcript_api import CouldNotRetrieveTranscript, YouTubeTranscriptApi

    try:
        available = list(YouTubeTranscriptApi().list(video_id))
        chosen = pick_transcript(available, declared_lang)
        if chosen is None:
            no_text(TRANSCRIPT_REASONS["NoTranscriptFound"])
        fetched = chosen.fetch()
    except CouldNotRetrieveTranscript as exc:
        name = type(exc).__name__
        no_text(TRANSCRIPT_REASONS.get(name, f"{name} from youtube-transcript-api"))
    segments = [s for s in fetched.to_raw_data() if str(s.get("text", "")).strip()]
    if not segments:
        no_text("the transcript is empty")
    return segments, fetched.language_code or "und"


def youtube_doc(url: str) -> Doc:
    video_id = youtube_id(url)
    info = youtube_info(video_id)
    segments, lang = fetch_transcript(video_id, info.get("language"))
    canonical = f"https://youtu.be/{video_id}"
    title = str(info.get("title") or "").strip() or f"YouTube {video_id}"
    last = segments[-1]
    duration_s = round(last["start"] + last["duration"])

    chapters = [
        {"start": int(c["start_time"]), "title": str(c.get("title") or "").strip() or mmss(int(c["start_time"]))}
        for c in info.get("chapters") or []
        if c.get("start_time") is not None
    ]
    named = bool(chapters)
    if not named:
        chapters = [{"start": s, "title": mmss(s)} for s in range(0, max(duration_s, 1), BUCKET_S)]

    def chapter_block(chapter: dict) -> dict:
        return {"t": chapter["start"], "heading": chapter["title"] if named else None, "texts": []}

    blocks: list[dict] = []
    chapter_index = 0
    for segment in segments:
        while chapter_index < len(chapters) and segment["start"] >= chapters[chapter_index]["start"]:
            blocks.append(chapter_block(chapters[chapter_index]))
            chapter_index += 1
        if not blocks:
            blocks.append({"t": int(segment["start"]), "heading": None, "texts": []})
        elif blocks[-1]["texts"] and segment["start"] + segment["duration"] - blocks[-1]["t"] > ANCHOR_EVERY_S:
            blocks.append({"t": int(segment["start"]), "heading": None, "texts": []})
        blocks[-1]["texts"].append(" ".join(str(segment["text"]).split()))
    for chapter in chapters[chapter_index:]:
        blocks.append(chapter_block(chapter))

    lines = [f"# {title}", "", f"Source: {canonical}", ""]
    for block in blocks:
        if block["heading"]:
            lines += [f"## {block['heading']}", ""]
        lines += [f"[{mmss(block['t'])}]({canonical}?t={block['t']}) {' '.join(block['texts'])}".rstrip(), ""]
    outline = [{"id": f"s{i}", "title": c["title"], "anchor": mmss(c["start"])} for i, c in enumerate(chapters, 1)]
    return Doc("youtube", canonical, title, lang, "\n".join(lines), outline, duration_s)


def web_doc(url: str) -> Doc:
    if shutil.which("defuddle") is None:
        die(4, "defuddle is not on PATH: npm install -g defuddle")
    try:
        run = subprocess.run(
            ["defuddle", "parse", url, "--markdown", "--json"], capture_output=True, text=True, timeout=DEFUDDLE_TIMEOUT_S
        )
    except subprocess.TimeoutExpired:
        no_text(f"defuddle timed out after {DEFUDDLE_TIMEOUT_S} s")
    if run.returncode != 0:
        no_text(f"defuddle: {first_line(run.stderr) or f'exit {run.returncode}'}")
    try:
        data = json.loads(run.stdout)
    except json.JSONDecodeError:
        no_text("defuddle returned no JSON")
    content = str(data.get("content") or "").strip()
    title = str(data.get("title") or "").strip() or urlparse(url).hostname or url
    lang = str(data.get("language") or "").strip() or "und"
    return Doc("web", url, title, lang, content + "\n", heading_outline(content))


def pdf_doc(path: str) -> Doc:
    import pymupdf

    try:
        document = pymupdf.open(path)
    except Exception as exc:
        no_text(f"cannot open PDF: {first_line(str(exc)) or type(exc).__name__}")
    if document.needs_pass:
        no_text("PDF is password-protected")
    pages = [page.get_text().strip() for page in document]
    if not any(pages):
        no_text("PDF has no extractable text (scanned?)")
    content = "\n".join(f"<!-- p.{number} -->\n{text}\n" for number, text in enumerate(pages, 1))
    outline: list[dict] = []
    for start in range(1, len(pages) + 1, PAGES_PER_SECTION):
        end = min(start + PAGES_PER_SECTION - 1, len(pages))
        title = f"Pages {start}-{end}" if end > start else f"Page {start}"
        outline.append({"id": f"s{len(outline) + 1}", "title": title, "anchor": f"p.{start}"})
    title = str((document.metadata or {}).get("title") or "").strip() or Path(path).stem
    return Doc("pdf", path, title, "und", content, outline)


def markdown_doc(path: str) -> Doc:
    file = Path(path)
    with file.open(encoding="utf-8", errors="replace", newline="") as handle:
        content = handle.read()
    if file.suffix.lower() == ".txt":
        return Doc("markdown", path, file.stem, "und", content, [])
    first_h1 = next((m.group(1).strip() for line in content.splitlines() if (m := H1.match(line))), None)
    return Doc("markdown", path, first_h1 or file.stem, "und", content, heading_outline(content))


def classify(argument: str) -> str:
    if argument.lower().startswith(("http://", "https://")):
        if not is_youtube(argument):
            return "web"
        if youtube_id(argument) is None:
            die(2, f"no video id in '{argument}'; expected {ARGUMENT_HINT}")
        return "youtube"
    file = Path(argument).expanduser()
    if file.is_file() and file.suffix.lower() in (".pdf", ".md", ".txt"):
        return "pdf" if file.suffix.lower() == ".pdf" else "markdown"
    die(2, f"expected {ARGUMENT_HINT}, got '{argument}'")


def slugify(title: str) -> str:
    ascii_title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_title.lower()).strip("-")[:SLUG_MAX].rstrip("-")


def read_meta(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def resolve_folder(base: Path, slug: str, source: str) -> tuple[Path, dict | None]:
    """The folder whose meta.json.source is this source, else the first free name: slug, slug-2, slug-3, ..."""
    for n in itertools.count(1):
        suffix = "" if n == 1 else f"-{n}"
        folder = base / (slug[: SLUG_MAX - len(suffix)].rstrip("-") + suffix)
        if not folder.exists():
            return folder, None
        existing = read_meta(folder / "meta.json")
        if existing and existing.get("source") == source:
            return folder, existing


def main() -> None:
    parser = argparse.ArgumentParser(usage=f"ingest.py {ARGUMENT_HINT}")
    parser.error = lambda message: die(2, f"expected {ARGUMENT_HINT} ({message})")
    parser.add_argument("source")
    parser.add_argument("--dir", help="study dir (default $STUDY_DIR, then ~/study)")
    args = parser.parse_args()

    source_type = classify(args.source)
    builders = {"youtube": youtube_doc, "web": web_doc, "pdf": pdf_doc, "markdown": markdown_doc}
    argument = args.source if source_type in ("youtube", "web") else str(Path(args.source).expanduser().resolve())
    doc = builders[source_type](argument)

    words = len(doc.content.split())
    if words < MIN_WORDS:
        no_text(f"only {words} words extracted, fewer than {MIN_WORDS}")

    base = Path(args.dir or os.environ.get("STUDY_DIR") or Path.home() / "study").expanduser()
    slug = slugify(doc.title) or f"{doc.source_type}-{hashlib.sha1(doc.source.encode()).hexdigest()[:8]}"
    folder, existing = resolve_folder(base, slug, doc.source)

    meta = {
        "slug": folder.name,
        "source_type": doc.source_type,
        "source": doc.source,
        "title": doc.title,
        "lang": doc.lang,
        "fetched_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "words": words,
    }
    if doc.duration_s is not None:
        meta["duration_s"] = doc.duration_s
    meta["outline"] = doc.outline
    meta["anki"] = (existing or {}).get("anki") or {"deck": "Learn"}

    folder.mkdir(parents=True, exist_ok=True)
    (folder / "content.md").write_text(doc.content, encoding="utf-8", newline="")
    (folder / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(folder.name)


if __name__ == "__main__":
    main()
