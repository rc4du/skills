# ingest-source

Sources:

- `.tasks/ingest-source.md` - **binding**: the record of decision; 15 criteria, the exit-code contract, the Unresolved table with its "Until answered" defaults (6 resolved by the spike below, 1-5, 7, 8 built as written)
- `.design/learning-flow.md` - **binding**: Journey step 2, States "Empty source" and "First run", Adds for `ingest-source`, Decisions "Intermediate contract" and "Scripts runtime"
- `docs/contracts.md` - the literal `meta.json` and `content.md` anchor examples every check compares against
- conversation, 2026-09-16 - Carlos chose `yt-dlp` for the YouTube title, chapters and duration, and "spoken language first, manual captions before generated" for the transcript
- spike, 2026-09-16 - `youtube-transcript-api` fetched `zjkBMFhNj_g` (1,704 segments) from this network with no proxy; `yt-dlp` returned its 21 chapters; `defuddle parse --markdown --json` returned `title`, `language`, `content`

## Out of scope

- Scanned-PDF OCR - exit 3 instead (task Out of scope)
- A proxy flag or a "paste the transcript" fallback - the spike passed, so neither exists
- A pure-Python HTML extractor - `defuddle` is on this machine; `trafilatura` wins only where it is not
- Obsidian, summarise-with-timestamps - later members of the collection
- The live `/quiz-me <url>` hand-off as a running session - C23 and C24 prove what `quiz-me/SKILL.md` instructs; the behaviour itself is only observable in a Claude Code session and is left to a manual run

## Landing

Touches `skills/ingest-source/` (new: `SKILL.md`, `references/anchors.md`, `scripts/ingest.sh`, `scripts/ingest.py`), `skills/quiz-me/SKILL.md` (Step 0), one message line in `skills/quiz-me/scripts/preflight.py`, and the "until it ships" wording in `README.md` and `docs/contracts.md`. `ingest.py` is self-contained: it re-implements `iso_now` and the heading regex of `quiz-me/scripts/_study.py` rather than importing across skills, because each skill installs alone (design decision "Install").

| One-way door | Literal shape | Alternative rejected |
| --- | --- | --- |
| `yt-dlp` joins the PEP 723 dependencies | `dependencies = ["youtube-transcript-api", "pymupdf", "yt-dlp"]`; `YoutubeDL.extract_info(download=False)` supplies `title`, `chapters[].start_time`, `chapters[].title`, `language` | oEmbed for the title plus a scrape of the watch page for `chapterRenderer` - zero dependencies, but the markup is YouTube's to change without notice |
| YouTube `meta.json.source` is canonical | `https://youtu.be/<id>` whatever form was pasted (`watch?v=`, `youtu.be`, `shorts/`, `live/`, `embed/`); `content.md` `Source:` line and every anchor use the same URL | the URL as given - the same video pasted in two forms would make a `-2` folder and lose the `cards.json` exclusion list of the first |
| A shell wrapper in front of a PEP 723 script | `scripts/ingest.sh`: `command -v uv` or exit 4 with the install line, else `exec uv run --quiet --script ingest.py "$@"`; the first script in the collection with a wrapper | the bare shebang, the convention in `quiz-me` - a missing `uv` exits 127 from `env`, which is outside the `0/2/3/4` contract quiz-me consumes |

- The `preflight.py` message line and the README/contracts wording named above landed in the baseline commit `f5e2101` (the whole repository was untracked until then), so they sit outside the feature range `f5e2101..HEAD`; no check rests on them
- Nothing else in this change is hard to reverse: the `## <chapter>` lines in a youtube `content.md`, the transcript-language heuristic, `.txt` as `source_type: markdown`, the 100-word floor on every type, and keeping the existing `anki` block on re-ingest are all rewritten by the next ingest

## Checks

Proof runner: `tests/test_ingest_source.py` is a PEP 723 script that runs pytest on itself, so every proof is `uv run --script tests/test_ingest_source.py -k <test>`; nothing is installed globally. Proofs marked *network* reach YouTube or `docs.astral.sh`.

