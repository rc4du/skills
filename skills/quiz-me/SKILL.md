---
name: quiz-me
description: Quizzes the user on a study folder they already read or watched. Generates questions.json from content.md, builds a self-contained quiz.html, serves it on localhost, collects the answers and the keep/drop triage into results.json with nothing retyped, grades the free answers and prints the gap list. Use when the user says "quiz me", "test me on this", "check what I remember", "make a quiz from what I read", runs /quiz-me with a slug, or wants to resume an unfinished quiz. Do NOT use for making Anki cards (that is the anki-cards skill), for fetching or extracting a source into a study folder (ingest-source skill), or for generic trivia and quiz apps unrelated to a study folder.
argument-hint: "<url | file | slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]"
allowed-tools: "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)"
license: MIT
metadata:
  author: Carlos Eduardo Ribeiro
  version: 1.0.0
---

# quiz-me

Turn a study folder (`$STUDY_DIR/<slug>/content.md` + `meta.json`, default `$STUDY_DIR` is `~/study`) into a quiz in the browser, collect the answers and the keep/drop triage into `results.json`, grade the free answers, print the gap list, offer the next step. The quiz is the filter: only what the user forgot or chose to keep goes on to become a card.

You write exactly one file by hand: `questions.json`. Every other file comes from the scripts, so run them instead of reproducing their work.

## Arguments

`$ARGUMENTS` holds the slug and the flags: `<slug> [--sections 1,3] [--n 15] [--lang xx] [--resume]`.

| Flag | Meaning | Default |
| --- | --- | --- |
| `<url \| file \| slug>` | folder name under `$STUDY_DIR`, or a raw source (`http(s)` URL, existing `.pdf`, `.md` or `.txt` path) that Step 0 ingests first | required |
| `--n N` | number of questions | 15, or 8 when `meta.json.words` is under 1,500 |
| `--lang xx` | language of the prompts | `meta.json.lang` |
| `--sections 1,3` | outline ids to quiz (`s1`, `s3`); skips the scope question | ask when the source is long, else all |
| `--resume` | serve the existing `quiz.html` again, regenerate nothing | off |

## Workflow

### Step 0: Raw source

When the first argument starts with `http://` or `https://`, or is an existing path ending in `.pdf`, `.md` or `.txt`, invoke the `ingest-source` skill with that argument (the Skill tool, `args` = the source as given) before anything else. Its script prints the slug as the only line on stdout.

- Exit 0: use that slug as `<slug>` in every step below. A source ingested before reuses its folder, so its `cards.json` still feeds the exclusion list.
- Exit 2, 3 or 4: print the single stderr line as is and stop. Write nothing, not even `questions.json`.
- Skill not installed: say so, point at `./install.sh` in the skills repository, and stop.

A slug skips this step.

### Step 1: Preflight

Run, passing the arguments through unchanged (the slug from Step 0 in place of a raw source):

```bash
${CLAUDE_SKILL_DIR}/scripts/preflight.py $ARGUMENTS
```

It prints one JSON object: `folder`, `n`, `mcq`, `free`, `quiz_lang`, `ask_scope`, `scope`, `outline`, `sections` (with `line_start` / `line_end` in `content.md` and, with `--sections`, the allowed anchor `labels`), `exclude` (facts already carded), `files`, `resume`, `generated_at`.

- Exit 1: print its stderr line to the user and stop. This covers a missing study folder (the line names the expected path), a raw source, a bad `--sections` id, and `--resume` with nothing to resume.
- `resume: true`: jump to Step 5.
- Use `n`, `mcq`, `free` and `generated_at` exactly as printed. Do not recompute the counts.

### Step 2: Scope

Only when `ask_scope` is `true` (source over 6,000 words or 30 minutes and no `--sections`): ask exactly one question with AskUserQuestion. Put every outline item in the question text as `<id> <title>`, one per line. Options: `all` first, marked recommended, and `Some sections` whose description says to pick Other and type the ids, for example `1,3`. Then:

