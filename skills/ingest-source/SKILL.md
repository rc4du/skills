---
name: ingest-source
description: Turns one source into a study folder for the quiz flow. Fetches a YouTube transcript with its chapters, extracts a web article with defuddle, or reads a .pdf, .md or .txt file, then writes STUDY_DIR/slug/content.md with inline anchors and meta.json with the outline, and prints the slug. Use when the user says "ingest", "ingest this", "fetch the transcript", "extract this article", "normalize this source", "prepare this for a quiz", "make a study folder", pastes a YouTube or article URL or a PDF, Markdown or text path to study, runs /ingest-source, or when the quiz-me skill receives a URL or a file path instead of a slug. Do NOT use for generating the quiz itself (quiz-me skill), for making Anki cards (anki-cards skill), for summarising or answering questions about a page or video, or for scraping unrelated to a study folder.
argument-hint: "<url | file.pdf | file.md> [--dir <study dir>]"
allowed-tools: "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)"
license: MIT
metadata:
  author: Carlos Eduardo Ribeiro
  version: 1.0.0
---

# ingest-source

Write `$STUDY_DIR/<slug>/content.md` and `meta.json` from one source (YouTube URL, web page, `.pdf`, `.md` or `.txt` file) and print the slug. Default `$STUDY_DIR` is `~/study`. The script does all the work: never write `content.md` or `meta.json` by hand, never fetch the page or paste a transcript yourself.

## Arguments

`$ARGUMENTS` holds the source and the optional dir: `<url | file.pdf | file.md | file.txt> [--dir <study dir>]`.

| Argument | Meaning | Default |
| --- | --- | --- |
| `<url>` | `youtube.com` or `youtu.be` link: the transcript; any other `http(s)` URL: the article through `defuddle` | required, or a file |
| `<file>` | existing path ending in `.pdf`, `.md` or `.txt` | required, or a url |
| `--dir <path>` | study dir | `$STUDY_DIR`, then `~/study` |

## Workflow

### Step 1: Run the script

```bash
${CLAUDE_SKILL_DIR}/scripts/ingest.sh $ARGUMENTS
```

`ingest.sh` checks that `uv` is installed, then runs `scripts/ingest.py` with `uv run`. Its dependencies (`youtube-transcript-api`, `yt-dlp`, `pymupdf`) come from the PEP 723 block in the script; nothing is installed globally. The first run downloads them into the uv cache.

### Step 2: Act on the exit code

| Exit | Output | What to do |
| --- | --- | --- |
| `0` | the slug, the only line on stdout | Invoked by quiz-me: hand the slug back to that workflow and continue there, say nothing else. Invoked directly: tell the user the slug, the folder (`<study dir>/<slug>`) and that `/quiz-me <slug>` is the next step. Ask nothing. |
| `2` | one line on stderr with the argument hint | Print the line as is and stop. |
| `3` | one line on stderr: `no text: <reason>. Save the text as .md and run /quiz-me file.md` | Print the line as is and stop. No folder was created. Do not retry with another URL, do not fetch the page with another tool. |
| `4` | one line on stderr naming the missing tool and its install command | Print the line as is and stop. |

On exit 0 read nothing else: `content.md` can be long. If the user asks what was written, `meta.json` is small (`title`, `lang`, `words`, `duration_s`, `outline`).

## What the script writes

