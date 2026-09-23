# anki-cards

Sources:

- `.tasks/anki-cards.md` - **binding**: the record of decision; 19 criteria in 5 slices, the Decided table, the Unresolved table with its "Until answered" defaults (6 and 7 resolved by the spike below, 1-5 and 8-11 built as written)
- `.design/learning-flow.md` - **binding**: Journey steps 8-9, States "Duplicate in Anki", "Anki closed or AnkiConnect missing", "AnkiConnect with an API key", "Reviews on mobile", "Expired approval page", Decisions "Anki integration", "Anki closed", "Note types", "Deck", "Dedupe", "Tags", "Sync", "Approval", Open 7 and 8
- `docs/contracts.md` - the literal `cards.draft.json` / `cards.json` and `meta.json.anki.deck` contract every check compares against
- `.tasks/quiz-me.md` criterion 21 - the yes/no question criterion 15 hangs on
- installed AnkiConnect, `~/Library/Application Support/Anki2/addons21/2055492159` (`mod` 1762717231), read 2026-09-23: `addNotes` is all-or-nothing - any failed note rolls the batch back with `deleteNotes` and the call answers an error, never a `null` per note; `canAddNotes` answers one boolean per note; a request without an `Origin` header is `allowed`, so `requestPermission` answers `granted` with no dialog; every action but `requestPermission` compares `key` with the configured `apiKey` (`null` here), so a `key` sent when none is configured is refused; `canAddNotesWithErrorDetail` exists in this version
- spike, 2026-09-16 (memory of that session) - `requestPermission` from `anki.py` answered `granted` with no dialog and no key; `Learn Basic` and `Learn Cloze` were created in Carlos's collection and two notes tagged `src::learn-flow-spike` were added through `anki.py`; `sync` answers `auth not configured`
- conversation, 2026-09-23 - the spike notes had been deleted from the collection, so C43 as first written (read the spike notes back) went red; Carlos chose a live proof that adds one note through `anki.py` to a throwaway deck and deletes it and the deck again
- conversation, 2026-09-23, after round 1 - criterion 9 amended by Carlos to close the Verifier's gap on a `version` answer other than `6`: `version` answering `6` is up; answering another number counts as no answer (open, poll, install-or-update steps); answering an AnkiConnect error counts as up, so `requestPermission` reports the refusal at once instead of 30 s of polling and an install hint for an add-on that is installed. Checks C44-C46 were added in round 2 and keep their numbers inside their slices so round-1 citations stay valid

## Out of scope

- The card text Claude writes - its wording, one-fact discipline and language are LLM output inside a session. The proofs cover what makes it checkable: the inputs `prepare.py` prints, the `build_approval.py` gate every draft must pass before a page exists, and the instructions in `SKILL.md` and `card-rules.md`. A draft's actual language is left to a manual run
- Writing to Carlos's real collection from a test - every write proof runs against a mock AnkiConnect on `ANKICONNECT_URL`; C43 alone writes one untagged note into a deck `learn-flow-test` it creates, refuses to run when that deck already exists, and deletes the note and the deck before it ends, with no `sync`
- `canAddNotesWithErrorDetail` to split `rejected` by cause - criterion 11 names `canAddNotes`; the installed add-on has the richer call, surfaced here rather than built
- `anki-cards --stats`, editing or browsing existing notes, a `.txt` fallback, reusing an existing note type, cross-deck duplicates, non-macOS "open Anki" - task Out of scope

## Landing

Touches `skills/anki-cards/` (`assets/approve-template.html`, `scripts/build_approval.py`, `scripts/serve_and_wait.py`, `scripts/anki.py`, `SKILL.md`, `references/card-rules.md`), the byte-identical `skills/quiz-me/scripts/serve_and_wait.py`, and a new proof runner `tests/test_anki_cards.py` that copies the pattern of `tests/test_ingest_source.py` (a PEP 723 script running pytest on itself). Reuses `ANKICONNECT_URL` for a mock AnkiConnect and `serve_and_wait.py --no-browser` for the page proofs.

