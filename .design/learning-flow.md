# Quiz-to-Anki learning flow: skill definitions

> Plan this with **tlc-plan**.
> Decisions below carry the literal shape - copy them, do not re-derive them.

## Situation

- Project: not shipped yet. The repository holds `LICENSE` and an empty `skills/` folder. It will be a collection of Claude Code skills, personal first, kept portable.
- Decision: committed by Carlos, 2026-09-16, in this discovery ("this repo will be a collection of skills"). Six decisions were taken by Carlos before this document and are carried into Decisions below: feedback loop by local server, not a copy button; mixed multiple-choice and free questions, free ones with a hidden hint; free answers graded by Claude; Anki reached through AnkiConnect, not a `.txt` import; no Obsidian; quiz scope either whole source or chosen sections, asking the user.
- In flight: nothing. No branches, no tracker, no earlier design document.
- At stake: reversible for the skills themselves (personal tooling, no other users yet). Costly for the three file contracts once three skills read them, and one-way for the note types created inside the Anki collection, which cannot be renamed without touching every card that uses them.
- Environment, read rather than asked: macOS. `Anki.app` installed, one profile, no add-ons, so AnkiConnect is absent. Carlos reviews daily. `defuddle` 0.19.3 is a Node CLI (earlier notes called it a Python library; it is not). `uv` 0.11 present. `youtube-transcript-api` and `pymupdf` run through `uvx` / `uv run --with` with no global install (verified). No `pdftotext`, no `mutool`.

## Problem

Construction. The flow promises one thing: a card is created only for what Carlos actually forgot or chose to keep, with the quiz acting as a personal relevance filter. The substitute today: paste the source into a chatbot and get generic cards covering everything, or write cards by hand while reading. Nothing is built, so nothing stalls yet. The sequence question is which piece comes first, and it is the quiz, because the quiz is the filter and the other two pieces are transport (source in, cards out). Why now: Carlos already reviews every day, so the habit that makes cards worth anything exists; card creation is the missing half.

## Evidence

- 5/17 correct and 12 skipped in the reference author's own quiz run (his results screenshot, transcribed in Shape → Reference UI). Skipping is the dominant behaviour on a multiple-choice quiz taken after reading, so a skipped question is a gap candidate, not neutral.
- Friction the reference author reports in his video (minutes 7-9): retyping misses into Claude, importing a `.txt` into Anki every time, and a "direct database" write. Each is closed by a decision below.
- Dependencies verified on this machine: `uvx --from youtube-transcript-api youtube_transcript_api --help`, `uv run --with pymupdf`, `defuddle parse <url> --markdown --json`.
- Cards created per week today and minutes per card: not measured, and not asked. It does not move a committed decision, and no baseline is needed, because cards tagged `learn-flow` start at zero by construction.
- Whether daily reviews happen on desktop or mobile: not asked. It decides only whether `sync` after `addNotes` matters. Default taken: call `sync`, ignore failure.

## Journey

Confirmed sequence, one source at a time:

1. Carlos has read or watched the source.
2. `/quiz-me <url | file.pdf | file.md>`. Given a raw source, `quiz-me` invokes `ingest-source`, which writes `$STUDY_DIR/<slug>/content.md` and `meta.json`.
3. Scope. Content over 30 minutes or 6,000 words: `quiz-me` shows the outline from `meta.json` and Carlos picks sections. Under that: whole source, no question.
4. `quiz-me` writes `questions.json` (multiple choice and free response, free ones carrying a hidden hint), builds `quiz.html` from the fixed template by injecting the JSON, starts `serve_and_wait.py` in the background and opens the browser.
5. Carlos answers. Each question has an "I guessed" toggle next to submit, shown before the answer is revealed. Free questions have "show hint". Skip is allowed. Answers persist in `localStorage` keyed by slug.
6. Results page. Score for multiple choice, "N free answers pending review". Per question: ⭐ keep or ✗ drop. Defaults: wrong, skipped, guessed and hint-used are ⭐; correct-and-known are unflagged. Submit posts to `/results`; the server writes `results.json` and exits; Claude Code is re-invoked by the background task ending.
7. `quiz-me` grades the free answers, writes `correct` and `grader_note` back into `results.json`, reports the final score and the gap list in the terminal, and asks whether to run `anki-cards`.
8. `/anki-cards <slug>` reads `results.json`, `questions.json` (for `source_ref`) and the existing `cards.json` (exclusion list), drafts cards under the card rules into `cards.draft.json`, builds `approve.html` from the fixed template (deck dropdown from `deckNames`, default `meta.json.anki.deck`; inline edit of front, back, source; keep or drop per card), serves it, waits for the post to `/approve`, writes `cards.json`.
9. `anki-cards` ensures Anki is running, ensures the note types and the deck exist, adds the approved cards with duplicate checking, tags them, calls `sync`, writes each `note_id` back into `cards.json`, reports the count.