### S1 - A study folder from any source (crit. 1-3) · 2 files · 14 KB · ~3.5k

**C1** (crit. 1) - With `STUDY_DIR` unset and `~/study` absent, a successful ingest creates `~/study/<slug>/content.md` and `meta.json`, prints the slug as the only line on stdout, and exits 0
Proof: `uv run --script tests/test_ingest_source.py -k test_c01_default_study_dir`

**C2** (crit. 1) - `--dir <path>` wins over `STUDY_DIR`, which wins over `~/study`
Proof: `uv run --script tests/test_ingest_source.py -k test_c02_dir_precedence`

**C3** (crit. 2) - `meta.json` holds `slug` (the folder name), `source_type` in `youtube | web | pdf | markdown`, `source`, `title`, `lang`, `fetched_at` as ISO 8601 with offset, `words` equal to the whitespace-token count of `content.md`, `outline` as `{id, title, anchor}` with ids `s1..sN` in order, `anki: {"deck": "Learn"}`, and no `duration_s` when the type is not `youtube`
Proof: `uv run --script tests/test_ingest_source.py -k test_c03_meta_contract`

**C4** (crit. 3) - The slug is the kebab-case ASCII form of `title`, at most 60 characters
Proof: `uv run --script tests/test_ingest_source.py -k test_c04_slug_rule`

**C5** (crit. 3) - A folder with the same slug and a different `meta.json.source` is left alone and the new one gets `-2`, then `-3`
Proof: `uv run --script tests/test_ingest_source.py -k test_c05_collision_suffix`

**C6** (crit. 3) - The same `meta.json.source` reuses the folder: `content.md` and `meta.json` are overwritten, every other file is byte-identical
Proof: `uv run --script tests/test_ingest_source.py -k test_c06_reingest_reuses_folder`

### S2 - YouTube (crit. 4) · 1 file · 14 KB · ~3.4k

**C7** (crit. 4) - For `https://youtu.be/<id>`: `content.md` opens with `# <title>` then `Source: https://youtu.be/<id>`, `source_type` is `youtube`, `lang` is the transcript's language code, `duration_s` equals the end of the last transcript segment rounded to seconds
Proof: `uv run --script tests/test_ingest_source.py -k test_c07_youtube_meta` *(network)*

**C8** (crit. 4) - The outline has one item per chapter, in order, with `anchor` equal to the chapter start as `mm:ss`
Proof: `uv run --script tests/test_ingest_source.py -k test_c08_youtube_outline_chapters` *(network)*

**C9** (crit. 4) - An anchor `[mm:ss](https://youtu.be/<id>?t=<seconds>)` with matching label and seconds precedes the text at every chapter start, and consecutive anchors are at most 60 s apart
Proof: `uv run --script tests/test_ingest_source.py -k test_c09_youtube_anchors` *(network)*

**C10** (Unresolved 2, built as written) - A video without chapters gets one outline item every 600 s from `00:00`, titled with its `mm:ss`
Proof: `uv run --script tests/test_ingest_source.py -k test_c10_youtube_without_chapters`

### S3 - Web (crit. 5) · 1 file · 14 KB · ~3.4k

**C11** (crit. 5) - For an `http(s)` URL that is not YouTube, `content.md` is the Markdown `defuddle parse <url> --markdown --json` returns, `title` is defuddle's `title` and `lang` its `language`
Proof: `uv run --script tests/test_ingest_source.py -k test_c11_web_defuddle` *(network)*

**C12** (crit. 5) - The outline has one item per `#` or `##` heading with `anchor` equal to the heading text, `source_type` is `web`, `duration_s` is absent
Proof: `uv run --script tests/test_ingest_source.py -k test_c12_web_outline` *(network)*

### S4 - PDF, Markdown and text (crit. 6-7) · 1 file · 14 KB · ~3.4k

