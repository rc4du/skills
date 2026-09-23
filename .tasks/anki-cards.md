# anki-cards: gaps into approved cards, written through AnkiConnect

> Build the skill files with **skill-architect**; turn the criteria into checks with **tlc-implement**.
> Every criterion below becomes a check with a proof, referenced by its number. Nothing under
> `Unresolved` gets settled while building.

## Intent

After a quiz, the gaps sit in `results.json` and nothing turns them into cards. The substitute is the reference author's: retype the misses into a chat, import a `.txt` into Anki, or write into the collection database directly, which corrupts `collection.anki2` while Anki is open (`.design/learning-flow.md`, Evidence and Prior art). Each card still costs a manual step, and nothing stops the same fact from being added twice across sessions. The Success measure of the flow - cards tagged `learn-flow` reviewed in Anki, 30 per week for three consecutive weeks by 2026-11-01 - cannot start counting until cards land in Anki with that tag.

When this ships, `/anki-cards <slug>` drafts cards only for the answers flagged `keep`, shows them in an approval page with inline edit, deck choice and keep/drop, and writes the approved ones to Anki through AnkiConnect with duplicate checking, tags, and `sync`, recording each `note_id` in `cards.json`. Anki closed, AnkiConnect missing, or a later retry are handled without a `.txt` fallback.

19 criteria in 5 slices · 1 one-way door · 11 open, of which 1 blocks and 1 blocks go-live

## Criteria

### Draft from the triage

1. Given `results.json` with `correct` filled for every answer and `questions.json` in the folder, when `/anki-cards <slug>` runs, then `cards.draft.json` is written matching the contract: `slug`, `deck` equal to `meta.json.anki.deck`, and for every answer with `flag: "keep"` one or more cards with `id` `c<n>`, `question_id`, `type` `basic` | `cloze`, `front`, `back`, `source` equal to `"<source_ref.label> — <source_ref.url>"` or, without a url, `"<source_ref.label> — <meta.json.source>"`, `tags: ["learn-flow", "src::<slug>"]`, and no `approved`, `note_id` or `added_at`; answers with `flag: "drop"` yield no card.
2. Given `cards.json` exists, then no card is drafted for a `question_id` that already carries a non-null `note_id` there.
3. Always, in the draft: every `cloze` card has `{{c1::` in `front` and its `back` holds the `Extra` text; every card's text is in `questions.json.lang`; `source` is non-empty on every card; cards appear in `questions.json` order.

### Approve in the browser

4. When `anki.py decks` runs with Anki up, then it prints the `deckNames` result as a JSON list on stdout and exits 0.
5. When `build_approval.py <folder> --decks <json list>` runs, then `approve.html` is one file with no external URL, holding a deck `<select>` whose options are the deck list plus the draft's `deck` when missing from it, preselected on the draft's `deck`, a text field to type a new deck name, and one row per card with a `basic` / `cloze` badge, editable `front`, `back` and `source`, a keep/drop toggle defaulting to keep, and a single button `Approve N cards` where N is the live count of kept cards.
6. When `Approve N cards` is clicked, then the page POSTs `{"deck": "<chosen or typed name>", "cards": [<kept cards with their edited text>]}` to `/approve`, the server writes `cards.json` holding every card already in `cards.json` plus the posted cards with `approved: true` and `deck` set to the posted name, responds `200`, and exits 0.
7. Always, `skills/anki-cards/scripts/serve_and_wait.py` is byte-identical to `skills/quiz-me/scripts/serve_and_wait.py`, and is run with `--page approve.html --post /approve --out cards.json --timeout 7200`.
8. When `/anki-cards --resume <slug>` runs, then `cards.draft.json` is byte-identical to before and `approve.html` is served again.

### Write to Anki