- `all`: `scope` stays `"all"`.
- ids typed: run `preflight.py <slug> --sections <ids>` (plus the other flags) again to get the allowed `labels` and the line ranges; `scope` is the list it prints, for example `["s1", "s3"]`.

When `ask_scope` is `false`, ask nothing.

### Step 3: Generate `questions.json`

1. Read `${CLAUDE_SKILL_DIR}/references/question-rules.md` (count, mix, one fact per question, distractors, hints, `source_ref`, language, exclusion list, the JSON shape).
2. Read `<folder>/content.md`. With a list scope, read only the line ranges of the chosen sections. The anchors (`[mm:ss](url)`, `<!-- p.N -->`, headings) are inside the text; `source_ref.label` is copied from them.
3. When `exclude` is non-empty, do not ask about the facts on those cards.
4. Write `<folder>/questions.json`: `slug` (folder name), `generated_at` (from preflight), `scope`, `lang` (`quiz_lang`), and `n` questions of which `mcq` are `mcq` and `free` are `free`, in source order.

This overwrites the previous `questions.json`; `cards.json` is never written by this skill.

### Step 4: Build the page

```bash
${CLAUDE_SKILL_DIR}/scripts/build_quiz.py <folder>
```

It validates `questions.json` against the contract (counts, 4 distinct options with the answer among them, no hint on mcq, hint and accept on free, explanation on every question, every `source_ref.label` an anchor of `content.md` inside the chosen sections, `source_ref.url` by source type) and writes `quiz.html` with the JSON embedded verbatim.

- Exit 1: stderr holds one line with every problem, prefixed by the question id. Fix `questions.json` and run it again. Stop after three failed attempts and show the user the last line.
- Exit 0: it prints the path of `quiz.html`.

### Step 5: Serve and wait

Run the server as a background task. Its exit is what hands control back to you; do not poll, do not sleep, do not read `results.json` before it exits.

```bash
${CLAUDE_SKILL_DIR}/scripts/serve_and_wait.py --dir <folder> --page quiz.html --post /results --out results.json --timeout 7200
```

Use the Bash tool with `run_in_background: true`. The first line on stdout is the URL (`http://127.0.0.1:<port>/quiz.html`); the script also opens it in the default browser. Tell the user the URL and that the quiz waits for up to two hours, then end your turn. Answers persist in the page (`localStorage`), so a closed tab loses nothing.

### Step 6: After the server exits

- Exit 2 (timeout): print `Quiz not submitted. Run /quiz-me --resume <slug> to reopen it; your answers are kept in the browser.` and stop.
- Exit 0: `results.json` is written. Continue.

### Step 7: Grade the free answers and report

1. Read `<folder>/results.json` and `<folder>/questions.json`.
2. For every answer whose question is `free` and that is not skipped, judge `user_answer` against `answer` and `accept` with the grading rules at the end of `references/question-rules.md`. Produce one grade per such answer: `{"id": "q3", "correct": true, "grader_note": "one sentence"}`.
3. Run the report, passing the grades on stdin:

```bash
${CLAUDE_SKILL_DIR}/scripts/report.py <folder> --grades - <<'EOF'
[{"id": "q3", "correct": true, "grader_note": "Purposive matches the accepted 'Purposive sampling'."}]
EOF
```

It writes `correct` and `grader_note` into `results.json`, marks skipped free answers `false` with the note `Skipped.`, and prints `Score: <correct> / <N>` followed by the gap list, one line per `keep` answer as `<id> <label> — <prompt>`. Show that output to the user as printed. Exit 1 names the ids still missing a grade; add them and run again.

### Step 8: Offer the next step

- Gap list non-empty: ask exactly one yes/no question with AskUserQuestion: run `/anki-cards <slug>` now? On yes, invoke the `anki-cards` skill with the slug in the same turn. If that skill is not installed, say so and print `/anki-cards <slug>` for later.
- `Gap list: nothing to card`: the report already says so. Stop without asking.

## Examples

### Example 1: short article, whole source

User says: `/quiz-me purposive-sampling-study`
Actions:

