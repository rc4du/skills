# ingest-source: any source into a study folder, quiz-me takes raw input

> Build the skill files with **skill-architect**; turn the criteria into checks with **tlc-implement**.
> Every criterion below becomes a check with a proof, referenced by its number. Nothing under
> `Unresolved` gets settled while building.

## Intent

With `quiz-me` alone, every source has to be turned into `content.md` and `meta.json` by hand before a quiz can run, and the anchors that make `source_ref` clickable have to be typed. That is the transport half of the flow, "source-specific extraction": PDF, web page, YouTube transcript. The reference author needed a Chrome extension for transcripts; the design replaces it with `youtube-transcript-api`, and this machine already runs it through `uvx` with no global install.

When this ships, `/ingest-source <url | file.pdf | file.md>` writes `$STUDY_DIR/<slug>/content.md` and `meta.json` with the outline and the anchors, prints the slug, and fails loudly with the alternative when no text is obtainable. `/quiz-me <url | file>` invokes it and continues into the quiz.

15 criteria in 5 slices · 0 one-way doors (2 costly contracts, both already decided in `.tasks/quiz-me.md`) · 8 open, of which 1 blocks

## Criteria

### A study folder from any source

1. Given `STUDY_DIR` unset and `~/study` absent, when `/ingest-source <input>` succeeds, then `~/study/<slug>/` exists holding `content.md` and `meta.json`, the slug is the only line on stdout, and the exit code is 0; `--dir <path>` wins over `STUDY_DIR`, which wins over the default.
2. Always, `meta.json` holds `slug`, `source_type` (`youtube` | `web` | `pdf` | `markdown`), `source` (the URL, or the absolute path), `title`, `lang`, `fetched_at` in ISO 8601 with offset, `words` (count of whitespace-separated tokens in `content.md`), `outline` as a list of `{id, title, anchor}` with ids `s1`…`sN` in document order, and `anki: {"deck": "Learn"}`; `duration_s` is present only for `youtube`.
3. When the slug derived from `title` (kebab-case, ASCII, at most 60 characters) already names a folder whose `meta.json.source` differs, then the new folder gets a `-2` suffix (`-3` on the next collision); when `meta.json.source` is equal, the same folder is reused, `content.md` and `meta.json` are overwritten, and every other file in it is left untouched.

### YouTube

4. Given `https://youtu.be/<id>` or `https://www.youtube.com/watch?v=<id>`, then `content.md` opens with the title and the source URL, `source_type` is `youtube`, `lang` is the transcript language code, `duration_s` is the end of the last transcript segment rounded to seconds, the outline has one item per chapter with `anchor: "mm:ss"`, and an anchor `[mm:ss](https://youtu.be/<id>?t=<seconds>)` precedes the text at every chapter start and at least once every 60 s of transcript.

### Web

5. Given an `http(s)` URL that is not YouTube, then `defuddle parse <url> --markdown --json` supplies the text, `content.md` keeps the headings, `title` comes from defuddle, the outline has one item per `#` or `##` heading with `anchor` equal to the heading text, `source_type` is `web`, and `duration_s` is absent.

### PDF, Markdown and text

6. Given `<file>.pdf`, then `content.md` carries `<!-- p.N -->` before each page's text, the outline groups pages in tens (`s1` covers `p.1`-`p.10` with `anchor: "p.1"`), `title` is the PDF metadata title or the file stem, and `source_type` is `pdf`.
7. Given `<file>.md`, then the content is copied verbatim, headings become the outline as in 5, `title` is the first `#` heading or the file stem, `source_type` is `markdown`; given `<file>.txt`, the same with `outline: []`.

### Empty and failed sources

8. If the YouTube transcript is unavailable (no captions, captions disabled), the extracted text has fewer than 100 words, or the PDF yields zero extractable characters, then the exit code is 3, stderr carries one line `no text: <reason>. Save the text as .md and run /quiz-me file.md`, and no `content.md` and no new folder is left behind.
9. If `defuddle` or `uv` is not on `PATH`, then the exit code is 4 and stderr carries one line naming the tool and its install command.
10. If the argument is neither an `http(s)` URL nor an existing file ending in `.pdf`, `.md` or `.txt`, then the exit code is 2 and stderr carries the argument hint.

### quiz-me takes raw sources

11. When `/quiz-me <url | file>` runs, then quiz-me invokes the `ingest-source` skill, takes the slug it prints, and continues at criterion 1 of `.tasks/quiz-me.md`; when the source was ingested before (same `meta.json.source`), the same slug is reused and the re-quiz path of that task (criterion 5) applies.
12. If ingest exits 2, 3 or 4, then quiz-me prints the ingest message and stops without writing `questions.json`.

### Skill files

13. `skills/ingest-source/SKILL.md` frontmatter holds `name: ingest-source`, `argument-hint: "<url | file.pdf | file.md> [--dir <study dir>]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license`, `metadata.author`, `metadata.version: 1.0.0`, and a single-line `description` of at most 1,024 characters containing "ingest", "fetch the transcript", "extract this article" and "normalize this source"; the body is at most 500 lines and `validate_skill.py skills/ingest-source` exits 0.
14. `skills/ingest-source/references/anchors.md` states the anchor rules of criteria 4-7 with one example per source type.
15. `skills/ingest-source/scripts/ingest.py` opens with a PEP 723 block (`# /// script` … `dependencies = [...]`) listing `youtube-transcript-api` and `pymupdf`, runs with `uv run`, and installs nothing globally.

## Out of scope

- Scanned-PDF OCR - fail with exit 3 instead (Boundary Out).
- A proxy flag or a "paste the transcript" fallback for YouTube - only if the spike (Unresolved 6) fails, and then as a question, not a default.
- A pure-Python HTML extractor (`trafilatura`) - the alternative in Decisions; wins only if `defuddle` is missing on a target machine.
- Obsidian, summarise-with-timestamps - later members of the collection; the anchors are designed for them.