9. When `anki.py ensure-running` runs, then a `version` request to `http://127.0.0.1:8765` answering `6` exits 0 at once; otherwise `open -a Anki` is run and `version` is polled every 1 s for 30 s; if still unanswered, the exit code is 1, stdout carries the add-on code `2055492159` with the install steps and the line `/anki-cards --retry <slug>`, and `cards.json` is untouched. Amended 2026-09-23 by Carlos during tlc-implement: a `version` answer other than `6` counts as unanswered (same path, the steps say install or update); an answer carrying an AnkiConnect error counts as answered, so `requestPermission` reports the refusal (for example a required `ANKICONNECT_API_KEY`) at once with exit 1 instead of 30 s of polling.
10. When `anki.py ensure-models` runs, then `modelNames` is read; `Learn Basic` missing → `createModel` with `modelName: "Learn Basic"`, `inOrderFields: ["Front", "Back", "Source"]`, one template named `Card 1`; `Learn Cloze` missing → `createModel` with `modelName: "Learn Cloze"`, `isCloze: true`, `inOrderFields: ["Text", "Extra", "Source"]`; a model that exists is never modified.
11. When `anki.py add <cards.json>` runs, then `createDeck` is called for `deck`, `canAddNotes` is called for every card with `approved: true` and no `note_id`, the cards it returns `true` for go in one `addNotes` call with `deckName` = `deck`, `modelName` `Learn Basic` (fields `Front`, `Back`, `Source`) or `Learn Cloze` (fields `Text`, `Extra`, `Source`), `tags` from the card, and `options: {"allowDuplicate": false, "duplicateScope": "deck"}`; each returned id is written to that card's `note_id` with `added_at` in ISO 8601, a `null` leaves `note_id` null; `sync` is then called; the last line printed is `added X · skipped Y (already in Anki) · rejected Z (duplicate in deck) · failed W`.
12. If `sync` returns an error, then one line reports it and the exit code stays 0.
13. Given `ANKICONNECT_API_KEY` is set, then every request body carries `key: "<value>"`; unset, no `key` field is sent.
14. When `/anki-cards --retry <slug>` runs, then steps 9-11 run for the cards in `cards.json` with `approved: true` and `note_id` null, and nothing else is drafted or sent.
15. When the yes/no question of `.tasks/quiz-me.md` criterion 21 is answered yes, then the `anki-cards` skill is invoked with `<slug>` in the same turn.

### Empty and missing input

16. Given `results.json` has no answer with `flag: "keep"`, then `/anki-cards <slug>` prints that there is nothing to card and exits without writing `cards.draft.json`; given `results.json` is absent, it prints the expected path and stops.

### Spike and skill files

17. The first `addNotes` from `anki.py` on this machine succeeds after a `requestPermission` call; when that call returns `requireApiKey: true` or a dialog has to be clicked once in Anki, the README states it.
18. `skills/anki-cards/SKILL.md` frontmatter holds `name: anki-cards`, `argument-hint: "<slug> [--resume] [--retry]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license`, `metadata.author`, `metadata.version: 1.0.0`, and a single-line `description` of at most 1,024 characters containing "make the cards", "send to Anki" and "create flashcards from the quiz"; the body is at most 500 lines and `validate_skill.py skills/anki-cards` exits 0.
19. `skills/anki-cards/references/card-rules.md` states: one fact per card, unambiguous front, cloze for lists and sequences, no yes/no questions, source line always present, source language kept; `skills/anki-cards/references/note-types.md` holds the two `createModel` payloads of criterion 10 with the CSS and the card templates as literals.

## States

```mermaid
stateDiagram-v2
    [*] --> drafted: flag keep, no note_id in cards.json (1, 2)
    drafted --> approved: Approve N cards, kept (6)
    drafted --> [*]: dropped on the page - not written (Unresolved 1)
    approved --> added: addNotes returns an id (11)
    approved --> approved: addNotes returns null or canAddNotes false - retry later (11, 14)
    added --> added: re-quiz - excluded from drafting (2)
```

## Out of scope

- `anki-cards --stats` (`findCards "tag:learn-flow rated:7"`) - the source marks the block optional; the query is the review tool by hand.
- Editing or browsing existing Anki notes - the skill only adds (Boundary Out).
- A `.txt` import fallback when AnkiConnect is down - rejected by Carlos before the design; `--retry` is the path.
- Reusing an existing note type of Carlos's - rejected in Decisions; wins only if a type with a `Source` field already exists.
- Cross-deck duplicate detection - `duplicateScope: "deck"` is the decision; `findNotes` by front text wins only if cross-deck duplicates matter.
- Non-macOS "open Anki" - `open -a Anki` only; elsewhere print instructions (source, Open 7).

## Observable