**C13** (crit. 6) - For a PDF, `<!-- p.N -->` precedes each page's text, the outline groups pages in tens (`s1` = `Pages 1-10` with `anchor: "p.1"`, the last group ends at the last page), `title` is the metadata title, `source_type` is `pdf`
Proof: `uv run --script tests/test_ingest_source.py -k test_c13_pdf_pages_outline`

**C14** (crit. 6) - A PDF without a metadata title takes the file stem as `title`
Proof: `uv run --script tests/test_ingest_source.py -k test_c14_pdf_title_stem`

**C15** (crit. 7) - For a `.md` file, `content.md` is byte-identical to the input, the outline comes from its `#`/`##` headings, `title` is the first `#` heading, `source_type` is `markdown`
Proof: `uv run --script tests/test_ingest_source.py -k test_c15_markdown_verbatim`

**C16** (crit. 7) - A `.md` file without a `#` heading takes the file stem as `title`; a `.txt` file is copied verbatim with `outline: []`, `title` the stem and `source_type` `markdown`
Proof: `uv run --script tests/test_ingest_source.py -k test_c16_text_and_headless_markdown`

### S5 - Empty and failed sources (crit. 8-10) · 2 files · 14 KB · ~3.5k

**C17** (crit. 8) - A video whose captions are disabled or absent, or an unavailable video, exits 3 with the single stderr line `no text: <reason>. Save the text as .md and run /quiz-me file.md` and leaves no folder
Proof: `uv run --script tests/test_ingest_source.py -k test_c17_no_captions`
Proof: `uv run --script tests/test_ingest_source.py -k test_c17_unavailable_video` *(network)*

**C18** (crit. 8) - Extracted text under 100 words exits 3 with that line and leaves no folder
Proof: `uv run --script tests/test_ingest_source.py -k test_c18_short_text`

**C19** (crit. 8) - A PDF with zero extractable characters exits 3 with that line and leaves no folder
Proof: `uv run --script tests/test_ingest_source.py -k test_c19_scanned_pdf`

**C20** (crit. 9) - `defuddle` missing from `PATH` exits 4 with one stderr line naming `defuddle` and `npm install -g defuddle`, and leaves no folder
Proof: `uv run --script tests/test_ingest_source.py -k test_c20_missing_defuddle`

**C21** (crit. 9) - `uv` missing from `PATH` exits 4 with one stderr line naming `uv` and its install command
Proof: `uv run --script tests/test_ingest_source.py -k test_c21_missing_uv`

**C22** (crit. 10) - An argument that is neither an `http(s)` URL nor an existing `.pdf`, `.md` or `.txt` file (a bare word, a missing file, a `.docx`, an unknown flag, no argument, a YouTube URL without a video id) exits 2 with one stderr line carrying `<url | file.pdf | file.md` and `--dir <study dir>`, and leaves no folder
Proof: `uv run --script tests/test_ingest_source.py -k test_c22_bad_argument`

### S6 - quiz-me takes raw sources (crit. 11-12) · 2 files · 17 KB · ~4.3k

**C23** (crit. 11) - `skills/quiz-me/SKILL.md` instructs, before its preflight, that an argument starting with `http://` or `https://` or an existing path ending in `.pdf`, `.md` or `.txt` invokes the `ingest-source` skill and that the printed slug replaces the argument for every later step
Proof: `uv run --script tests/test_ingest_source.py -k test_c23_quizme_step0_ingest`

**C24** (crit. 12) - `skills/quiz-me/SKILL.md` instructs that an ingest exit of 2, 3 or 4 prints the stderr line and stops without writing `questions.json`
Proof: `uv run --script tests/test_ingest_source.py -k test_c24_quizme_stops_on_ingest_failure`

### S7 - Skill files (crit. 13-15) · 4 files · 28 KB · ~6.9k

