---
name: anki-cards
description: Turns the gaps of a finished quiz into Anki flashcards. Reads results.json and questions.json of a study folder, drafts one card per answer flagged keep, opens an approval page in the browser (edit text, choose the deck, keep or drop each card), then writes the approved cards to Anki through AnkiConnect with duplicate checking, tags and sync, recording every note_id in cards.json. Use when the user says "make the cards", "send to Anki", "create flashcards from the quiz", "add these to Anki", runs /anki-cards with a slug, answers yes to quiz-me's offer, or wants to resume an approval page or retry a write that failed because Anki was closed. Do NOT use for quizzing (quiz-me skill), for fetching a source into a study folder (ingest-source skill), for editing or browsing notes already in Anki, or for exporting a .txt to import by hand.
argument-hint: "<slug> [--resume] [--retry]"
allowed-tools: "Bash(${CLAUDE_SKILL_DIR}/scripts/* *)"
license: MIT
metadata:
  author: Carlos Eduardo Ribeiro
  version: 1.0.0
---

# anki-cards

Turn the `keep` answers of a graded quiz (`$STUDY_DIR/<slug>/results.json`, default `$STUDY_DIR` is `~/study`) into cards: draft them into `cards.draft.json`, let the user approve them in the browser, write the approved ones to Anki through AnkiConnect and record every `note_id` in `cards.json`. No `.txt` export, no writing into the collection file: when Anki is unreachable the approved cards wait in `cards.json` for `--retry`.

You write exactly one file by hand: `cards.draft.json`. Every other file comes from the scripts, so run them instead of reproducing their work.

## Arguments

`$ARGUMENTS` holds the slug and the flags: `<slug> [--resume] [--retry]`.

| Flag | Meaning | Default |
| --- | --- | --- |
| `<slug>` | folder name under `$STUDY_DIR`, the one `quiz-me` just used | required |
| `--resume` | serve the existing `approve.html` again, draft nothing | off |
| `--retry` | send the cards in `cards.json` that are `approved` and still have no `note_id`; draft nothing, serve nothing | off |

## Workflow

### Step 1: Prepare

Run, passing the arguments through unchanged:

```bash
${CLAUDE_SKILL_DIR}/scripts/prepare.py $ARGUMENTS
```

It prints one JSON object: `folder`, `slug`, `mode` (`draft` | `resume` | `retry`), `deck`, `lang`, `first_id`, `excluded` (question ids already in Anki), `keep` (one entry per answer to card, in `questions.json` order, each with the question, the correct answer, the explanation, what the user answered and the ready-made `source` line) and `files`.

- Exit 1: print its stderr line to the user and stop. This covers a missing study folder, a missing or ungraded `results.json` (the line names the expected path), nothing to card (every answer `drop`, or every `keep` already in Anki), and `--resume` or `--retry` with nothing to do.
- `mode: retry`: jump to Step 7.
- `mode: resume`: jump to Step 5.

### Step 2: Open Anki and read the decks

Anki is needed at write time anyway, so open it now and the approval page gets the real deck list:

```bash
${CLAUDE_SKILL_DIR}/scripts/anki.py ensure-running --slug <slug>
${CLAUDE_SKILL_DIR}/scripts/anki.py decks
```

- `ensure-running` exit 0: run `decks`; its stdout is the JSON list for Step 4.
- `ensure-running` exit 1 (Anki or the add-on still absent after 30 s, permission denied, API key required): show its stdout to the user in one short paragraph, then continue with the deck list `[]`. The page still offers the draft's deck and a free-text field; Step 7 runs `ensure-running` again.

### Step 3: Draft `cards.draft.json`

1. Read `${CLAUDE_SKILL_DIR}/references/card-rules.md` (one card per answer, one fact per card, basic or cloze, source, language, the JSON shape).
2. For every entry of `keep`, write one card (a second one only for a list or sequence that deserves its own cloze). Use the `source` string of the entry unchanged, `tags: ["learn-flow", "src::<slug>"]`, ids counting up from `first_id`, and the language `lang`.
3. Write `<folder>/cards.draft.json` with `slug`, `deck` (both as printed) and `cards`. No `approved`, `note_id` or `added_at`.