| Surface | Decision | Landing |
| --- | --- | --- |
| screen `approve.html` | empty state | n/a - 16 stops before the page is built |
| screen `approve.html` | loading state | n/a - data embedded (5) |
| screen `approve.html` | error state (POST fails, server gone) | Unresolved 11 |
| screen `approve.html` | unauthorised state | n/a - loopback only (7, quiz-me 15) |
| screen `approve.html` | density and ordering | 3, 5 - one row per card, `questions.json` order |
| screen `approve.html` | destructive action confirms | n/a - drop is reversible until the button; `Approve N cards` is the confirmation and shows N |
| screen `approve.html` | deck list when Anki is down at draft time | Unresolved 9 |
| API `POST /approve` | response shape | 6 |
| API `POST /approve` | error shape and codes | existing - `serve_and_wait.py` is the quiz-me script; its Unresolved 2 applies |
| API `POST /approve` | who may call it, versioning, rate limit | n/a - loopback, ships with the page, one POST |
| API AnkiConnect (called, not exposed) | request shape, key | 10, 11, 13 |
| command `/anki-cards` | output format | 11 (report line), 16 |
| command `/anki-cards` | every flag and its default | 8 (`--resume`), 14 (`--retry`) |
| command `/anki-cards` | exit codes | n/a - a skill; `anki.py` carries them (9) |
| command `/anki-cards` | fails halfway | 9 (`cards.json` kept, retry printed), 11 (`null` ids stay retryable) |
| command `anki.py decks \| ensure-running \| ensure-models \| add` | output, flags, exit codes | 4, 9, 10, 11; exit code when Anki stays down Unresolved 2 |
| command `build_approval.py` | output, flags | 5; exit code on missing draft Unresolved 4 |
| document `card-rules.md`, `note-types.md`, `SKILL.md` | structure | 18, 19 |
| collection `cards.json` | grouping, naming, ordering, duplicates | 1 (ids `c<n>`), 2 (one note per `question_id`), 6 (append), 11 (`note_id` on success) |

## Swept