1. `preflight.py purposive-sampling-study` → `words: 1200`, `n: 8`, `mcq: 6`, `free: 2`, `ask_scope: false`.
2. Read `content.md` (markdown headings as anchors) and `question-rules.md`; write `questions.json` with 8 questions, `scope: "all"`, `source_ref: {"label": "§ Sampling"}` and no `url`.
3. `build_quiz.py <folder>` → `quiz.html`.
4. `serve_and_wait.py ... --timeout 7200` in the background; tell the user the URL; end the turn.
5. Server exits 0. Grade the 2 free answers, run `report.py` with the grades.

Result: the terminal shows `Score: 6 / 8` and a gap list of 3 lines, then one question whether to run `/anki-cards purposive-sampling-study`.

### Example 2: long video, chosen chapters, re-quiz

User says: `/quiz-me karpathy-intro-to-llms --n 20`
Actions:

1. Preflight: `duration_s: 3599`, `ask_scope: true`, `exclude` holds 4 cards from a previous run.
2. One AskUserQuestion listing `s1 Intro`, `s2 Two files`, ... with `all` recommended; the user types `2,5`.
3. `preflight.py karpathy-intro-to-llms --n 20 --sections 2,5` → `sections` with `line_start`, `line_end` and `labels` for `s2` and `s5`.
4. Read only those line ranges; write 20 questions (14 mcq, 6 free), `scope: ["s2", "s5"]`, every `source_ref.label` an `mm:ss` from those ranges with its `https://youtu.be/<id>?t=<s>` url, none of them about the 4 excluded facts.
5. Build, serve in the background, wait; grade; report.

Result: `Score: 15 / 20`, gap list, the yes/no question.

### Example 3: raw URL

User says: `/quiz-me https://docs.astral.sh/uv/`
Actions: Step 0 invokes `ingest-source` with the URL; its script prints `uv`, exit 0. Then `preflight.py uv` and the flow of Example 1 with `§ <heading>` labels and `source_ref.url` equal to the page URL.
Result: the quiz for the folder `uv`; the next `/quiz-me uv` or `/quiz-me https://docs.astral.sh/uv/` reuses it.

### Example 4: resume after the timeout

User says: `/quiz-me --resume karpathy-intro-to-llms`
Actions: `preflight.py --resume karpathy-intro-to-llms` → `resume: true`; run `serve_and_wait.py` on the existing `quiz.html` in the background. Nothing is regenerated; the page restores the answers from `localStorage`.
Result: the URL, then the flow continues at Step 6 when the server exits.

## Troubleshooting

### `study folder not found: /Users/x/study/<slug>`

Cause: no folder with that slug under `$STUDY_DIR`.
Solution: print the line as is; the user runs `/ingest-source <url | file>` (or `/quiz-me <url | file>`, which ingests first) or creates `content.md` and `meta.json` by hand (`docs/contracts.md` in the repository).

### `questions.json invalid: q4: source_ref.label '13:02' is not an anchor in content.md`

Cause: a label typed from memory instead of copied from the text.
Solution: copy the exact anchor (`mm:ss`, `p.N` or `§ Heading`) from `content.md`; for youtube also copy the anchor's url.

### `questions.json invalid: 15 questions need 10 mcq and 5 free, found 11 mcq`

Cause: the mix drifted while writing.
Solution: convert one mcq into a free question with `hint` and `accept`, or use the counts preflight printed.

### `no free port between 8000 and 8999`

Cause: a thousand ports busy, or a firewall on loopback.
Solution: close other local servers and run Step 5 again.

### The browser did not open

Cause: no default browser, or a headless session.
Solution: the URL printed on stdout is enough; the user opens it by hand. The server keeps waiting.

### The page says `Server closed. Run /quiz-me --resume <slug>`

Cause: the user pressed SUBMIT after the two-hour timeout (exit 2).
Solution: run the skill with `--resume`; the answers are still in the page.

### Two quizzes at once

Each `serve_and_wait.py` takes its own port and each page writes its own `localStorage` key `quiz:<slug>`, so two different slugs run side by side. The same slug served twice has no lock: the first valid POST wins and the other server waits until its timeout.
