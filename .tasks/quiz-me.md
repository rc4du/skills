# quiz-me: quiz from a study folder, triage into results.json

> Build the skill files with **skill-architect**; turn the criteria into checks with **tlc-implement**.
> Every criterion below becomes a check with a proof, referenced by its number. Nothing under
> `Unresolved` gets settled while building.

## Intent

Today a card is made in one of two ways: paste the source into a chatbot and get generic cards covering everything, or write cards by hand while reading. Carlos pays with time per card and with a deck that drills what he already knows. The reference author's own run scored 5/17 with 12 skipped (`.design/learning-flow.md`, Evidence), and the friction he reports in his video is retyping misses into the model and importing a `.txt` into Anki every time. Carlos already reviews daily, so the habit that makes cards worth anything exists; card creation is the missing half. Cards per week today: not measured.

When this ships, `/quiz-me <slug>` turns a study folder (`content.md` + `meta.json`, written by hand until `ingest-source` exists) into a quiz page in the browser, collects the answers and the keep/drop triage into `results.json` with nothing retyped, grades the free answers, prints the gap list, and offers the next step. It also delivers what the other two skills read: the four file contracts, `install.sh`, and the README. Raw sources (URL, PDF) arrive with the `ingest-source` task; writing to Anki arrives with the `anki-cards` task.

25 criteria in 6 slices · 0 one-way doors (4 costly contracts) · 9 open, of which 0 block

## Criteria

### Questions from a study folder

1. Given `$STUDY_DIR/<slug>/content.md` and `meta.json` exist and `meta.json.words` is 1,500 or more, when `/quiz-me <slug>` runs without `--n`, then `questions.json` is written with exactly 15 questions, `slug` equal to the folder name, `lang` equal to `meta.json.lang`, `scope: "all"`, and `generated_at` in ISO 8601 with offset.
2. Given `meta.json.words` is under 1,500, when `/quiz-me <slug>` runs, then `questions.json` holds exactly 8 questions; `--n 20` yields exactly 20 in either case.
3. Always, in `questions.json`: the mcq count is `round(0.7 × n)` with Python rounding (15 → 10 mcq and 5 free; 8 → 6 and 2; 20 → 14 and 6); every mcq has exactly 4 `options` with `answer` among them and no `hint`; every free question has a non-empty `hint` and a non-empty `accept` list; every question has an `explanation` and a `source_ref.label` copied from an anchor present in `content.md` (`mm:ss`, `p.N`, or `§ <heading>`), with `source_ref.url` equal to `https://youtu.be/<id>?t=<seconds>` for `source_type: youtube`, equal to `meta.json.source` for `web`, and absent for `pdf` and `markdown`.
4. When `--lang pt` is passed, then `questions.json.lang` is `"pt"` and the prompts are in Portuguese; without the flag, prompts are in `meta.json.lang`.
5. Given `cards.json` exists in the folder, when `/quiz-me <slug>` runs, then the generation step reads `cards.json` and instructs the generator to exclude the facts it holds; after the run `cards.json` is byte-identical, and `questions.json`, `quiz.html` and any previous `results.json` are overwritten.

### Scope for long sources

6. Given `meta.json.words` > 6,000 or `meta.json.duration_s` > 1,800 and no `--sections`, then before generating, quiz-me asks exactly one question listing every outline item as `<id> <title>` with "all" preselected, and `scope` becomes `"all"` or the list of chosen ids.
7. Given the source is under both thresholds, then no scope question is asked and `scope` is `"all"`.
8. When `--sections 1,3` is passed, then no question is asked, `scope` is `["s1", "s3"]`, and every `source_ref` lies between the anchors of `s1` and `s3` and the next outline item.

### The quiz page