This overwrites the previous draft. `cards.json` is never written by hand.

### Step 4: Build the approval page

```bash
${CLAUDE_SKILL_DIR}/scripts/build_approval.py <folder> --decks '<json list from Step 2>'
```

It validates the draft against the contract (slug, deck, ids, one card at least per `keep` question, no card for a `drop` or already-carded question, `questions.json` order, `basic` | `cloze`, `{{c1::` on cloze fronts, non-empty `back` and `source`, the exact `source` string, the exact tags) and writes `approve.html` with the draft and the deck list embedded. The page loads nothing from the network.

- Exit 1: stderr holds one line with every problem, prefixed by the card id. Fix `cards.draft.json` and run it again. Stop after three failed attempts and show the user the last line.
- Exit 0: it prints the path of `approve.html`.

### Step 5: Serve and wait

Run the server as a background task. Its exit is what hands control back to you; do not poll, do not sleep, do not read `cards.json` before it exits.

```bash
${CLAUDE_SKILL_DIR}/scripts/serve_and_wait.py --dir <folder> --page approve.html --post /approve --out cards.json --timeout 7200
```

Use the Bash tool with `run_in_background: true`. The first line on stdout is the URL (`http://127.0.0.1:<port>/approve.html`); the script also opens it in the default browser. Tell the user the URL, that each card can be edited in place, that the deck comes from the dropdown or the typed name, and that the page waits for up to two hours. Then end your turn. Edits and keep/drop choices persist in the page (`localStorage`), so a closed tab loses nothing.

The page posts the deck and the kept cards; the server appends them to `cards.json` with `approved: true` and never rewrites a card already there, so nothing already recorded is lost. A card id already in `cards.json` (the same draft approved from another page) is refused and the page shows the reason.

### Step 6: After the server exits

- Exit 2 (timeout): print `Cards not approved. Run /anki-cards --resume <slug> to reopen the page; your edits are kept in the browser.` and stop.
- Exit 0: `cards.json` is written. Continue.

### Step 7: Write to Anki

Run the three commands in this order, each only when the previous one exited 0:

```bash
${CLAUDE_SKILL_DIR}/scripts/anki.py ensure-running --slug <slug>
${CLAUDE_SKILL_DIR}/scripts/anki.py ensure-models
${CLAUDE_SKILL_DIR}/scripts/anki.py add <folder>/cards.json
```

- `ensure-running` exit 1: print its stdout as is (the add-on code `2055492159`, the install steps and the line `/anki-cards --retry <slug>`) and stop. `cards.json` is untouched and the retry sends exactly the approved cards still without a `note_id`.
- `ensure-models` creates `Learn Basic` and `Learn Cloze` when missing (payloads in `references/note-types.md`) and never modifies a type that exists.
- `add` creates the deck, checks every pending card with `canAddNotes`, sends the allowed ones in one `addNotes` call, writes each `note_id` and `added_at` back, records the chosen deck in `meta.json.anki.deck`, calls `sync`, and prints one report line: `added X · skipped Y (already in Anki) · rejected Z (duplicate in deck) · failed W`. Show that line to the user as printed, plus the `sync failed` line when there is one. A failed `sync` still exits 0.
- Any exit 1 from `ensure-models` or `add`: print the stderr line and `/anki-cards --retry <slug>`; nothing was written to `cards.json` before `addNotes` answered.

## Examples

### Example 1: straight after a quiz

User answers yes when `quiz-me` offers to run `/anki-cards purposive-sampling-study`.
Actions:

1. `prepare.py purposive-sampling-study` → `mode: draft`, `deck: Learn`, `lang: en`, `first_id: c1`, 3 entries in `keep`.
2. `anki.py ensure-running --slug purposive-sampling-study` exits 0 (Anki was open); `anki.py decks` → `["Default", "Learn"]`.
3. Read `card-rules.md`; write `cards.draft.json` with `c1`, `c2`, `c3` (`q3` becomes a cloze because the answer is a three-step sequence).
4. `build_approval.py <folder> --decks '["Default", "Learn"]'` → `approve.html`.
5. `serve_and_wait.py ... --post /approve --out cards.json --timeout 7200` in the background; tell the user the URL; end the turn.
6. Server exits 0. `ensure-running`, `ensure-models` (creates both types on this first run), `add` → `added 3 · skipped 0 (already in Anki) · rejected 0 (duplicate in deck) · failed 0`.