**C25** (crit. 13) - `skills/ingest-source/SKILL.md` frontmatter holds `name: ingest-source`, `argument-hint: "<url | file.pdf | file.md> [--dir <study dir>]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license`, `metadata.author`, `metadata.version: 1.0.0`, and a single-line `description` of at most 1,024 characters containing "ingest", "fetch the transcript", "extract this article" and "normalize this source"
Proof: `uv run --script tests/test_ingest_source.py -k test_c25_skill_frontmatter`

**C26** (crit. 13) - The SKILL.md body is at most 500 lines and `validate_skill.py skills/ingest-source` exits 0
Proof: `uv run --script tests/test_ingest_source.py -k test_c26_validate_skill`

**C27** (crit. 14) - `references/anchors.md` has a section for each of `youtube`, `web`, `pdf` and `markdown`, each with a fenced example, and states the youtube chapter-and-60-s rule, `<!-- p.N -->` before each page, `#`/`##` headings as anchors, and `outline: []` for `.txt`
Proof: `uv run --script tests/test_ingest_source.py -k test_c27_anchors_reference`

**C28** (crit. 15) - `scripts/ingest.py` opens with a PEP 723 block (`# /// script` ... `# ///`) whose `dependencies` list `youtube-transcript-api` and `pymupdf`, and `scripts/ingest.sh` runs it with `uv run`; neither script contains a `pip install`
Proof: `uv run --script tests/test_ingest_source.py -k test_c28_pep723_block`

## Swept

- validation: C22 (argument), C18 (word floor)
- failure modes: C17, C18, C19, C20, C21
- idempotency and retry: C6
- authorization: n/a - public URLs and local files, no credentials
- concurrency and ordering: not in scope - one invocation per command; two ingests of one source write the same two files and the last writer wins (task Swept)
- data lifecycle: C6 - two files overwritten, nothing deleted
- external-dependency failure: C17 (transcript), C19 (PDF), C20 and C21 (tool missing); web fetch failure has the extra test `test_web_fetch_failure` (network) and no numbered check because the task folds it into crit. 8's reason line; YouTube network access: spike passed 2026-09-16, C7 re-proves it on every run
- state transitions: n/a - the folder has no lifecycle beyond existing
- observability: C1 (slug alone on stdout), C17-C22 (one line on stderr)

## Coverage

Written although the profile is `light`, because the sets are named in the source and cost one line each.

| Set (size) | Member -> proof | Unproven |
| --- | --- | --- |
| `source_type` (4) | `youtube` C7 · `web` C12 · `pdf` C13 · `markdown` C15 (`.txt` C16) | - |
| exit codes (4) | `0` C1 · `2` C22 · `3` C17, C18, C19 · `4` C20, C21 | - |
| study-dir precedence (3 places) | `--dir` C2 · `STUDY_DIR` C2 · `~/study` C1 | - |
| YouTube URL forms named in crit. 4 (2) | `youtu.be/<id>` C7 · `watch?v=<id>` extra test `test_youtube_url_forms_share_folder` | - |
| outline sources (3) | chapters C8 · headings C12, C15 · pages in tens C13 | - |
| crit. 8 reasons (3) | no captions C17 · under 100 words C18 · zero PDF characters C19 | - |
| crit. 10 rejected arguments (6) | bare word, missing file, `.docx`, unknown flag, no argument, YouTube URL without id - all parametrised in C22 | - |

- Claims naming an exit code or a stdout/stderr shape: C1, C2, C17-C22 - every proof runs `ingest.sh` or `ingest.py` as a subprocess and reads the real exit code and streams; C17's first proof is module-level (a monkeypatched transcript list) and its second crosses the boundary
- No other check claims more than the single case its proof exercises

## Handoff

One batch. S1-S7 sum to about 28k tokens of reading (58 KB across `ingest.py`, `ingest.sh`, the two SKILL.md files, `anchors.md`, `preflight.py`), under the 150k budget, and every slice reads the same script, so there is no surface boundary to cut on. No handoff.