9. When `build_quiz.py <folder>` runs, then `quiz.html` is one file with no `<script src>` or `<link href>` pointing at a URL, and the content of `questions.json` is embedded verbatim in `<script id="quiz-data" type="application/json">`.
10. While a question is open, the page shows `QUESTION i OF N`, the prompt, four full-width option buttons in a 2×2 grid (mcq) or a text input plus a `SHOW HINT` button (free), an `I GUESSED` toggle beside `SUBMIT`, `SKIP →`, and `← PREVIOUS` / `NEXT QUESTION →`; the correct answer is not rendered before submit. After `SUBMIT` or `SKIP`, a band shows `Correct!`, `Incorrect` or `Skipped` and `Correct answer: <answer>` (free questions: `<answer> OR <accept…>`) plus the explanation, and the guessed toggle is locked.
11. Always, every answer, skip, hint reveal and guessed toggle is written to `localStorage["quiz:<slug>"]`, and reloading the page restores the same question index and every recorded answer.
12. While the results view is open, it shows `Quiz Results`, `YOUR SCORE <mcq correct> / <mcq count>`, `<pct>% · <k> skipped`, `<f> free answers pending review`, `QUESTION BREAKDOWN` with `SELECT ALL` and `<k> of <N> selected`, and per question a keep checkbox (⭐ = keep, unchecked = drop), a `CORRECT` / `INCORRECT` / `SKIPPED` badge, `Your answer:` and `Correct answer:`; the checkbox defaults to keep when `correct === false`, `skipped`, `guessed` or `hint_used`, and to drop when the answer is correct and none of those; `FINISH NOW` and `SUBMIT` are the only actions.
13. When `FINISH NOW` is clicked, then every unanswered question gets `skipped: true` and `user_answer: null` and the results view opens.
14. When `SUBMIT` is clicked on the results view, then the page POSTs to `/results` a body matching the `results.json` contract: `slug`, `submitted_at` in ISO 8601, and one `answers` entry per question id with `user_answer` (null when skipped), `skipped`, `guessed`, `hint_used`, `correct` (`true|false` for mcq, `null` for free), `grader_note: null`, and `flag` `"keep"` or `"drop"`.

### The local server

15. When `serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200` runs, then it binds `127.0.0.1` on the first free port at or above 8000, prints `http://127.0.0.1:<port>/quiz.html` on stdout, opens that URL in the default browser, and serves only files under `<folder>`.
16. When a POST to `/results` carries a JSON body whose `slug` equals the folder name and whose `answers` has exactly one entry per question id in `questions.json`, then the server writes the body to `results.json`, responds `200`, and exits `0`.
17. If no valid POST arrives within 7,200 s, then the server exits `2`, and quiz-me prints `/quiz-me --resume <slug>`.
18. When `/quiz-me --resume <slug>` runs, then `questions.json` and `quiz.html` are byte-identical to before, the server is started again, and the page opens with the answers stored in `localStorage`. Amended 2026-09-23 by Carlos during tlc-implement: `localStorage` belongs to the origin, so the answers come back when the new server binds the port the old one used, which criterion 15's first free port at or above 8000 gives whenever the ports below it are as they were; a resume that lands on another port starts from empty answers, accepted rather than built around.
19. While two quizzes for different slugs run at once, each server holds its own port and each page writes its own `localStorage` key.

### Grading and report

20. When the server exits `0`, then quiz-me grades every free answer against `answer` and `accept`, writes `correct` (`true|false`) and a non-empty `grader_note` into `results.json`, and prints the final score `<correct> / <N>` and the gap list: every answer with `flag: "keep"` as `<id> <source_ref.label> — <prompt>`.
21. Given at least one answer has `flag: "keep"`, then quiz-me asks exactly one yes/no question: run `/anki-cards <slug>` now. Given none has, it prints that there is nothing to card and stops without asking.

### Skill files, contracts, install, README