Result: three notes tagged `learn-flow` and `src::purposive-sampling-study` in the deck `Learn`, their ids in `cards.json`.

### Example 2: re-quiz, some facts already carded, Anki closed

User says: `/anki-cards karpathy-intro-to-llms`
Actions:

1. `prepare.py` → `excluded: ["q2", "q7"]` (already have a `note_id`), `first_id: c6`, 4 entries in `keep`.
2. `ensure-running` runs `open -a Anki`, Anki answers after 6 s; `decks` → `["Default", "Learn", "Learn::ML"]`.
3. Draft `c6`..`c9`; build; serve; the user drops one card, types the deck `Learn::ML`, approves 3.
4. `add` → `added 3 · skipped 5 (already in Anki) · rejected 0 (duplicate in deck) · failed 0`; `meta.json.anki.deck` becomes `Learn::ML`.

Result: `cards.json` holds the 5 old cards and the 3 new ones, all with a `note_id`.

### Example 3: add-on missing, then retry

User says: `/anki-cards uv`
Actions: Steps 1-6 run; at Step 7 `ensure-running` exits 1 after 30 s and prints the install steps with the code `2055492159` and `/anki-cards --retry uv`. Print that and stop. The user installs the add-on, restarts Anki and says `/anki-cards --retry uv`: `prepare.py --retry uv` → `mode: retry`; Step 7 runs and sends the approved cards still without a `note_id`.
Result: `added 4 · skipped 0 (already in Anki) · rejected 0 (duplicate in deck) · failed 0`.

### Example 4: resume after the timeout

User says: `/anki-cards --resume uv`
Actions: `prepare.py --resume uv` → `mode: resume`; serve the existing `approve.html` in the background. Nothing is redrafted; the page restores the edits from `localStorage`.
Result: the URL, then the flow continues at Step 6 when the server exits.

## Troubleshooting

### `results.json not found; run /quiz-me <slug> first. Expected: ...`

Cause: the quiz was not taken or not submitted for this slug.
Solution: print the line as is; the user runs `/quiz-me <slug>`.

### `results.json is not graded yet (correct is null on q3, q9)`

Cause: `quiz-me` stopped before grading the free answers.
Solution: finish `/quiz-me <slug>` (it resumes at grading when `results.json` exists), then run this skill again.

### `cards.draft.json invalid: c2: source must be '12:34 — https://youtu.be/...'`

Cause: the source line was retyped instead of copied from the `keep` entry.
Solution: copy the `source` string printed by `prepare.py` verbatim.

### `cards.draft.json invalid: keep answers without a card: q5`

Cause: a `keep` entry was skipped while drafting.
Solution: add at least one card for every entry in `keep`; a question the user chose to keep is never dropped by the drafter, only on the page.

### `AnkiConnect denied this client. Click Yes in the Anki dialog...`

Cause: the add-on asked for permission on first contact and the dialog was dismissed.
Solution: bring Anki to the front, click Yes, run `/anki-cards --retry <slug>`.

### `AnkiConnect requires an API key`

Cause: `apiKey` is set in the add-on config.
Solution: export `ANKICONNECT_API_KEY` with that value in the shell that runs Claude Code, then `/anki-cards --retry <slug>`.

### The page says `Server closed. Run /anki-cards --resume <slug>`

Cause: the user pressed the button after the two-hour timeout (exit 2).
Solution: run the skill with `--resume`; the edits are still in the page.

### `rejected N (duplicate in deck)` in the report line

Cause: a note with the same first field already exists in that deck (`allowDuplicate: false`, `duplicateScope: "deck"`).
Solution: nothing to do; those cards keep `note_id: null` in `cards.json` and are drafted again on the next quiz only if the user keeps the question again. To force them, edit the front on the approval page next time.