| One-way door | Literal shape | Alternative rejected |
| --- | --- | --- |
| The shared server merges on `/approve` | the page POSTs `{"deck": "<name>", "cards": [<kept cards>]}`; `serve_and_wait.py` reads `<dir>/cards.json` at POST time, answers `400` when a posted `id` is already there or repeats in the body, otherwise writes `{slug, deck: <posted>, cards: <existing cards unchanged> + <posted cards with "approved": true>}`; `/results` keeps its verbatim write. Forced by criterion 6 (body shape, merge "on the server") and Unresolved 5 (the first valid POST wins); the first endpoint-specific write in a script both skills share | the baseline: the page embeds `cards.json` at build time and POSTs existing + kept, written verbatim - a `--resume` after a `--retry` writes the stale copy back and loses the `note_id`s the retry recorded, and of two servers the *last* POST wins |

- Nothing else in this change is hard to reverse: the `version` rule of `alive()` (C45, C46), the one-line `sync failed` message, the draft signature in the page's saved state, and the "unambiguous" wording in `card-rules.md` are rewritten by the next edit

## Checks

Proof runner: `tests/test_anki_cards.py` is a PEP 723 script that runs pytest on itself, so every proof is `uv run --script tests/test_anki_cards.py -k <test>`; nothing is installed globally. Scripts run as `sys.executable <script>` subprocesses against a study folder in `tmp_path`. Proofs marked *browser* drive the system Google Chrome headless through Playwright. The proof marked *anki* talks to the real AnkiConnect on `127.0.0.1:8765`, opens Anki through `anki.py ensure-running` when it is closed, and leaves the collection as it found it.

### S1 - Draft from the triage (crit. 1-3) · 5 files · 30 KB · ~7k

**C1** (crit. 1) - On a graded study, `prepare.py <slug>` exits 0 and prints JSON with `mode: "draft"`, `deck` equal to `meta.json.anki.deck`, and `keep` holding exactly the answers flagged `keep`, in `questions.json` order, none flagged `drop`
Proof: `uv run --script tests/test_anki_cards.py -k test_c01_prepare_lists_keep_answers`

**C2** (crit. 1) - Each `keep` entry's `source` is `"<source_ref.label> — <source_ref.url>"`, and `"<source_ref.label> — <meta.json.source>"` when the question has no `url`
Proof: `uv run --script tests/test_anki_cards.py -k test_c02_source_line`

**C3** (crit. 1) - `build_approval.py <folder> --decks <json>` exits 0 and prints the `approve.html` path for a draft holding `slug`, `deck`, ids `c<n>`, two cards for one `keep` answer and one for each other, `type` `basic` and `cloze`, `front`, `back`, the prepared `source`, `tags: ["learn-flow", "src::<slug>"]`, and none of `approved`, `note_id`, `added_at`
Proof: `uv run --script tests/test_anki_cards.py -k test_c03_valid_draft_accepted`

**C4** (crit. 1) - `build_approval.py` exits 1 with one stderr line starting `cards.draft.json invalid:` and writes no `approve.html` for each of 12 contract breaks: wrong `slug`, wrong `deck`, id not `c<n>`, id already in `cards.json`, a `keep` answer with no card, a card for a `drop` answer, `type` outside `basic`/`cloze`, `source` other than the prepared line, other `tags`, `approved` present, `note_id` present, `added_at` present
Proof: `uv run --script tests/test_anki_cards.py -k test_c04_contract_breaks_rejected`

**C5** (crit. 2) - With `cards.json` holding `q2` with a non-null `note_id` and `q3` with `note_id: null`, `prepare.py` lists `q2` under `excluded` and not under `keep`, keeps `q3`, and `build_approval.py` rejects a draft card for `q2`
Proof: `uv run --script tests/test_anki_cards.py -k test_c05_carded_questions_excluded`

**C6** (crit. 3) - `build_approval.py` exits 1 for a `cloze` card without `{{c1::` in `front`, a `cloze` card with an empty `back`, a card with an empty `source`, and cards out of `questions.json` order (4 cases)
Proof: `uv run --script tests/test_anki_cards.py -k test_c06_card_rules_rejected`

**C7** (crit. 3) - `prepare.py` prints `lang` equal to `questions.json.lang` when it differs from `meta.json.lang`, and `SKILL.md` Step 3 and `card-rules.md` instruct writing every card in that language
Proof: `uv run --script tests/test_anki_cards.py -k test_c07_card_language`

### S2 - Approve in the browser (crit. 4-8, Unresolved 1, 5, 9, 11) · 6 files · 57 KB · ~14k