22. `skills/quiz-me/SKILL.md` frontmatter holds `name: quiz-me`, `argument-hint: "<url | file | slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license`, `metadata.author`, `metadata.version: 1.0.0`, and a single-line `description` of at most 1,024 characters containing "quiz me", "test me on this" and "check what I remember"; the body is at most 500 lines and `validate_skill.py skills/quiz-me` exits 0.
23. The four contracts (`meta.json`, `content.md` anchors, `questions.json`, `results.json`) exist as one file in the repository with the literal examples from `.design/learning-flow.md`, and `skills/quiz-me/references/question-rules.md` states: 70% mcq / 30% free, one fact per question, plausible distractors, `hint` and `accept` on free questions, `source_ref` on every question, 15 questions by default and 8 under 1,500 words, source language unless `--lang`.
24. When `install.sh` runs, then every `skills/<name>` directory is symlinked to `~/.claude/skills/<name>`; a second run changes nothing and exits 0; `install.sh --uninstall` removes only symlinks that point into this repository.
25. `README.md` holds the flow in at most ten lines, the prerequisites (`uv`, `defuddle`, Anki with AnkiConnect add-on `2055492159`), and the three commands with their argument hints.

## Out of scope

- Raw sources (`/quiz-me <url | file.pdf | file.md>`) - the `ingest-source` task adds the adapter and the hand-off; until then the argument is a slug.
- What happens on "yes" to criterion 21 - the `anki-cards` task adds the invocation.
- `RETAKE QUIZ`, `NEW QUIZ`, `CSV`, `LLM REVIEW`, `ANKI CARDS` and the `CHOOSE QUIZ FILE` picker from the reference UI - replaced by the POST and by the commands; Carlos decided the local server before the design.
- Visual design beyond the fixed template - `.design/learning-flow.md` → Shape → Reference UI is the design.
- Obsidian, summarise-with-timestamps, OCR, plugin manifest - Boundary Out in the source.
- Packaging for claude.ai uploads - `argument-hint` is not an Agent Skills spec field; the source accepts Claude Code only.

## Observable

| Surface | Decision | Landing |
| --- | --- | --- |
| screen `quiz.html` question view | empty state | n/a - `questions.json` always holds 8 or more questions (2) |
| screen `quiz.html` question view | loading state | n/a - data is embedded in the file (9) |
| screen `quiz.html` question view | error state | n/a - no request is made before submit |
| screen `quiz.html` question view | unauthorised state | n/a - loopback only (15) |
| screen `quiz.html` question view | ordering | 10 - `questions.json` order |
| screen `quiz.html` question view | destructive action confirms | n/a - `SKIP` is reversible with `← PREVIOUS` |
| screen `quiz.html` results view | empty state | n/a - reached only with N ≥ 8 answers or skips (13) |
| screen `quiz.html` results view | error state (POST fails, server gone) | Unresolved 8 |
| screen `quiz.html` results view | ordering | 12 - question order |
| screen `quiz.html` results view | destructive action confirms | n/a - `FINISH NOW` only marks skips; `SUBMIT` is the confirmation |
| API `POST /results` | response shape | 16 |
| API `POST /results` | error shape and codes | Unresolved 2 |
| API `POST /results` | who may call it | 15 - bound to `127.0.0.1` |
| API `POST /results` | versioning | n/a - page and server ship together |
| API `POST /results` | rate limit | n/a - one caller, one POST |
| command `/quiz-me` | output format | 20, 21 |
| command `/quiz-me` | every flag and its default | 2 (`--n`), 4 (`--lang`), 8 (`--sections`), 18 (`--resume`) |
| command `/quiz-me` | exit codes | n/a - a skill, not a process; the scripts carry the codes |
| command `/quiz-me` | fails halfway | 17; missing folder Unresolved 3 |
| command `serve_and_wait.py` | output | 15 |
| command `serve_and_wait.py` | flags and defaults | 15 - all five flags, `--timeout 7200` |
| command `serve_and_wait.py` | exit codes | 16 (`0`), 17 (`2`) |
| command `serve_and_wait.py` | fails halfway | 17 |
| command `build_quiz.py` | output | 9 |
| command `build_quiz.py` | flags | 9 - `<folder>` only |
| command `build_quiz.py` | exit codes | Unresolved 9 |
| command `install.sh` | output, flags, exit codes | 24; collision with a real directory Unresolved 7 |
| document `README.md` | structure, depth, next action | 25 |
| document `SKILL.md`, `question-rules.md`, contracts file | structure | 22, 23 |

## Swept