- `content.md`: the text with the anchors inside it. youtube: `# <title>`, `Source: https://youtu.be/<id>`, a `## <chapter>` line per chapter, and `[mm:ss](https://youtu.be/<id>?t=<seconds>)` at every chapter start and at least every 60 s. pdf: `<!-- p.N -->` before each page. web and markdown: the Markdown headings are the anchors.
- `meta.json`: `slug`, `source_type` (`youtube` | `web` | `pdf` | `markdown`; `.txt` counts as `markdown`), `source` (canonical `https://youtu.be/<id>`, the URL as given, or the absolute path), `title`, `lang` (transcript language, the page's language, else `und`), `fetched_at`, `words`, `duration_s` (youtube only), `outline` as `{id, title, anchor}` from chapters, `#`/`##` headings, or pages in tens, and `anki: {"deck": "Learn"}`.
- Same source again (same `meta.json.source`): the same folder, the two files overwritten, everything else in it (`cards.json`, `results.json`, `questions.json`) untouched and the existing `anki` block kept. A different source whose title gives the same slug: `<slug>-2`, then `-3`.

Read `${CLAUDE_SKILL_DIR}/references/anchors.md` only when you need the exact anchor rule for one source type: to explain a `source_ref` or `missing_outline_anchors` complaint from quiz-me, or to write a study folder by hand for a source the script cannot fetch.

## Examples

### Example 1: YouTube video, invoked directly

User says: `/ingest-source https://www.youtube.com/watch?v=zjkBMFhNj_g`
Actions: `ingest.sh https://www.youtube.com/watch?v=zjkBMFhNj_g` prints `1hr-talk-intro-to-large-language-models`, exit 0.
Result: `~/study/1hr-talk-intro-to-large-language-models/` holds `content.md` (title, `Source: https://youtu.be/zjkBMFhNj_g`, 21 `##` chapter lines, one `[mm:ss](...)` anchor at least every 60 s) and `meta.json` (`source_type: youtube`, `lang: en`, `duration_s: 3590`, 21 outline items). Reply with the slug, the folder and `/quiz-me 1hr-talk-intro-to-large-language-models`.

### Example 2: article, invoked by quiz-me

User says: `/quiz-me https://docs.astral.sh/uv/`
Actions: quiz-me invokes this skill with the URL; `ingest.sh https://docs.astral.sh/uv/` runs `defuddle`, prints `uv`, exit 0.
Result: the slug `uv` goes back to quiz-me, which runs its preflight with it; this skill says nothing to the user.

### Example 3: scanned PDF

User says: `/ingest-source ~/Downloads/scan.pdf`
Actions: `ingest.sh ~/Downloads/scan.pdf` exits 3 with `no text: PDF has no extractable text (scanned?). Save the text as .md and run /quiz-me file.md`.
Result: that line, verbatim, then stop. Nothing was created under `~/study`.

## Troubleshooting

### `expected <url | file.pdf | file.md | file.txt> [--dir <study dir>], got 'notes'`

Cause: the argument is neither an `http(s)` URL nor an existing `.pdf`, `.md` or `.txt` file: a slug, a typo, a `.docx`, a missing file.
Solution: print the line. A slug belongs to `/quiz-me <slug>`; another format is converted by the user first.

### `no text: captions are disabled for this video.` or `no text: no captions on this video.`

Cause: the video has neither manual nor automatic captions.
Solution: print the line. There is no proxy flag and no paste fallback: the user saves a transcript as `.md` and runs `/quiz-me file.md`.

### `no text: YouTube blocked this IP address.`

Cause: YouTube rate-limited or blocked this network (cloud IPs, some VPNs).
Solution: print the line; the same command from another network or later usually works.

### `no text: only 42 words extracted, fewer than 100.`

Cause: paywall, login wall, a page that is mostly images or JavaScript, or a very short note.
Solution: print the line; the user saves the readable text as `.md`.

### `defuddle is not on PATH: npm install -g defuddle`

Cause: web pages go through the defuddle Node CLI.
Solution: print the line. YouTube, PDF and Markdown sources still work without it.

### `uv is not on PATH: ...`

Cause: every script in this collection runs through uv.
Solution: print the line; nothing in the collection runs until uv is installed.

### The first run takes a while

Cause: uv resolves and caches `yt-dlp`, `youtube-transcript-api` and `pymupdf` on the first run.
Solution: wait; later runs start in about a second.

### The same video made one folder, the same article made two

Cause: youtube sources are stored as `https://youtu.be/<id>`, so `watch?v=` and `youtu.be` forms are one source. Web sources are stored as given, so two URL forms of one article are two sources.
Solution: reuse the exact URL, or point `/quiz-me <slug>` at the existing folder.