States that matter:

- **Empty source** (video without captions, paywalled page, scanned PDF): `ingest-source` fails with the reason and the alternative (save the text as `.md` and run `/quiz-me file.md`). No partial `content.md`.
- **First run**: `$STUDY_DIR` (default `~/study`) and the slug folder are created by `ingest-source`.
- **Short source**: whole, no scope question. **Long source**: outline picker, one answer, "all" preselected.
- **Abandoned quiz** (tab closed, back tomorrow): reopening `quiz.html` restores answers from `localStorage`; "finish now" marks the rest skipped. The server exits after 2 hours; `/quiz-me --resume <slug>` restarts it without regenerating questions.
- **Expired approval page**: same mechanism, `/anki-cards --resume <slug>` re-serves `approve.html` from `cards.draft.json`.
- **Everything correct, nothing starred**: `quiz-me` reports and stops; `anki-cards` is not offered. Starred correct answers still become cards.
- **Re-quiz of the same source**: the generator receives `cards.json` as an exclusion list; `questions.json`, `quiz.html`, `results.json` are overwritten; `cards.json` only grows.
- **Duplicate in Anki**: `addNotes` with `allowDuplicate: false`, `duplicateScope: "deck"`; a card whose `question_id` already has a `note_id` in `cards.json` is not re-sent.
- **Anki closed or AnkiConnect missing at write time**: `open -a Anki`, poll `version` on `127.0.0.1:8765` for 30 seconds. Still down: keep `cards.json`, print the add-on install instructions (code `2055492159`) and the retry command `/anki-cards --retry <slug>`. No `.txt` fallback.
- **AnkiConnect with an API key**: read from `ANKICONNECT_API_KEY`; sent as `key` in every request. (Open: first-contact permission behaviour, see spike.)
- **Reviews on mobile**: `sync` after `addNotes`; failure is reported in one line and ignored.

## Verdict

Already committed - see Situation.