- validation: 16 (POST body), 3 (question shape)
- failure modes: 17 (timeout), 13 (abandon)
- idempotency and retry: 18 (`--resume` regenerates nothing), 24 (`install.sh` twice)
- authorization: 15 - loopback bind; single local user, nothing else applies
- concurrency and ordering: 19; same slug served twice at once - Unresolved 6
- data lifecycle: 5 - `questions.json`, `quiz.html`, `results.json` overwritten per run, `cards.json` never touched here, nothing deleted
- external-dependency failure: n/a - no network call in this task; a browser that fails to open still leaves the URL printed (15)
- state transitions: 14 → 20 (`correct: null` becomes `true|false` for free answers)
- observability: 15 (URL on stdout), 20 (report), 17 (resume hint)

## Impact

| Front | What changes |
|---|---|
| domain | new term: `study folder` - `$STUDY_DIR/<slug>/`, one per source, holds every file of the flow; lives under `~/study` by default |
| domain | new term: `slug` - folder name and key of every contract and of `localStorage`; kebab-case of the title, at most 60 characters |
| domain | new term: `source_ref` - `{label, url?}` on every question, inherited by the card's `Source` field |
| domain | new term: `flag` - `keep` or `drop`, set on the results page; `keep` is what becomes a card |
| domain | new term: `scope` - `"all"` or a list of outline ids, recorded in `questions.json` |
| stored data | nothing to migrate - nothing exists |

## Decided