## Observable

| Surface | Decision | Landing |
| --- | --- | --- |
| command `/ingest-source` | output format | 1 - slug on stdout, one line on stderr on failure (8, 9, 10) |
| command `/ingest-source` | every flag and its default | 1 - `--dir`, default `STUDY_DIR` then `~/study` |
| command `/ingest-source` | exit codes | 1 (`0`), 10 (`2`), 8 (`3`), 9 (`4`) |
| command `/ingest-source` | fails halfway | 8 - no partial folder |
| command `ingest.py` | output, flags, exit codes | same rows; the skill is a thin wrapper over the script |
| command `/quiz-me <url \| file>` | fails halfway | 12 |
| document `anchors.md` | structure, depth, next action | 14 |
| document `SKILL.md` | structure | 13 |
| collection `outline` | grouping criterion, naming, ordering | 2 (ids in document order), 4-7 (per source type); YouTube without chapters Unresolved 2; PDF item titles Unresolved 8 |
| collection `outline` | duplicates | n/a - ids are positional |

## Swept

- validation: 10 (argument), 8 (text threshold)
- failure modes: 8, 9
- idempotency and retry: 3 (same source reuses the folder and overwrites only its two files)
- authorization: n/a - public URLs and local files, no credentials
- concurrency and ordering: n/a - one invocation per command; two ingests of the same source at once both write the same two files and the last writer wins
- data lifecycle: 3 - `content.md` and `meta.json` overwritten on re-ingest, nothing deleted
- external-dependency failure: 8 (transcript, page, PDF), 9 (tool missing); network access to YouTube Unresolved 6
- state transitions: n/a - the folder has no lifecycle beyond existing
- observability: 1 (slug on stdout), 8-10 (one line on stderr with the reason)

## Impact

| Front | What changes |
|---|---|
| domain | new term: `source_type` - `youtube` \| `web` \| `pdf` \| `markdown`; `quiz-me` branches on it for `source_ref.url` (its criterion 3) |
| domain | new term: `outline` - list of `{id, title, anchor}`; `quiz-me` renders it in the scope picker (its criterion 6) |
| domain | existing term: `/quiz-me` argument meant a slug, now also a URL or a file - criterion 11; `quiz-me` decides by `http(s)://` prefix or an existing path |
| stored data | nothing to migrate |

## Decided

| Decision | Shape | Alternative rejected |
|---|---|---|
| Exit-code contract of `ingest.py` | `0` slug on stdout; `2` bad argument; `3` no text obtainable; `4` missing tool - consumed by `quiz-me` (12) | a JSON error object on stdout - `quiz-me` needs only the code and one line |
| Script runtime pattern | Python with a PEP 723 inline-dependency block, run as `uv run ${CLAUDE_SKILL_DIR}/scripts/ingest.py`; `defuddle` through the installed Node CLI - precedent for every script in the collection | global `pip install` - a portable machine has nothing to install into |
| `content.md` anchors and `meta.json` | as decided in `.tasks/quiz-me.md` Decided rows 1-2; unchanged here | - |

## Surface

| Route | In | Out | Status | Criteria |
|---|---|---|---|---|
| `/ingest-source <url \| file.pdf \| file.md> [--dir <study dir>]` | one source, optional dir | `content.md`, `meta.json`, slug on stdout | `0`, `2`, `3`, `4` | 1-10 |
| `/quiz-me <url \| file>` | raw source | continues into `.tasks/quiz-me.md` | n/a | 11, 12 |

## Sources

- `.design/learning-flow.md` - **binding**: Journey step 2, States "Empty source" and "First run", Adds for `ingest-source`, contracts `meta.json` and `content.md` anchors, Decisions "Intermediate contract", "Scripts runtime", Open 3 and 4, Needs a spike 1 (amended 2026-09-16: no reference video id recorded; any captioned video serves).
- `youtube-transcript-api` output shape, observed 2026-09-16: a list of `{text, start, duration}` segments, no video id inside the payload.
- Machine checks recorded in the source on 2026-09-16: `uvx --from youtube-transcript-api youtube_transcript_api --help`, `uv run --with pymupdf`, `defuddle parse <url> --markdown --json`; no `pdftotext`, no `mutool`.
- `~/.claude/skills/skill-architect/scripts/validate_skill.py` - the frontmatter rules behind criterion 13.

This task is the record of decision. If a linked document diverges, ask before building.

## Unresolved

| # | Kind | Question | Until answered |
|---|---|---|---|
| 6 | blocks | Can `youtube-transcript-api` fetch a transcript from this network without a proxy? (spike 1) | 4 cannot be proven until one public captioned video is fetched; if the fetch fails, stop and ask - proxy flag or paste fallback - and add neither |
| 1 | open | Re-ingesting the same `source`: reuse the slug and overwrite, or a `-2` folder? | 3 written with reuse; a `-2` folder would lose the `cards.json` exclusion list |
| 2 | open | Outline for a YouTube video without chapters | Written: one item every 10 minutes, title `mm:ss`, so the scope picker (quiz-me 6) still has rows |
| 3 | open | Threshold for "empty" text on web and PDF | 8 written with fewer than 100 words |
| 4 | open | Exit code for a missing tool | 9 written with 4 |
| 5 | open | Exit code for a bad argument | 10 written with 2 |
| 7 | open | `lang` for web, PDF and Markdown, where no transcript reports it | Written: `<html lang>` when defuddle exposes it, else `"und"`; quiz-me then writes questions in the language of the text |
| 8 | open | Title of a PDF outline item | 6 written with `Pages 1-10` |