**C8** (crit. 4) - With AnkiConnect answering `deckNames` with `["Default", "Learn::ML"]`, `anki.py decks` prints that JSON list as its only stdout line and exits 0
Proof: `uv run --script tests/test_anki_cards.py -k test_c08_decks`

**C9** (crit. 5) - `approve.html` references no other host (no `src`, `href`, `@import` or `url(` outside the page), and every request the page makes while loading and approving goes to `http://127.0.0.1:<port>/`
Proof: `uv run --script tests/test_anki_cards.py -k test_c09_page_self_contained` *(browser)*

**C10** (crit. 5, Unresolved 9) - The deck `<select>` lists `--decks` plus the draft's `deck` when missing from it, with the draft's `deck` selected; with `--decks '[]'` its only option is the draft's `deck`; a text input for a new deck name is present
Proof: `uv run --script tests/test_anki_cards.py -k test_c10_deck_select` *(browser)*

**C11** (crit. 5) - One row per draft card, each with a badge reading its `type` uppercased (`BASIC` / `CLOZE`, like the reference UI's badges), editable `front`, `back` and `source` fields holding the draft's text, and a keep checkbox checked on load
Proof: `uv run --script tests/test_anki_cards.py -k test_c11_card_rows` *(browser)*

**C12** (crit. 5) - The page has exactly one button; it reads `Approve N cards` with N the number of kept cards, and N follows every keep/drop toggle
Proof: `uv run --script tests/test_anki_cards.py -k test_c12_approve_button_live_count` *(browser)*

**C13** (crit. 6, Unresolved 1) - Clicking the button POSTs to `/approve` a body with exactly the keys `deck` and `cards`, where `cards` are the kept cards in draft order carrying the edited `front`, `back` and `source`, each with exactly the keys `id`, `question_id`, `type`, `front`, `back`, `source`, `tags`, and a dropped card is absent
Proof: `uv run --script tests/test_anki_cards.py -k test_c13_post_body` *(browser)*

**C14** (crit. 6) - The posted `deck` is the typed name when the text field is filled, else the option selected in the dropdown
Proof: `uv run --script tests/test_anki_cards.py -k test_c14_posted_deck` *(browser)*

**C15** (crit. 6) - The server answers the POST `200` and exits 0, and `cards.json` holds every card already in it unchanged, then the posted cards with `approved: true`, under `deck` equal to the posted name
Proof: `uv run --script tests/test_anki_cards.py -k test_c15_server_appends_approved` *(browser)*

**C16** (Unresolved 5) - A POST to `/approve` carrying a card `id` already in `cards.json` is answered `400` and leaves `cards.json` byte-identical: the first valid POST wins
Proof: `uv run --script tests/test_anki_cards.py -k test_c16_second_post_refused`

**C17** (Unresolved 11) - With the server gone, clicking the button shows `Server closed. Run /anki-cards --resume <slug>`
Proof: `uv run --script tests/test_anki_cards.py -k test_c17_server_closed_message` *(browser)*

**C18** (crit. 7) - `skills/anki-cards/scripts/serve_and_wait.py` is byte-identical to `skills/quiz-me/scripts/serve_and_wait.py`, and `SKILL.md` runs it with `--page approve.html --post /approve --out cards.json --timeout 7200`
Proof: `uv run --script tests/test_anki_cards.py -k test_c18_shared_server`

**C19** (crit. 8) - `prepare.py --resume <slug>` exits 0 with `mode: "resume"` and leaves `cards.draft.json` and `approve.html` byte-identical, and `SKILL.md` sends `mode: resume` to the serve step without drafting or building
Proof: `uv run --script tests/test_anki_cards.py -k test_c19_resume`

**C44** (Landing: `/results` keeps its write) - A valid POST to `/results` is answered `200`, the server exits 0, and `results.json` holds exactly the posted body, replacing an older `results.json` rather than merging with it
Proof: `uv run --script tests/test_anki_cards.py -k test_c44_results_written_as_posted`

### S3 - Write to Anki (crit. 9-15, Unresolved 2, 8) · 4 files · 35 KB · ~9k

**C20** (crit. 9) - With AnkiConnect answering `version` with `6`, `anki.py ensure-running` exits 0 within 2 s and never runs `open`
Proof: `uv run --script tests/test_anki_cards.py -k test_c20_ensure_running_up`

**C21** (crit. 9) - With AnkiConnect down, `ensure-running` runs `open -a Anki` once, then probes `version` after each of 30 sleeps of 1 s (31 probes in all) before giving up
Proof: `uv run --script tests/test_anki_cards.py -k test_c21_ensure_running_poll_cadence`

**C22** (crit. 9, Unresolved 2) - AnkiConnect still down at the end of the wait: exit 1, stdout carries `2055492159`, the steps `Tools > Add-ons > Get Add-ons...` and the line `/anki-cards --retry <slug>`, and `cards.json` is byte-identical
Proof: `uv run --script tests/test_anki_cards.py -k test_c22_ensure_running_down`

**C45** (crit. 9 as amended) - With AnkiConnect answering `version` with `5`, `ensure-running` runs `open -a Anki`, probes `version` again during the wait, and exits 1 with `2055492159` and `/anki-cards --retry <slug>` on stdout
Proof: `uv run --script tests/test_anki_cards.py -k test_c45_ensure_running_old_version`

**C46** (crit. 9 as amended, crit. 13) - With AnkiConnect answering `version` with an error and `requestPermission` with `requireApikey: true`, and `ANKICONNECT_API_KEY` unset, `ensure-running` exits 1 within 2 s without running `open`, and stdout names `ANKICONNECT_API_KEY` and `/anki-cards --retry <slug>`
Proof: `uv run --script tests/test_anki_cards.py -k test_c46_ensure_running_key_required`

**C23** (crit. 10) - `ensure-models` reads `modelNames` and sends `createModel` only for the missing types, with params equal to the `note-types.md` payloads: `Learn Basic` with `inOrderFields: ["Front", "Back", "Source"]` and one template named `Card 1`, `Learn Cloze` with `isCloze: true` and `inOrderFields: ["Text", "Extra", "Source"]` (neither present, only one present)
Proof: `uv run --script tests/test_anki_cards.py -k test_c23_ensure_models_creates_missing`

**C24** (crit. 10) - With both types present, `ensure-models` sends `modelNames` and nothing else
Proof: `uv run --script tests/test_anki_cards.py -k test_c24_ensure_models_never_modifies`

**C25** (crit. 11) - `anki.py add <cards.json>` calls `createDeck` with the file's `deck`, then `canAddNotes` with one note per card that is `approved: true` with no `note_id`, and none for any other card
Proof: `uv run --script tests/test_anki_cards.py -k test_c25_add_checks_pending_cards`

**C26** (crit. 11) - The cards `canAddNotes` answers `true` for go in one `addNotes` call, each note with `deckName` = `deck`, `modelName` `Learn Basic` with fields `Front`/`Back`/`Source` or `Learn Cloze` with `Text`/`Extra`/`Source`, the card's `tags`, and `options: {"allowDuplicate": false, "duplicateScope": "deck"}`
Proof: `uv run --script tests/test_anki_cards.py -k test_c26_add_notes_payload`

**C27** (crit. 11) - Each id `addNotes` returns becomes that card's `note_id` with `added_at` in ISO 8601 with offset; a `null` leaves `note_id: null` and no `added_at`
Proof: `uv run --script tests/test_anki_cards.py -k test_c27_note_ids_written`

**C28** (crit. 11) - `sync` is called after `addNotes`, and the last stdout line is `added 1 · skipped 1 (already in Anki) · rejected 1 (duplicate in deck) · failed 1` for a run with one card of each outcome
Proof: `uv run --script tests/test_anki_cards.py -k test_c28_sync_and_report_line`

**C29** (Unresolved 8) - After `add`, `meta.json.anki.deck` equals the `deck` of `cards.json` and every other `meta.json` key is unchanged
Proof: `uv run --script tests/test_anki_cards.py -k test_c29_deck_written_to_meta`

**C30** (swept: external-dependency failure; the installed `addNotes` answers an error and rolls back) - `addNotes` answering an error exits 1 with one stderr line, and `cards.json` and `meta.json` are byte-identical
Proof: `uv run --script tests/test_anki_cards.py -k test_c30_add_notes_error_keeps_files`

**C31** (crit. 12) - `sync` answering an error, including a multi-line one, prints exactly one line starting `sync failed`, the report line stays last, and the exit code is 0
Proof: `uv run --script tests/test_anki_cards.py -k test_c31_sync_error_one_line`

**C32** (crit. 13) - With `ANKICONNECT_API_KEY=secret`, every request body sent by `decks`, `ensure-running`, `ensure-models` and `add` carries `"key": "secret"`; with it unset, no body has a `key` field
Proof: `uv run --script tests/test_anki_cards.py -k test_c32_api_key`

**C33** (crit. 14) - `prepare.py --retry <slug>` exits 0 with `mode: "retry"` and writes nothing (no `cards.draft.json`, no `approve.html`, `cards.json` byte-identical), and `SKILL.md` sends `mode: retry` to the step running `ensure-running`, `ensure-models` and `add` in that order
Proof: `uv run --script tests/test_anki_cards.py -k test_c33_retry`

**C34** (crit. 15) - `skills/quiz-me/SKILL.md` instructs that a yes to the `/anki-cards <slug>` question invokes the `anki-cards` skill with the slug in the same turn
Proof: `uv run --script tests/test_anki_cards.py -k test_c34_quizme_invokes_anki_cards`

### S4 - Empty and missing input (crit. 16, Unresolved 3, 4) · 2 files · 17 KB · ~4k

**C35** (crit. 16, Unresolved 3) - With every answer flagged `drop`, `prepare.py` exits 1 with one stderr line starting `nothing to card` and no `cards.draft.json` exists, and `SKILL.md` stops on a `prepare.py` exit 1
Proof: `uv run --script tests/test_anki_cards.py -k test_c35_nothing_to_card`

**C36** (crit. 16) - With `results.json` absent, `prepare.py` exits 1 with one stderr line holding the expected path `<folder>/results.json`, and no `cards.draft.json` exists
Proof: `uv run --script tests/test_anki_cards.py -k test_c36_results_missing`

**C37** (Unresolved 4) - `build_approval.py` on a folder without `cards.draft.json` exits 1 with one stderr line and writes no `approve.html`
Proof: `uv run --script tests/test_anki_cards.py -k test_c37_draft_missing`

### S5 - Spike and skill files (crit. 17-19, Unresolved 6, 7, 10) · 5 files · 31 KB · ~8k

**C38** (crit. 18) - `skills/anki-cards/SKILL.md` frontmatter holds `name: anki-cards`, `argument-hint: "<slug> [--resume] [--retry]"`, `allowed-tools: Bash(${CLAUDE_SKILL_DIR}/scripts/* *)`, `license`, `metadata.author`, `metadata.version: 1.0.0`, and a single-line `description` of at most 1,024 characters containing "make the cards", "send to Anki" and "create flashcards from the quiz"
Proof: `uv run --script tests/test_anki_cards.py -k test_c38_skill_frontmatter`

**C39** (crit. 18) - The `SKILL.md` body is at most 500 lines and `validate_skill.py skills/anki-cards` exits 0
Proof: `uv run --script tests/test_anki_cards.py -k test_c39_validate_skill`

**C40** (crit. 19) - `references/card-rules.md` contains, case-insensitively, `one fact per card`, `unambiguous`, a cloze rule naming `lists` and `sequences`, `never a yes/no question`, the source `never empty`, and `do not translate`
Proof: `uv run --script tests/test_anki_cards.py -k test_c40_card_rules`

**C41** (crit. 19, Unresolved 10) - The JSON block of `references/note-types.md` equals the output of `anki.py models`, and each payload carries a non-empty `css` and literal templates: `Learn Basic` `Card 1` with `{{Front}}` on the front and `{{Back}}` and `{{Source}}` on the back, `Learn Cloze` with `{{cloze:Text}}` on both sides and `{{Extra}}` and `{{Source}}` on the back
Proof: `uv run --script tests/test_anki_cards.py -k test_c41_note_types_reference`

**C42** (crit. 17) - The README states the first contact: granted without a dialog and without an API key, and `ANKICONNECT_API_KEY` for an `apiKey` set in the add-on
Proof: `uv run --script tests/test_anki_cards.py -k test_c42_readme_first_contact`

**C43** (crit. 17, Unresolved 6, 7) - On this machine, `anki.py ensure-running` exits 0 against the real AnkiConnect, `requestPermission` answers `permission: "granted"` with `requireApikey: false`, and an `addNotes` sent through `anki.py`'s client with a `note_for` `Learn Basic` note answers one integer note id whose note is a `Learn Basic` in deck `learn-flow-test`; the note and the deck are deleted afterwards (renegotiated 2026-09-23, see Sources)
Proof: `uv run --script tests/test_anki_cards.py -k test_c43_first_contact_live` *(anki)*

## Swept

- validation: C4, C6 (the draft gate), C16 (POST ids), C25 (`canAddNotes` before `addNotes`)
- failure modes: C22 (Anki down), C30 (`addNotes` error), C31 (`sync`), C17 (server gone)
- idempotency and retry: C5 (drafting skips carded questions), C25 (only unsent approved cards are sent), C33 (`--retry`), C16 (a second approval of the same ids); `allowDuplicate: false` on Anki's side C26
- authorization: C32 (`key` when set, none when unset - the installed add-on refuses a stray key); loopback bind is existing - `serve_and_wait.py` binds `("127.0.0.1", port)` (quiz-me criterion 15)
- concurrency and ordering: C16 - two approval servers for one slug, the first valid POST wins, no lock (Unresolved 5); one `addNotes` batch per run
- data lifecycle: C15 (`cards.json` append-only - existing cards unchanged), C27 (`note_id` recorded), C30 (nothing written when Anki refuses the batch); `cards.draft.json` is overwritten per run by Claude (SKILL.md Step 3), existing; nothing is deleted locally or in Anki
- external-dependency failure: C22 (Anki or add-on absent), C30 (`addNotes`), C31 (`sync`), C43 (first contact)
- state transitions: drafted C1-C3 · dropped, not written C13 · approved C15 · added C27 · approved and retryable C27 (`null`), C25 (canAddNotes `false` stays pending) · added excluded from drafting C5
- observability: C28 (report line), C22 (install steps and retry line), C31 (`sync failed` line), C35-C37 (one stderr line each)

## Coverage

Written although the profile is `light`, because the sets are named in the source and cost one line each.

| Set (size) | Member -> proof | Unproven |
| --- | --- | --- |
| `anki.py` subcommands in the Surface table (4) | `decks` C8 · `ensure-running` C20, C21, C22 · `ensure-models` C23, C24 · `add` C25-C31 | - |
| `version` answers, crit. 9 as amended (4) | `6` C20 · no answer C21, C22 · another number C45 · an AnkiConnect error C46 | - |
| `serve_and_wait.py` endpoints (2) | `/approve` C15, C16 · `/results` C44 | - |
| AnkiConnect actions in Decided "Anki integration" (9) | `version` C20, C21 · `requestPermission` C43 · `deckNames` C8 · `createDeck` C25 · `modelNames` C23 · `createModel` C23 · `canAddNotes` C25 · `addNotes` C26 · `sync` C28 | - |
| card `type` (2) | `basic` C26 · `cloze` C26 | - |
| `prepare.py` modes (3) | `draft` C1 · `resume` C19 · `retry` C33 | - |
| crit. 1 contract breaks (12) | all 12 parametrised in C4 | - |
| report counters (4) | `added` · `skipped` · `rejected` · `failed` - one card each in C28 | - |
| crit. 5 page elements (7) | deck select C10 · new-deck field C10 · row per card C11 · type badge C11 · front/back/source fields C11 · keep toggle C11 · button C12 | - |
| Unresolved defaults (11) | 1 C13 · 2 C22 · 3 C35 · 4 C37 · 5 C16 · 6 C43 · 7 C43 · 8 C29 · 9 C10 · 10 C41 · 11 C17 | - |

- Claims naming an exit code, a route or a response shape: C1, C3, C4, C8, C13, C15, C16, C19-C22, C27-C33, C35-C37, C44-C46 - every proof runs the script as a subprocess or drives the page against the real server; C21 alone is module-level (a fake clock counts the sleeps) and C22 is its boundary twin
- No other check claims more than the single case its proof exercises

## Handoff

One batch. S1-S5 read about 88 KB (~22k tokens) across the seven `anki-cards` files, the two `serve_and_wait.py` copies, `quiz-me/SKILL.md` and the README, far under the 150k budget, and every slice reads the same scripts, so there is no surface boundary to cut on. No handoff.