| Decision | Shape | Alternative rejected |
|---|---|---|
| `meta.json` contract | `{slug, source_type: youtube\|web\|pdf\|markdown, source, title, lang, fetched_at, words, duration_s?, outline: [{id, title, anchor}], anki: {deck}}` - literal in `.design/learning-flow.md` Shape | anchors as offsets in `meta.json` - break on any edit of `content.md` |
| `content.md` anchors | youtube `[mm:ss](https://youtu.be/<id>?t=<s>)` at every chapter start and at least every 60 s; pdf `<!-- p.N -->` before each page; web and markdown keep headings, the heading text is the anchor | separate anchor file - the generator would read two files |
| `questions.json` contract | `{slug, generated_at, scope, lang, questions: [{id, type: mcq\|free, prompt, options?, answer, accept?, hint?, explanation, source_ref: {label, url?}}]}` | a bare array with `source_ref` as a string (the earlier draft) - no slug, lang or scope, and a string ref is not clickable |
| `results.json` contract | `{slug, submitted_at, answers: [{id, user_answer, skipped, guessed, hint_used, correct, grader_note, flag: keep\|drop}]}` | the earlier draft's `confidence: knew\|guessed\|wrong` and `flag: star\|skip\|null` - conflates correctness with confidence, and a null flag has no default |
| Checkpoint pattern: `serve_and_wait.py --dir --page --post --out --timeout` | serves a folder on `127.0.0.1:<free port ≥ 8000>`, one valid POST, writes `--out`, exit 0; timeout exit 2; run as a background task so its exit re-invokes Claude; copied verbatim by `anki-cards` | copy-results button - retyping; persistent local app - only wins if the flow runs several times a day |
| Skill frontmatter shape | `name`, `description` (single line, ≤ 1,024 chars), `argument-hint`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license`, `metadata.author`, `metadata.version` - precedent for the three skills | plugin layout with `.claude-plugin/plugin.json` - wins the day someone else installs it |

## Relations

```mermaid
erDiagram
  STUDY_FOLDER ||--|| CONTENT_MD : holds
  STUDY_FOLDER ||--|| META_JSON : holds
  META_JSON ||--o{ OUTLINE_ITEM : lists
  STUDY_FOLDER ||--o| QUESTIONS_JSON : "overwritten per run - decision 3"
  QUESTIONS_JSON ||--|{ QUESTION : contains
  QUESTION ||--o| ANSWER : "results.json, one per question id - decision 4"
```

## Surface

| Route | In | Out | Status | Criteria |
|---|---|---|---|---|
| `/quiz-me <slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]` | slug, flags | `questions.json`, `quiz.html`, `results.json`, terminal report | n/a | 1-8, 18, 20, 21 |
| `serve_and_wait.py --dir --page --post --out --timeout` | folder, page, POST path, out file, seconds | URL on stdout, `--out` file | `0`, `2` | 15-17 |
| `POST /results` | `results.json` body | - | `200` | 14, 16 |
| `build_quiz.py <folder>` | folder with `questions.json` | `quiz.html` | `0` | 9 |
| `install.sh [--uninstall]` | - | symlinks | `0` | 24 |

## Sources

- `.design/learning-flow.md` - **binding**: Situation (Carlos's six prior decisions), Journey steps 2-7, States, Decisions table, the four contracts in Shape. Amended 2026-09-16 (description cap, frontmatter fields, spike notes, reference UI inlined).
- `.design/learning-flow.md` → Shape → Reference UI - **binding for the interface**, the transcription of the reference quiz app: question view `QUESTION 2 OF 17`, prompt as heading, four options as full-width buttons in a 2×2 grid, `SUBMIT` (green) and `SKIP →` (yellow) before answering; after answering a left-bordered band `Correct!` / `Skipped` with `Correct answer: 85`, then `← PREVIOUS` and `NEXT QUESTION →`; results view `Quiz Results`, `YOUR SCORE 5 / 17`, `29% · 12 skipped`, `QUESTION BREAKDOWN`, `SELECT ALL` with `17 of 17 selected`, per question a checkbox, `Question 15` + `SKIPPED` badge, prompt, `Your answer: Skipped`, `Correct answer: Purposive sampling OR Purposive OR Purposeful sampling`. Not carried over: the `Quiz App` file picker, `RETAKE QUIZ`, `NEW QUIZ`, `CSV`, `LLM REVIEW`, `ANKI CARDS`. The same section carries the visual style (cream background, 2 px black borders, hard offset shadows, monospace uppercase labels, the green / yellow / blue roles); criteria 10 and 12 render it.
- https://code.claude.com/docs/en/skills - read 2026-09-16: `argument-hint`, `allowed-tools` with `${CLAUDE_SKILL_DIR}` patterns, `description` + `when_to_use` cap 1,536, 500-line guidance; `argument-hint` and `disable-model-invocation` are Claude Code extensions to the Agent Skills spec.
- `~/.claude/skills/skill-architect/SKILL.md` and `scripts/validate_skill.py` - read 2026-09-16: `description` hard cap 1,024, `license` and `metadata.author` / `metadata.version` required, no README inside the skill folder, `SKILL.md` under 500 lines.

This task is the record of decision. If a linked document diverges, ask before building.

## Unresolved

| # | Kind | Question | Until answered |
|---|---|---|---|
| 1 | open | Default flag for a free answer not yet graded, answered without hint, not guessed: keep or drop? | 12 written with keep; the approval page is the second gate |
| 2 | open | Response to an invalid POST on `/results` | Written: `400` with body `{"error": "<reason>"}` and the server keeps waiting |
| 3 | open | `/quiz-me <slug>` when `$STUDY_DIR/<slug>/` does not exist | Written: print the expected path and stop; raw sources arrive with `ingest-source` |
| 4 | open | Frontmatter `license`: `MIT` (repo `LICENSE`) or `CC-BY-4.0` (skill-architect default)? | 22 written with `MIT`; the validator does not check the value |
| 5 | open | `--sections 1,3` refers to outline ids `s1`, `s3`? | 8 written that way |
| 6 | open | Two servers for the same slug at once | Written: no lock; the first valid POST wins, the other waits until timeout |
| 7 | open | `install.sh` finds a real directory, not a symlink, at `~/.claude/skills/<name>` | Written: left untouched, reported on stderr, exit 0 |
| 8 | open | Results view when the POST fails because the server already exited | Written: the page shows `Server closed. Run /quiz-me --resume <slug>` and keeps the answers in `localStorage` |
| 9 | open | `build_quiz.py` exit code when `questions.json` is missing or invalid | Written: exit 1, one line on stderr |