Cheaper paths considered:
- Prompt plus Anki `.txt` import (the reference author's first version) - keeps the generic-card problem the flow exists to remove.
- An existing Anki MCP server (`timKnds/anki-mcp`, `ankimcp/anki-mcp-server`) - covers writing cards, not the quiz filter, and adds an MCP dependency to replace the handful of AnkiConnect calls a short script makes. Revisit if `anki-cards` grows past adding notes.
- Do it by hand for ten sources first - the reference author did, over months; the friction points are known and recorded in Evidence.
- Buy - no product does read → quiz → gaps → Anki over local files. NotebookLM and Gemini produce summaries, not cards, and keep the data.

## Success

- Worked if: cards tagged `learn-flow` reviewed in Anki reach 30 per week, sustained three consecutive weeks, across at least four sources - by 2026-11-01. The 30 and the four are targets set here, not measured; adjust at review.
- Early signal: within two weeks, three sources go end to end (`results.json` and `cards.json` present, notes in Anki) with nothing retyped. Going wrong looks like quizzes taken and `cards.json` never written (the filter works, the second step is skipped), or notes added while `findCards "tag:learn-flow rated:7"` stays at 0 (created, not reviewed).
- Review: 2026-11-01 - Carlos, with `findCards "tag:learn-flow rated:7"` against AnkiConnect.
- Instrumentation: the tag is the only build work; an `anki-cards --stats` convenience that runs the query is optional (Roadmap).

## Boundary

In: three skills (`ingest-source`, `quiz-me`, `anki-cards`), the file contracts between them, two HTML templates, the local-server script, the study-folder convention, an install script and a README.
Out: Obsidian - decided out by Carlos before this document. A summarise-with-timestamps skill - a later member of the collection; `content.md` anchors are designed so it can consume them. Visual design of the quiz beyond a fixed template - Shape → Reference UI is the design. Scanned-PDF OCR - fail loudly instead. Plugin manifest and marketplace publishing - the layout stays compatible; add when publishing. Editing or browsing existing Anki notes - `anki-cards` only adds.

## Prior art

- The reference author - a 15-minute YouTube video on combining Claude Code and Anki, watched during discovery, not kept in the repository - taken as-is: quiz as relevance filter, a `Source` field holding a timestamped YouTube link. His reported failures (retyping misses, `.txt` imports, direct database writes) are each closed by a decision below. What he found unnecessary: a Chrome extension for transcripts, replaced by `youtube-transcript-api`.
- Anki MCP servers (`timKnds/anki-mcp`) - the shape that repeats: AnkiConnect over HTTP, deck derived from a path, duplicate check against notes already in Anki, a record of processed inputs. Taken: dedupe against Anki, not only against local files. None has a quiz step, so the filter is the part with no precedent.
- Claude Code skills reference - `${CLAUDE_SKILL_DIR}` for script paths, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)` to avoid per-run prompts, `SKILL.md` under 500 lines, `description` plus `when_to_use` capped at 1,536 characters. Constraints, not options. Amended 2026-09-16 by tlc-plan: the skills are built with `skill-architect`, whose `validate_skill.py` hard-fails a `description` over 1,024 characters and requires `license` and `metadata.author` / `metadata.version` in the frontmatter, so 1,024 is the binding cap and those three fields are added to every `SKILL.md`. `argument-hint` and `disable-model-invocation` are Claude Code extensions, not Agent Skills spec fields; packaging for claude.ai would reject them, which is accepted (Boundary: personal, Claude Code).
- Plugins reference - a repo whose skills live in `skills/<name>/SKILL.md` already has the plugin layout; a `.claude-plugin/plugin.json` later exposes them as `/<plugin>:<skill>` without moving files.

## Shape

Three self-contained skills under `skills/`, joined by files in `$STUDY_DIR/<slug>/` instead of by an orchestrator. Each human checkpoint (answer the quiz, approve the cards) is a fixed HTML template served by the same short script, which serves a folder, waits for one POST, writes the file and exits, so the background task ending is what hands control back to Claude. Anki is reached only through AnkiConnect. Changing later: adding a field to a contract is free, renaming one costs three edits, and the note types are the one door that does not reopen cheaply.

Amended 2026-10-06 by Carlos (`.tasks/anki-english-vocab.md`): a fourth skill, `anki-english-vocab`, sits outside this flow (no study folder, no quiz). It shares the AnkiConnect client with `anki-cards` through `shared/ankiconnect.py`, so those two skills are no longer self-contained: they need `shared/` beside `skills/`, which the symlink install provides.

```mermaid
erDiagram
  STUDY_FOLDER ||--|| CONTENT_MD : holds
  STUDY_FOLDER ||--|| META_JSON : holds
  META_JSON ||--o{ OUTLINE_ITEM : lists
  CONTENT_MD ||--o{ QUESTION : "generated into questions.json"
  QUESTION ||--o| ANSWER : "results.json"
  ANSWER ||--o{ CARD : "flag=keep → cards.json"
  CARD ||--o| ANKI_NOTE : "addNotes → note_id"
  ANKI_DECK ||--o{ ANKI_NOTE : contains
  ANKI_NOTE_TYPE ||--o{ ANKI_NOTE : "Learn Basic | Learn Cloze"
```

### Reference UI (transcribed)

The quiz template follows the reference author's quiz app, transcribed here on 2026-09-16 from his screenshots (not kept in the repository). This section is the design; there is no other.

- Question view: small-caps counter `QUESTION 2 OF 17`; the prompt as a heading; four options as full-width buttons in a 2×2 grid, the selected one filled blue; `SUBMIT` (green) and `SKIP →` (yellow) under the options before answering. After answering, a left-bordered band: `Correct!` (green) or `Skipped` (yellow) on the first line, `Correct answer: 85` on the second; then `← PREVIOUS` (outlined) and `NEXT QUESTION →` (blue). Free answers show the accepted alternatives as `Purposive sampling OR Purposive OR Purposeful sampling`.
- Results view: heading `Quiz Results`; a boxed score `YOUR SCORE` / `5 / 17` / `29% · 12 skipped`; section `QUESTION BREAKDOWN` with a `SELECT ALL` checkbox and `17 of 17 selected` on the right; per question a checkbox, `Question 15` with a `CORRECT` / `SKIPPED` badge, the prompt, `Your answer: Skipped`, `Correct answer: …`.
- Not carried over: the `Quiz App` landing with `CHOOSE QUIZ FILE` / `START QUIZ` (questions are injected into the template); the `ACTIONS` row `RETAKE QUIZ` / `NEW QUIZ` and the `EXPORT RESULTS` row `CSV` / `LLM REVIEW` / `ANKI CARDS` (replaced by the POST to the local server and by the commands).
- Added over the reference: `I GUESSED` toggle beside `SUBMIT`, `SHOW HINT` on free questions, `<n> free answers pending review`, `FINISH NOW`, and the checkbox meaning keep (⭐) rather than "include in export".
- Visual style, as seen in the screenshots (values approximate, chosen to match by eye): page background warm off-white (cream, close to `#f5f3ee`); content in one centred card with a 2 px solid black border on white, generous padding; body text in a humanist sans-serif (IBM Plex Sans look), prompt in bold at heading size; small labels (`QUESTION 2 OF 17`, `YOUR SCORE`, `QUESTION BREAKDOWN`, `SELECT ALL`, `17 of 17 selected`) in a monospace face, uppercase, letter-spaced, mid-grey; option buttons with a 2 px black border on white, left-aligned text, the selected one filled mid-blue (close to `#6b9bd2`) with white text and a hard offset black shadow (about 4 px right and down, no blur); action buttons in the same hard-shadow style: `SUBMIT` green (close to `#8fbc8f`), `SKIP →` yellow (close to `#f0c060`), `NEXT QUESTION →` the same blue, `← PREVIOUS` outlined white; feedback band with a 4 px left border and a pale tint of its colour (pale green for `Correct!`, pale yellow for `Skipped`) and the label in the border colour, bold; results score in a bordered box with the number in very large monospace; breakdown rows tinted pale green (correct) or pale yellow (skipped) with a matching left border and a small filled badge (`CORRECT`, `SKIPPED`) in white on that colour; checkboxes large, square, black when checked. No rounded corners anywhere, no gradients, no icons.

### Adds

- `skills/ingest-source/SKILL.md` - frontmatter `name: ingest-source`, `argument-hint: "<url | file.pdf | file.md> [--dir <study dir>]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`. Description triggers: "ingest", "fetch the transcript", "extract this article", "normalize this source". Writes `content.md` + `meta.json`, prints the slug.
- `skills/ingest-source/scripts/ingest.py` - PEP 723 script (`uv run`), dispatches on input: `youtube.com|youtu.be` → `youtube-transcript-api`; `.pdf` → `pymupdf`; other `http(s)` → `defuddle parse <url> --markdown --json`; `.md|.txt` → copy. Exit 0 with slug on stdout; exit 3 with a one-line reason when no text is obtainable.
- `skills/ingest-source/references/anchors.md` - the anchor rules below, with one example per source type.
- `skills/quiz-me/SKILL.md` - `name: quiz-me`, `argument-hint: "<url | file | slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]"`. Description triggers: "quiz me", "test me on this", "check what I remember". Steps: ingest if raw source → scope → generate `questions.json` → `build_quiz.py` → `serve_and_wait.py` in background → on exit, grade free answers → report → offer `anki-cards`.
- `skills/quiz-me/assets/quiz-template.html` - single file, no CDN; questions injected as `<script id="quiz-data" type="application/json">`; question view (options, free-text input, "show hint", "I guessed" toggle, submit, skip, previous/next), results view (score, pending count, ⭐/✗ per question, "finish now", submit); `localStorage` key `quiz:<slug>`.
- `skills/quiz-me/scripts/build_quiz.py` - injects `questions.json` into the template, writes `quiz.html`.
- `skills/quiz-me/scripts/serve_and_wait.py` - `--dir <folder> --page <html> --post <path> --out <file> --timeout 7200`; binds `127.0.0.1` on a free port, opens the browser, exits 0 after the first valid POST, exits 2 on timeout. Same-origin, so no CORS.
- `skills/quiz-me/references/question-rules.md` - mix 70% mcq / 30% free; one fact per question; distractors plausible; free questions carry `hint` and `accept`; every question carries `source_ref`; default 15 questions (`--n`), scaled down to 8 for under 1,500 words; same language as the source unless `--lang`.
- `skills/anki-cards/SKILL.md` - `name: anki-cards`, `argument-hint: "<slug> [--resume] [--retry] [--stats]"`. Description triggers: "make the cards", "send to Anki", "create flashcards from the quiz". Steps: draft → `build_approval.py` → `serve_and_wait.py` → `anki.py add`.
- `skills/anki-cards/assets/approve-template.html` - deck `<select>` (options injected from `deckNames`, default `meta.json.anki.deck`), one row per card with editable front/back/source, keep/drop toggle, type badge (basic/cloze), "Approve N cards" posts `{deck, cards}` to `/approve`.
- `skills/anki-cards/scripts/build_approval.py` - injects `cards.draft.json` + deck list into the template, writes `approve.html`.
- `skills/anki-cards/scripts/serve_and_wait.py` - copy of the `quiz-me` script, so each skill installs alone.
- `skills/anki-cards/scripts/anki.py` - AnkiConnect client over `http://127.0.0.1:8765`, API version 6, header-less JSON POST, optional `key` from `ANKICONNECT_API_KEY` (amended 2026-10-06: the client moves to `shared/ankiconnect.py`, `anki.py` imports it). Subcommands: `ensure-running` (`open -a Anki`, poll `version` 30 s), `decks` (`deckNames`), `ensure-models` (`modelNames`, `createModel` ×2), `add <cards.json>` (`createDeck`, `addNotes`, write `note_id`s, `sync`), `stats` (`findCards "tag:learn-flow rated:7"`).
- `skills/anki-cards/references/card-rules.md` - one fact per card; unambiguous front; cloze for lists and sequences; no yes/no; source line always present; keep the source language.
- `skills/anki-cards/references/note-types.md` - `Learn Basic`: fields `Front`, `Back`, `Source`, one template `Card 1`; `Learn Cloze`: `isCloze: true`, fields `Text`, `Extra`, `Source`. CSS and templates as literals.
- `install.sh` - symlinks each `skills/*` into `~/.claude/skills/`, idempotent; `--uninstall`.
- `README.md` - the flow in ten lines, prerequisites (`uv`, `defuddle`, Anki + AnkiConnect `2055492159`), the three commands.
- Study folder `$STUDY_DIR/<slug>/` (default `~/study`): `content.md`, `meta.json`, `questions.json`, `quiz.html`, `results.json`, `cards.draft.json`, `approve.html`, `cards.json`.
- Contract `meta.json`:

  ```json
  {
    "slug": "karpathy-intro-to-llms",
    "source_type": "youtube | web | pdf | markdown",
    "source": "https://youtu.be/zjkBMFhNj_g",
    "title": "Intro to Large Language Models",
    "lang": "en",
    "fetched_at": "2026-09-16T14:02:00-03:00",
    "words": 9800,
    "duration_s": 3599,
    "outline": [{ "id": "s1", "title": "Chapter title", "anchor": "12:34" }],
    "anki": { "deck": "Learn" }
  }
  ```

  `duration_s` only for youtube; `outline` from chapters (youtube), headings (web, markdown) or pages grouped in tens (pdf).
- Contract `content.md` anchors: youtube - `[mm:ss](https://youtu.be/<id>?t=<seconds>)` at the start of every chapter and at least every 60 s; pdf - `<!-- p.N -->` before each page's text; web and markdown - headings kept, anchor is the heading text. The quiz generator reads only `content.md`; anchors are how `source_ref` is derived.
- Contract `questions.json`:

  ```json
  {
    "slug": "karpathy-intro-to-llms",
    "generated_at": "2026-09-16T14:05:00-03:00",
    "scope": "all",
    "lang": "en",
    "questions": [{
      "id": "q1",
      "type": "mcq | free",
      "prompt": "...",
      "options": ["...", "...", "...", "..."],
      "answer": "...",
      "accept": ["alternative wording"],
      "hint": "shown on demand, free questions only",
      "explanation": "...",
      "source_ref": { "label": "12:34", "url": "https://youtu.be/zjkBMFhNj_g?t=754" }
    }]
  }
  ```

  `scope` is `"all"` or a list of outline ids. `options` only for mcq. `source_ref.url` is absent for pdf and markdown (`label` is `p.4` or `§ Heading`).
- Contract `results.json` (written by the page, then updated by grading):

  ```json
  {
    "slug": "karpathy-intro-to-llms",
    "submitted_at": "2026-09-16T14:30:00-03:00",
    "answers": [{
      "id": "q1",
      "user_answer": "text or option, null when skipped",
      "skipped": false,
      "guessed": false,
      "hint_used": false,
      "correct": null,
      "grader_note": "filled by quiz-me for free answers",
      "flag": "keep | drop"
    }]
  }
  ```

  `correct` is `true|false` for mcq at submit time and `null` for free until graded.
- Contract `cards.draft.json` and `cards.json` (same schema; `approved`, `note_id`, `added_at` filled on the way):

  ```json
  {
    "slug": "karpathy-intro-to-llms",
    "deck": "Learn",
    "cards": [{
      "id": "c1",
      "question_id": "q1",
      "type": "basic | cloze",
      "front": "...",
      "back": "...",
      "source": "12:34 — https://youtu.be/zjkBMFhNj_g?t=754",
      "tags": ["learn-flow", "src::karpathy-intro-to-llms"],
      "approved": true,
      "note_id": 1726500000000,
      "added_at": "2026-09-16T14:40:00-03:00"
    }]
  }
  ```

  For cloze, `front` holds the `{{c1::...}}` text and `back` the `Extra` field.

### Changes

- Nothing - the repository has no code yet.

### Leaves

- Obsidian, summarise-with-timestamps, quiz visual design, OCR, plugin manifest, editing existing Anki notes - all in Boundary Out.

The heavier shape, a `learn` orchestrator skill over a persistent local app that hosts quiz, approval and an Anki proxy in one process, wins only if the flow runs several times a day and the two commands become the friction; today it runs once per source, so it does not.

Also in the field, for perspective and not as candidates: an Anki MCP server - removed by dependency weight for a handful of calls; Anki `.txt` import - removed by the import step it reintroduces and by Carlos's prior decision; writing `collection.anki2` directly - removed by corruption risk while Anki is open.

## Roadmap

| Block | Delivers | Clarity |
|---|---|---|
| Contracts, study folder, `install.sh`, README skeleton | The four JSON schemas and the anchor rules as files in the repo; `install.sh` symlinks; a source can be dropped into `~/study/<slug>/` by hand and read by the next block | clear |
| `quiz-me` | Template, `build_quiz.py`, `serve_and_wait.py`, question rules, grading step, `--resume`; works from a hand-written `content.md` before ingest exists | clear |
| `ingest-source` | `ingest.py` with the four adapters, outline and anchors, exit codes; `quiz-me` accepts raw sources | clear, with one spike on YouTube access |
| `anki-cards` | Approval template, `build_approval.py`, `anki.py`, note types, dedupe, `sync`, `--resume`, `--retry` | clear, with one spike on AnkiConnect first contact |
| `anki-cards --stats` | The Success query as a command | open, optional |

## Decisions

| Decision | Choice | Why this | Alternative, and what would make it win | Reversibility |
|---|---|---|---|---|
| Skill set | `ingest-source`, `quiz-me`, `anki-cards`; no orchestrator; `quiz-me` invokes `ingest-source` on raw input and offers `anki-cards` after grading | Two human gates already split the flow; an orchestrator is a three-line prompt plus one more description competing for triggers | `learn` orchestrator; wins if Carlos types the same two commands several times a day | reversible |
| Skill names | folders `skills/ingest-source`, `skills/quiz-me`, `skills/anki-cards`; `name` equals folder | `ingest` alone triggers on data pipelines; `quiz-me` matches the natural phrase; `anki-cards` names the destination | earlier names `ingest` / `anki-flashcards`; `learn-*` prefix; wins if the collection needs family grouping | reversible (rename folder + symlink) |
| Audience | personal, portable: `STUDY_DIR` env with default `~/study`; no user-specific path in any file; deps declared in scripts | Publishing later costs nothing; hardcoding costs a rewrite | plugin layout now (`.claude-plugin/plugin.json`); wins the day someone else installs it | reversible |
| Install | `install.sh` symlinking `skills/*` into `~/.claude/skills/` | Matches the existing convention on this machine (`~/.agents/skills` → `~/.claude/skills`) | `claude --plugin-dir .`; wins when namespacing is wanted | reversible |
| Intermediate contract | `content.md` with inline anchors + `meta.json` (schema in Shape) | Quiz reads one file; anchors travel with the text; `meta.json` carries only source-level data and the outline | anchors in `meta.json` as offsets; wins never, offsets break on any edit | costly |
| Source refs | `source_ref: {label, url?}` on every question, inherited by the card's `Source` field as `"<label> — <url|path>"` | The reference author's Source field, made automatic | free-text refs; loses on clickability | reversible |
| Feedback loop | `serve_and_wait.py` per checkpoint: serve folder on `127.0.0.1:<free port>`, one POST, write file, exit 0; run as a Claude Code background task so exit re-invokes Claude; timeout 7200 s → exit 2 | Zero retyping; same-origin so no CORS; exit is the notification | copy-results button; wins if background tasks prove unreliable in the harness | reversible |
| Question types | mixed, 70% `mcq` / 30% `free`; free carry `hint` and `accept` | Recognition alone hides gaps; hint keeps free questions answerable | mcq only; wins never given Carlos's prior decision | reversible |
| Free grading | by `quiz-me` after the POST; writes `correct` + `grader_note`; page shows mcq score + pending count | Decided by Carlos before this document; the page cannot grade prose | self-grading in the page; wins if grading latency annoys | reversible |
| Confidence | "I guessed" toggle at answer time, before reveal; `guessed: true` | After the reveal everyone "knew it" | on results page; wins never | reversible |
| Hint semantics | `hint_used: true` counts as a gap candidate, default ⭐ | A fact you needed a hint for is not recalled | hint neutral; wins if hints turn out to be trivial | reversible |
| Triage | on the results page: `flag: keep|drop`; defaults ⭐ for wrong, skipped, guessed, hint-used | Question, answer and key visible together; `results.json` arrives triaged | terminal triage; wins never | reversible |
| Quiz scope | ask only when `words > 6000` or `duration_s > 1800`; outline picker, "all" preselected; `--sections` bypasses | Below the threshold there is one sensible answer | always ask; wins if short sources also need partial quizzes | reversible |
| Abandoned quiz | `localStorage` key `quiz:<slug>` restores answers; "finish now" marks rest skipped; `--resume <slug>` restarts the server without regenerating | A 17-question quiz abandoned at 12 should not restart | no resume; wins never | reversible |
| Re-quiz | generator receives `cards.json` as exclusion list; `questions.json`, `quiz.html`, `results.json` overwritten; `cards.json` append-only | What is already in Anki, Anki drills | `runs/<timestamp>/`; wins if history of attempts is wanted | reversible |
| Anki integration | AnkiConnect only, `http://127.0.0.1:8765`, `version: 6`; `key` from `ANKICONNECT_API_KEY` when set | Decided by Carlos before this document; no SQLite writes | `.txt` import; wins never | costly |
| Anki closed | `open -a Anki` + poll `version` 30 s; still down → keep `cards.json`, print add-on code `2055492159`, offer `--retry` | One path, zero manual steps in the common case | wait for the user; wins on Linux/Windows where `open -a` differs (Open) | reversible |
| Note types | create `Learn Basic` (`Front`, `Back`, `Source`) and `Learn Cloze` (`isCloze: true`; `Text`, `Extra`, `Source`) via `createModel` when missing | Identifiable cards; Carlos's existing note types untouched | reuse an existing type; wins if Carlos already has a Source field type | one-way (renaming after cards exist is manual) |
| Deck | chosen per study in the approval page dropdown (`deckNames`), default `meta.json.anki.deck`, then last used; `createDeck` if typed new | "Ask each study" without a terminal question | fixed `Learn::<slug>`; wins if the dropdown becomes a habit of always picking the same | reversible |
| Dedupe | `addNotes` with `allowDuplicate: false`, `duplicateScope: "deck"`; skip cards whose `question_id` already has `note_id` in `cards.json` | Anki-side and local-side, cheap | `findNotes` by front text; wins if cross-deck duplicates matter | reversible |
| Tags | `learn-flow`, `src::<slug>` | Success query needs one tag; slug tag isolates a source | none | reversible |
| Sync | `sync` after `addNotes`; failure reported, ignored | Daily reviews may be on another device | none | reversible |
| Approval | HTML page (`approve.html`) with inline edit + keep/drop + deck; POST writes `cards.json` | Chosen by Carlos over terminal list; same server script | terminal list; wins if the second template proves costly | reversible |
| Language | questions and cards in the source language; `--lang xx` overrides | Exact terms, no translation drift | always pt-BR; wins never | reversible |
| Skill invocation flags | all three model-invocable and user-invocable; `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)` in each; plus `license`, `metadata.author`, `metadata.version` (required by `skill-architect`, amended 2026-09-16) | `quiz-me` must be able to invoke the other two on "yes"; the approval page is the gate on side effects | `disable-model-invocation: true` on `anki-cards`; wins if an unwanted write ever happens | reversible |
| Scripts runtime | Python via `uv run` with PEP 723 inline deps; `defuddle` via the installed Node CLI | Nothing to install globally on a portable machine | pure-Python HTML extraction (`trafilatura`); wins if `defuddle` is not on the target machine | reversible |

## Needs a spike

1. Can `youtube-transcript-api` fetch a transcript from this network without a proxy? - blocked: the youtube adapter needs a proxy option or a "paste the transcript" fallback; works: adapter as specified. Stops after one video. Amended 2026-09-16 by tlc-plan: no reference video id is recorded, so the spike uses any public video with captions.
2. AnkiConnect first contact from a non-browser client: does it prompt, need `apiKey`, or accept? - prompts: document the one-time click in README; needs key: `ANKICONNECT_API_KEY` becomes required; accepts: nothing. Stops after one successful `addNotes` from `anki.py`. Amended 2026-09-16 by tlc-plan: the README (BlueGreenMagick mirror) documents `requestPermission`, returning `{"permission": "granted" | "denied", "requireApiKey": bool, "version": 6}`; the spike starts with that call.

## Open

Low impact. A default was taken; the diff is where it gets reviewed.

1. Question count - default 15, 8 under 1,500 words, `--n` overrides.
2. Mix ratio - 70% mcq / 30% free.
3. Slug rule - kebab-case of the title, max 60 characters, `-2` suffix on collision.
4. Markdown input - copied into the study folder as `content.md`, headings become the outline.
5. Server port - first free port above 8000; printed in the terminal.
6. Timeout - 7200 s for both pages.
7. Non-macOS "open Anki" - `open -a Anki` on macOS only; elsewhere print instructions.
8. `canAddNotesWithErrorDetail` - not verified in the README mirrors read; use `canAddNotes` unless the installed version documents it. Amended 2026-09-16 by tlc-plan: absent from the BlueGreenMagick mirror README; `canAddNotes` (result: list of booleans) is the pre-check.
9. Plugin manifest - not now; when added, `name: "skills"` would namespace as `/skills:quiz-me`, so pick the plugin name then.
10. `--stats` - optional block; the query itself is the review tool.

## Sources

- Carlos's six prior decisions, listed in Situation - the product answers this document builds on.
- The reference author's video and quiz screenshots (not in the repository) - the reference flow and its quiz UI, transcribed in Shape → Reference UI; settles the states the template must have (skip, previous/next, per-question checkbox).
- https://code.claude.com/docs/en/skills - frontmatter fields, `${CLAUDE_SKILL_DIR}`, `allowed-tools`, 500-line and 1,536-character limits.
- https://code.claude.com/docs/en/plugins - `skills/<name>/SKILL.md` layout, `.claude-plugin/plugin.json`, namespacing.
- AnkiConnect README, read via mirrors (https://github.com/BlueGreenMagick/anki-connect, https://github.com/ankicommunity/anki-desktop-addon-connect; canonical https://git.sr.ht/~foosoft/anki-connect returned 502 during this session) - `addNotes` options, `createModel` params, `deckNames`, `modelNames`, `createDeck`, `findNotes`, `findCards`, `sync`, `version`, port 8765, Anki must be running.
- https://github.com/timKnds/anki-mcp - dedupe-against-Anki and processed-input tracking patterns; no quiz step.
- `defuddle parse --help`, `uvx --from youtube-transcript-api youtube_transcript_api --help`, `uv run --with pymupdf` - run on this machine, 2026-09-16.