- validation: 11 (`canAddNotes` before `addNotes`), 6 (POST body written as posted)
- failure modes: 9 (Anki down), 11 (`null` id), 12 (`sync`)
- idempotency and retry: 2 (drafting), 14 (`--retry` sends only unsent cards), 11 (`allowDuplicate: false` on Anki's side)
- authorization: 13 (`key` when the add-on requires it); loopback bind from quiz-me 15
- concurrency and ordering: n/a - one `addNotes` batch, one run per slug at a time; two approval servers for the same slug Unresolved 5
- data lifecycle: 6 (`cards.json` append-only), 1 (`cards.draft.json` overwritten per run); nothing is deleted locally or in Anki
- external-dependency failure: 9 (Anki or add-on absent), 12 (`sync`), Unresolved 6 (first contact), Unresolved 7 (add-on not installed)
- state transitions: States diagram - 1, 2, 6, 11, 14
- observability: 11 (report line), 9 (install steps and retry command), 12 (`sync` line)

## Impact

| Front | What changes |
|---|---|
| domain | new term: `Learn Basic`, `Learn Cloze` - note types created in Carlos's Anki collection; every card written by this flow binds to them |
| domain | new term: `learn-flow` tag - the Success query `tag:learn-flow rated:7` counts only notes carrying it |
| domain | new term: `note_id` - Anki's id written back into `cards.json`; `quiz-me` (its criterion 5) and this task (2) branch on its presence |
| stored data | Anki collection: two new models and a deck created on first run; nothing existing is modified |
| stored data | local: nothing to migrate |

## Decided

| Decision | Shape | Alternative rejected |
|---|---|---|
| Note types | `createModel {"modelName": "Learn Basic", "inOrderFields": ["Front", "Back", "Source"], "cardTemplates": [{"Name": "Card 1", …}]}` and `createModel {"modelName": "Learn Cloze", "isCloze": true, "inOrderFields": ["Text", "Extra", "Source"], …}` - one-way: renaming a type or a field after cards exist is a manual operation in Anki | reuse an existing type - Carlos's types have no `Source` field, and cards would not be identifiable |
| Anki integration | AnkiConnect only: JSON POST to `http://127.0.0.1:8765`, `"version": 6`, optional `key` from `ANKICONNECT_API_KEY`; actions `version`, `requestPermission`, `deckNames`, `createDeck`, `modelNames`, `createModel`, `canAddNotes`, `addNotes`, `sync` | writing `collection.anki2` - corrupts the collection while Anki is open; `.txt` import - reintroduces the manual step |
| `cards.json` / `cards.draft.json` contract | `{slug, deck, cards: [{id, question_id, type: basic\|cloze, front, back, source, tags, approved?, note_id?, added_at?}]}`; for cloze `front` holds the `{{c1::…}}` text and `back` the `Extra` field - consumed by `quiz-me` as the exclusion list | separate `runs/<timestamp>/` history - wins only if attempt history is wanted |

## Relations

```mermaid
erDiagram
  ANSWER ||--o{ CARD : "flag keep - decision 3"
  CARD ||--o| ANKI_NOTE : "addNotes, note_id - decision 2"
  ANKI_DECK ||--o{ ANKI_NOTE : contains
  ANKI_NOTE_TYPE ||--o{ ANKI_NOTE : "Learn Basic | Learn Cloze - decision 1"
```

## Surface

| Route | In | Out | Status | Criteria |
|---|---|---|---|---|
| `/anki-cards <slug> [--resume] [--retry]` | slug, flags | `cards.draft.json`, `approve.html`, `cards.json`, notes in Anki, report line | n/a | 1-3, 8, 11, 14, 16 |
| `POST /approve` | `{deck, cards}` | - | `200` | 6 |
| `anki.py decks` | - | JSON list on stdout | `0` | 4 |
| `anki.py ensure-running` | - | install steps + retry line on failure | `0`, `1` | 9 |
| `anki.py ensure-models` | - | - | `0` | 10 |
| `anki.py add <cards.json>` | `cards.json` | `note_id`s written back, report line | `0` | 11, 12 |
| `build_approval.py <folder> --decks <json>` | folder, deck list | `approve.html` | `0` | 5 |

## Sources

- `.design/learning-flow.md` - **binding**: Journey steps 8-9, States "Duplicate in Anki", "Anki closed", "AnkiConnect with an API key", "Reviews on mobile", "Expired approval page", contract `cards.json`, Decisions "Anki integration", "Anki closed", "Note types", "Deck", "Dedupe", "Tags", "Sync", "Approval", Open 8 (amended 2026-09-16: `canAddNotesWithErrorDetail` absent), Needs a spike 2 (amended: `requestPermission`).
- `.design/learning-flow.md` → Shape → Reference UI - the reference results page; its `ANKI CARDS` export button is what the approval page replaces.
- AnkiConnect README, BlueGreenMagick mirror (`https://raw.githubusercontent.com/BlueGreenMagick/anki-connect/master/README.md`), read 2026-09-16: `createModel` params (`modelName`, `inOrderFields`, `css`, `isCloze`, `cardTemplates` with `Name`/`Front`/`Back`), `addNotes` with `options.allowDuplicate`, `options.duplicateScope`, `duplicateScopeOptions`, result list with `null` per failed note; `canAddNotes` returns a list of booleans; `requestPermission` returns `{permission, requireApiKey, version}`; `key` optional in every request; port 8765, version 6. `canAddNotesWithErrorDetail` is not in that README.
- https://github.com/timKnds/anki-mcp - dedupe against Anki and a record of processed inputs; pattern taken, dependency not.
- `~/.claude/skills/skill-architect/scripts/validate_skill.py` - the frontmatter rules behind criterion 18.

This task is the record of decision. If a linked document diverges, ask before building.

## Unresolved

| # | Kind | Question | Until answered |
|---|---|---|---|
| 6 | blocks | AnkiConnect first contact from `anki.py`: does it prompt, need `apiKey`, or accept? (spike 2) | 11 and 17 cannot be proven until one `addNotes` succeeds; if `requestPermission` returns `requireApiKey: true`, `ANKICONNECT_API_KEY` becomes required and the README says so |
| 7 | blocks go-live | The AnkiConnect add-on (`2055492159`) is not installed in Carlos's Anki (source, Situation: no add-ons) | Every proof can pass against a test profile and no card reaches the real collection until Carlos installs the add-on and restarts Anki |
| 1 | open | Cards dropped on the approval page: omitted from `cards.json`, or written with `approved: false`? | 6 written with omitted, so the next quiz can draft them again |
| 2 | open | Exit code of `anki.py ensure-running` when Anki stays down | 9 written with 1 |
| 3 | open | `/anki-cards <slug>` with zero `keep` flags | 16 written: message, no draft |
| 4 | open | `build_approval.py` exit code when `cards.draft.json` is missing | Written: exit 1, one line on stderr |
| 5 | open | Two approval servers for the same slug at once | Written: no lock; the first valid POST wins |
| 8 | open | "Default deck, then last used": where does "last used" live? | Written: the chosen deck is written back to that study's `meta.json.anki.deck`; a new study starts at `Learn` |
| 9 | open | Approval page when Anki is down at draft time and `deckNames` is unavailable | Written: the `<select>` holds only the draft's deck plus the free-text field; `ensure-running` runs again at write time (9) |
| 10 | open | Card template HTML and CSS literals | Written in `note-types.md` by the builder: Anki's stock Basic and Cloze templates with a `{{Source}}` line on the back |
| 11 | open | Approval page when the POST fails because the server already exited | Written: `Server closed. Run /anki-cards --resume <slug>` |
