# anki-english-vocab

Profile: `light` (no `## tlc-implement` section in `CLAUDE.md`, no `AGENTS.md`; the default applies). Feature base: `23ff206`.

Sources:

- `.tasks/anki-english-vocab.md` - **binding**: the record of decision; 32 criteria in 7 slices, the Decided table (5 one-way doors), the Out of scope list and the Unresolved table, whose "Until answered" column is built as written and never settled here
- `.design/learning-flow.md` - **binding**: the 2026-10-06 amendments (a fourth skill outside the quiz flow; `anki-cards` and `anki-english-vocab` need `shared/` beside `skills/`; the client moves to `shared/ankiconnect.py`); the Success measure `tag:learn-flow rated:7` is why vocabulary notes do not carry `learn-flow`
- `skills/anki-cards/scripts/anki.py` and `tests/test_anki_cards.py` at `23ff206` - what the shared client is extracted from and what must keep passing byte-identical. Read 2026-10-07: `test_c21_ensure_running_poll_cadence` and `test_ensure_running_waits_for_anki` replace `anki.time`, `anki.subprocess`, `anki.platform`, `anki.alive` and `anki.check_permission` on the loaded module and call `anki.main()`; `test_c43_first_contact_live` sets `anki.URL` and calls `anki.request` and `anki.note_for`
- installed AnkiConnect, `~/Library/Application Support/Anki2/addons21/2055492159/__init__.py`, read 2026-10-07: `storeMediaFile(filename, data, ..., deleteExisting=True)` returns the name `media().writeData` wrote; `addNote` without `options` checks duplicates with `note.dupeOrEmpty()` (first field, whole collection, same note type) and answers the error `cannot create note because it is a duplicate`; `notesInfo` answers `noteId`, `tags`, `fields.<Name>.value`, `modelName`, `cards`; `getDecks(cards)` answers `{<deck name>: [<card id>]}`; `updateNoteFields` writes only the names in `note.fields`; `removeTags(notes, tags)`; `createModel` refuses an existing name; `apiKey` is `null` in `config.json`
- ElevenLabs API reference as recorded in the task (read 2026-10-06): `POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}`, header `xi-api-key`, body `text`, binary audio answer, default `mp3_44100_128`
- Higgsfield MCP tool schema, read 2026-10-07: `mcp__higgsfield__generate_image` takes `params: {model, prompt, aspect_ratio, count, ...}`; the shape of its result (a URL at once, or a job id to wait on) is unknown until C49 runs
- shell of 2026-10-07: `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` are both exported, so Unresolved 1 no longer blocks C49; Anki is closed; `~/.claude/skills/` already holds symlinks for the three existing skills
- conversation, 2026-10-07 - Carlos's answers before the first commit: the real run of C49 is authorised with `reluctant: She was reluctant to leave.` and the note stays in his collection ("Rodar e manter"); commits go straight to `main`, as for the three earlier skills; `./install.sh` is run at the end to link the new skill into `~/.claude/skills`
- real run, 2026-10-08, following `SKILL.md` on Carlos's collection: `ensure-running` opened Anki; `ensure-model` created `Learn Vocab`; `lookup reluctant` printed `[]`; `mcp__higgsfield__generate_image` answered `{"results": [{"id": "<job>", "status": "pending"}]}` with no URL, and `mcp__higgsfield__jobs_wait` returned `status: "completed"` with `result_url` (a `.png` on CloudFront, `content-type: image/png`, 998,240 bytes); `add` stored the image and added note `1791512639536` to `English::Vocabulary`; both ElevenLabs requests answered `HTTP 402` (`paid_plan_required`: "Free users cannot use library voices via the API" - the exported `ELEVENLABS_VOICE_ID` is a Voice Library voice on a free plan), so the note was written without audio and tagged `vocab::incomplete`, as criterion 21 says; `sync` answered `auth not configured`, one line, exit 0; `pending` lists the note with `missing: ["word_audio", "sentence_audio"]`. C49 stays red until a voice the plan covers is set and `--repair` runs
- review, 2026-10-09, before the Verifier: five independent reviewers over `23ff206..HEAD` (criteria, fidelity to the installed add-on, mutation of the proofs, following `SKILL.md` cold, the client extraction), each finding handed to a skeptic told to refute it; 32 confirmed, 18 dismissed. Three defects in `vocab.py` became C56-C58; the proofs that let a mutant live were tightened without changing their checks; the extraction came back clean (56 of 57 command-line scenarios byte-identical, the 57th a traceback's module name)
- Verifier, round 1, 2026-10-09, `.checks/anki-english-vocab.verified.md` at `250c96c`: FAIL, 57 of 58 proven. C49 is red for the reason above. Its gaps on green proofs were answered additively: the `jobs_wait` door of Landing became C59, C33 gained the proof that puts the refused entry first, C50 and C57 were pinned harder, and the sentence that said only C13 and C14 run in process was corrected to name C38's timeout proof. Left open and said so: C11 is proven on the template text, never on a rendered card; the task itself still names two tools under Unresolved 14 and criterion 10, and amending it is Carlos's call
- conversation, 2026-10-13 - Carlos approved the amendment of criterion 10 and Unresolved 14 for `mcp__higgsfield__jobs_wait` (written into the task), and asked for the default ElevenLabs voices to be tried: `Rachel` answers 402 on his free plan like the voice he had exported, `Brian` (`nPczCjzI2devNBz1zQrb`) and `Sarah` (`EXAVITQu4vr4xnSDxMaL`) answer 200
- real repair, 2026-10-13, following the Repair section of `SKILL.md` through the installed symlink, with `ELEVENLABS_VOICE_ID` set to `Brian`, the voice Carlos picked after hearing both: `pending` listed note `1791512639536` with `missing: ["word_audio", "sentence_audio"]`, no image was generated, `repair` printed `repaired reluctant` and `repaired 1 · still incomplete 0`, `pending` then printed `nothing to repair`; the note carries `vocab` alone and its three files are in `collection.media` (15,090, 24,703 and 998,240 bytes). `test_c49_live_note` passes. No voice is embedded as a default (Unresolved 2 stays Carlos's to settle)
- conversation, 2026-10-14 - Carlos previewed the card of note `1791512639536` in Anki desktop and confirmed that it shows the image and plays both audios, the word on the front and the sentence on the back: the human half of C49
- conversation, 2026-10-15 - after round 2, Carlos approved amending the task's Decided "Media transport" row with `deleteExisting: false` (written into the task), and declined one more real `add` with working audio: `add` and `repair` make media through the same `make_media`, already exercised against the real add-on by the repair of 2026-10-13

## Out of scope

- What the agent drafts inside a session - the definition, the translation, the choice of sense, the generated sentence, the image prompt, the wording of a question. The proofs cover what makes it checkable: the JSON the script accepts, what it sends to Anki, and the instructions in `SKILL.md` and `references/drafting-rules.md` (Unresolved 19). C49 is the one real run
- Writing to Carlos's collection from a test - every write proof runs against a mock AnkiConnect on `ANKICONNECT_URL` and a mock ElevenLabs on `ELEVENLABS_URL`; C49 only reads back the note the real run added
- `sync` after `--repair` - criterion 19 names the call that writes notes; a repair changes fields and media and is left for Anki's own sync. Surfaced, not built
- `canAddNotes` before the audio is generated - the lookup of criterion 14 is the duplicate gate; an `addNote` refused as a duplicate lands in `failed` with its media left behind (Unresolved 16)
- An approval page, a production or cloze card, IPA, a translated sentence, other audio providers, image generation from a script, a local record of words, automatic repair, entries from a file, editing or deleting complete notes, other languages - task Out of scope

## Landing

Adds `shared/ankiconnect.py` (the HTTP client lifted out of `skills/anki-cards/scripts/anki.py`), a new skill folder `skills/anki-english-vocab/` (`SKILL.md`, `scripts/vocab.py`, `references/note-types.md`, `references/drafting-rules.md`) and a proof runner `tests/test_anki_english_vocab.py` that copies the pattern of `tests/test_anki_cards.py` (a PEP 723 script running pytest on itself, a mock AnkiConnect on `ANKICONNECT_URL`). `anki.py` keeps every subcommand and every name its tests import; `README.md` gains the prerequisites and the command row. `install.sh` is not edited: it already symlinks every `skills/<name>` that has a `SKILL.md`.

| One-way door | Literal shape | Alternative rejected |
| --- | --- | --- |
| Note type (task, Decided 1) | `createModel {"modelName": "Learn Vocab", "inOrderFields": ["Key", "Word", "WordAudio", "Image", "PartOfSpeech", "Definition", "Translation", "Sentence", "SentenceAudio", "FormNote"], "cardTemplates": [{"Name": "Card 1", ...}]}` - renaming a type or a field after cards exist is a manual operation in Anki | reuse `Learn Basic` - no media fields, and its first field `Front` would reject the second sense of a word as a duplicate |
| First field (task, Decided 2) | `Key` = `<Word> · <Definition>`; `addNote` is sent without `options`, so the add-on's default check compares `Key` across the whole collection | `Word` as first field - the duplicate check rejects the second sense of `draft` |
| Incomplete marker (task, Decided 3) | tag `vocab::incomplete` on the note while `WordAudio`, `Image` or `SentenceAudio` is empty | a local `vocab.json` - diverges as soon as a note is edited or deleted in Anki |
| Shared client (task, Decided 4) | `sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "shared"))` then `import ankiconnect`, in `anki.py` and `vocab.py` - the first import in this repository that leaves the skill folder | byte-identical copies with a test (`serve_and_wait.py` today) - every change made twice |
| Media transport (task, Decided 5) | `storeMediaFile {"filename", "data": <base64>}`, then the returned name written into the field as `[sound:<name>]` or `<img src="<name>">` | `audio` / `picture` inside `addNote` - the add-on's `addMedia` appends the exception text to the field when a download fails |
| The image URL comes from a second MCP tool (found by the real run) | `mcp__higgsfield__generate_image` answers a job (`results[0].id`, `status: "pending"`); `mcp__higgsfield__jobs_wait {"jobs": [{"index", "job_id"}]}` returns `result_url` once `status` is `completed`; `allowed-tools` lists both, and criterion 10's one `generate_image` call per entry stands. Forced: the first tool never returns a URL | `generate_image` alone in `allowed-tools` (Unresolved 14 as written) - the agent has no URL to pass, so every note would be written without its image |
| Stored media never replaces a file (found by the review) | `storeMediaFile {"filename", "data", "deleteExisting": false}`; Anki keeps a file of that name with other bytes and returns a renamed one, which is what the field gets. Forced by the task's Impact row "nothing existing is modified": names derive from `Key`, so an entry refused as a duplicate asks for the names of the note that exists | the add-on default `deleteExisting: true` - the refused entry's sentence audio and image replace the files the existing note plays and shows |
| Collaborators of the shared wait are keyword arguments | `ankiconnect.wait_until_up(closing, wait, *, alive=alive, time=time, subprocess=subprocess, platform=platform)`; `anki.py` passes its own module globals and keeps `check_permission(slug)` as a wrapper. Forced by criterion 27: the byte-identical suite replaces those five names on the `anki` module | the shared function reading its own globals, the convention everywhere else in this repository - `test_c21` would poll the real clock for 30 s and launch the real `open -a Anki` |

- `decks` stays the `anki.py decks` subcommand, one `request("deckNames")` with that skill's own error lines; the task's Impact row lists it in the shared client, but the vocabulary skill never lists decks, so there is nothing to share
- `anki.URL` stays importable and is no longer what `anki.request` reads: the endpoint is read once, in `shared/ankiconnect.py`. `test_c43` sets it to the default it already has, so it only diverges when `ANKICONNECT_URL` is exported in the shell that runs the live proof
- Nothing else in this change is hard to reverse: the subcommand names of `vocab.py`, the JSON it reads on stdin, the wording of the per-entry lines, the media file names (each name lives in the note field that uses it, so a new scheme only affects new notes), the `ELEVENLABS_URL` override, and the template HTML and CSS of a note type that `createModel` writes once (later edits happen inside Anki)

Builder's choices under Unresolved 7 (script names, argument shapes, how entries reach the script), stated so the checks below can name them:

- `vocab.py ensure-running | ensure-model | model | lookup <headword>... | add [--deck <name>] | pending | repair`
- `add` reads `{"entries": [...]}` on stdin; an entry to write carries `word`, `part_of_speech`, `definition`, `translation`, `sentence` (as given or as generated, no HTML), `found` (the form as it stands in the sentence, or `null`), `form_note`, `image_url` or `image_error`; an entry to skip carries `skip: true`, `word`, `part_of_speech`, `definition`. Nothing is written to disk
- `repair` reads `{"images": [{"note_id", "url" | "error"}]}` on stdin; empty stdin means no image was generated
- `ELEVENLABS_URL` overrides `https://api.elevenlabs.io` for the proofs, as `ANKICONNECT_URL` does for AnkiConnect

## Checks

Proof runner: `tests/test_anki_english_vocab.py` is a PEP 723 script that runs pytest on itself, so every proof is `uv run --script tests/test_anki_english_vocab.py -k <test>`. `vocab.py` runs as a `sys.executable` subprocess against a mock AnkiConnect (`ANKICONNECT_URL`) and a mock HTTP server that plays ElevenLabs (`ELEVENLABS_URL`) and the image host; three proofs load the module and replace `urllib.request.urlopen` instead: C13 and C14, because they assert the endpoint used when no override is set and the timeout passed, and the timeout proof of C38, because waiting out two real 30 s timeouts at the boundary costs a minute per run. The proof marked *anki* reads the real AnkiConnect on `127.0.0.1:8765` and writes nothing.

### S1 - One entry becomes a note (crit. 1-7, Unresolved 4, 5, 9) · 3 files · ~70 KB · ~18k

**C1** (crit. 1, Unresolved 4, 5) - `add` with the one entry `reluctant` / `adjective` / sentence `She was reluctant to leave.` / `found: "reluctant"` sends exactly one `addNote` whose note has `modelName: "Learn Vocab"`, `deckName: "English::Vocabulary"`, `Word` = `reluctant`, `PartOfSpeech` = `adjective`, `Definition` and `Translation` as given, `Sentence` = `She was <b>reluctant</b> to leave.`, `Key` = `<Word> · <Definition>`, `tags` = `["vocab"]`, and no `options` key
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c01_note_payload`

**C2** (crit. 2) - For a given sentence, `Sentence` with its single `<b>` and `</b>` removed equals the sentence character for character, and the bold wraps the first whole-word occurrence of `found` in the case it has in the sentence (4 sentences: capitalised at the start, quotes and an apostrophe, non-ASCII characters, the word twice)
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c02_given_sentence_untouched`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c02_whole_word`

**C3** (crit. 2) - `references/drafting-rules.md` states that an entry without a sentence gets one English sentence written by the agent that contains the headword or one of its inflections, with `found` set to that form
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c03_generated_sentence_rule`

**C4** (crit. 3) - The entry `word: "dwell"`, `found: "dwelt"`, sentence `She dwelt on it for days`, `form_note: "dwelt: past tense of dwell"` gives `Word` = `dwell`, `Sentence` = `She <b>dwelt</b> on it for days`, `FormNote` = `dwelt: past tense of dwell`, and the word-audio request carries `text: "dwell"`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c04_inflected_form`

**C5** (crit. 3) - When `found` equals the headword ignoring case, `FormNote` is empty even when the entry carries a `form_note`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c05_form_note_empty_for_headword`

**C6** (crit. 4) - The entries `give up` and `a blessing in disguise` are written with `Word` holding the whole expression and the bold spanning it in the sentence, and `SKILL.md` says an entry may be a word or an expression
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c06_expressions`

**C7** (crit. 5) - With `found` `null`, or a `found` that is not in the sentence, the note is still added, `Sentence` is byte-identical to the sentence given with no `<b>`, and that entry's line carries `sentence does not contain "<word>"`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c07_sentence_without_the_word`

**C8** (crit. 6) - `add` sends `createDeck` before the first `addNote`, for the deck chosen as `--deck <name>`, then `ANKI_VOCAB_DECK`, then `English::Vocabulary` (3 cases: flag and variable, variable alone, neither), and `addNote.deckName` is that deck
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c08_deck_precedence`

**C9** (crit. 7) - With `modelNames` lacking `Learn Vocab`, `ensure-model` sends one `createModel` with `modelName: "Learn Vocab"`, `inOrderFields: ["Key", "Word", "WordAudio", "Image", "PartOfSpeech", "Definition", "Translation", "Sentence", "SentenceAudio", "FormNote"]` and one template named `Card 1` whose front holds `{{Image}}`, `{{Word}}` and `{{WordAudio}}` and whose back holds `{{FrontSide}}`, `{{PartOfSpeech}}`, `{{Definition}}`, `{{Translation}}`, `{{FormNote}}`, `{{Sentence}}` and `{{SentenceAudio}}`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c09_create_model`

**C10** (crit. 7) - With `Learn Vocab` present, `ensure-model` sends `modelNames` and nothing else
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c10_model_never_modified`

**C11** (Unresolved 9) - The image block and the form note of the templates sit inside `{{#Image}}...{{/Image}}` and `{{#FormNote}}...{{/FormNote}}`, and `WordAudio` and `SentenceAudio` are bare replacements, so an empty field leaves no element on the card
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c11_empty_field_renders_nothing`

### S2 - Image and audio (crit. 8-12, Unresolved 3, 10, 11, 12) · 3 files · ~70 KB · ~18k

**C12** (crit. 8, Unresolved 3) - With `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` set, one written entry sends exactly two `POST /v1/text-to-speech/<ELEVENLABS_VOICE_ID>` requests with the header `xi-api-key` equal to the key, one with body `{"text": <headword>}` and one with `{"text": <the sentence without HTML>}`; neither body has `model_id`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c12_two_tts_requests`

**C13** (crit. 8) - With `ELEVENLABS_URL` unset, the two requests go to `https://api.elevenlabs.io/v1/text-to-speech/<ELEVENLABS_VOICE_ID>`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c13_default_endpoint`

**C14** (Unresolved 11) - The ElevenLabs request and the image download are each opened with a 30 s timeout
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c14_timeouts`

**C15** (crit. 8) - Each MP3 answer is sent to `storeMediaFile` as base64 `data` that decodes to the bytes received, and `WordAudio` and `SentenceAudio` hold `[sound:<the name storeMediaFile returned>]`, which the mock makes different from the name requested
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c15_audio_stored`

**C16** (crit. 9) - With `VOCAB_TTS_PROVIDER` unset, empty or `elevenlabs`, the ElevenLabs requests of C12 arrive
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c16_provider_default`

**C17** (crit. 9) - With `VOCAB_TTS_PROVIDER=say`, each of `ensure-running`, `ensure-model`, `lookup`, `add`, `pending` and `repair` exits 1 with one stderr line holding `say` and `elevenlabs`, empty stdout, no request to AnkiConnect and none to ElevenLabs
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c17_unknown_provider`

**C18** (crit. 10) - `SKILL.md` instructs one `mcp__higgsfield__generate_image` call per entry to write, with `model: "gpt_image_2_5"`, `aspect_ratio: "4:3"` and a prompt made of the scene of the entry's sentence followed by a fixed style suffix that is a literal in `SKILL.md` naming a flat illustration, solid colours, a simple background and no text in the image
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c18_generate_image_instruction`

**C19** (crit. 10, Unresolved 12) - For an entry with `image_url`, the script GETs that URL, sends the bytes received unchanged to `storeMediaFile` as base64 `data`, and `Image` holds `<img src="<the name storeMediaFile returned>">`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c19_image_stored`

**C20** (crit. 11) - No `addNote` and no `updateNoteFields` request of an `add` run or a `repair` run carries an `audio`, `video` or `picture` key, and every file name in a media field is one `storeMediaFile` returned
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c20_media_only_through_store`

**C21** (crit. 12) - The value of `ELEVENLABS_API_KEY` appears in no line of stdout or stderr of `add` when ElevenLabs answers 200, when it answers 401 with the key echoed in its body, and when the voice id is unset; the 401 is reported as `HTTP 401`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c21_key_never_printed`

**C22** (Unresolved 10) - The three media file names of a note are the same on a second run for the same `Key` and differ for another `Key`; the audio names end in `.mp3` and the image name takes the extension of the `Content-Type` received (`image/png` → `.png`, `image/jpeg` → `.jpg`)
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c22_media_file_names`

**C56** (crit. 12, 21, found by the review) - A request that fails below HTTP leaves that medium missing with a reason, the run goes on and exits 0, and the key is in no line of output: a key whose exported value ends in a carriage return (`word audio: request failed`), an image answer cut short of its `Content-Length`, an image answer of zero bytes (`image: empty answer`); the entry after the failing one is still added
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c56_transport_failures`

**C57** (task Impact "nothing existing is modified", found by the review) - Every `storeMediaFile` request carries `deleteExisting: false`, and after an entry is refused as a duplicate of a note written earlier, the files behind that note's `SentenceAudio` and `Image` hold the bytes they held before
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c57_refused_duplicate_keeps_existing_media`

**C58** (crit. 8 with crit. 2, found by the review) - The sentence audio is requested with the sentence as given when it holds `&`, `<` and `>` that are not markup, including a sequence that reads as an entity (`Tom & Jerry were reluctant if x < y and y > z, cats&notes too.`)
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c58_sentence_audio_keeps_symbols`

### S3 - Questions before anything is spent (crit. 13-17, Unresolved 6, 17, 19) · 4 files · ~85 KB · ~21k

**C23** (crit. 13) - With AnkiConnect unreachable, `ensure-running` runs `open -a Anki`, exits 1, prints on stdout `2055492159`, `Tools > Add-ons > Get Add-ons...` and a line holding `/anki-english-vocab` and `again`, and ElevenLabs receives no request
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c23_ensure_running_down`

**C24** (crit. 13) - `ensure-running`, `ensure-model` and `lookup`, run against an Anki that is up, send no request to ElevenLabs
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c24_checks_spend_nothing`

**C25** (crit. 13) - In `SKILL.md` the step that runs `ensure-running`, `ensure-model` and `lookup` comes before the step that calls `generate_image` and before the step that runs `add`, and it says that on an `ensure-running` exit 1 its stdout is printed and nothing is generated or written
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c25_checks_come_first`

**C26** (crit. 14, Unresolved 6) - `lookup draft` prints a JSON list of every `Learn Vocab` note whose `Word` equals `draft` ignoring case, in any deck (2 notes in 2 decks, one stored as `Draft`), each with `note_id`, `word`, `part_of_speech`, `definition` and `deck`; a `Learn Vocab` note for another word is absent
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c26_lookup_matches`

**C27** (crit. 14) - `lookup` for a headword with no note prints `[]` and exits 0
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c27_lookup_no_match`

**C28** (crit. 15, Unresolved 19) - `SKILL.md` states that an entry without a sentence whose word has more than one common sense gets a question listing two to four senses, each as part of speech plus a one-line definition, that the user picks one or more, that every sense picked becomes its own note, and that an entry with a sentence gets no sense question
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c28_sense_question`

**C29** (crit. 16, Unresolved 19) - `SKILL.md` states that when `lookup` returns notes for a headword, an entry without a sentence shows the senses already carded and asks whether to add a new one, and an entry whose sentence uses a sense already carded is passed to `add` with `skip: true` and gets no image
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c29_already_carded_instruction`

**C30** (crit. 16) - An entry with `skip: true` prints `skipped already in Anki: <word> (<part of speech>) - <definition>`, and no ElevenLabs request, no download, no `storeMediaFile` and no `addNote` is sent for it
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c30_skipped_entry`

**C31** (crit. 17) - `SKILL.md` states that a call whose entries raise one question or more stops exactly once, carrying every question, before anything is generated for any entry, and that a call with no question prints the understood list (one line per entry: headword, part of speech, `your sentence` or `generated sentence`) and goes on without a stop
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c31_one_stop`

**C32** (Unresolved 17) - `SKILL.md` states that a call with no entry and no `--repair` prints the usage line, given as a literal, and stops
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c32_empty_input`

### S4 - Several entries, one summary (crit. 18-20, Unresolved 15, 16) · 2 files · ~65 KB · ~16k

**C33** (crit. 18, Unresolved 16) - With four entries (complete, a medium missing, `skip: true`, an `addNote` refused as a duplicate), the two writable ones are added although one `addNote` failed, stdout holds one line per entry in input order starting with `added`, `incomplete`, `skipped` and `failed`, the total line is `added 1 · incomplete 1 · skipped 1 (already in Anki) · failed 1`, and no `deleteMediaFile` is sent for the failed entry
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c33_one_line_per_entry`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_failure_does_not_stop_the_run`

**C34** (crit. 19) - `sync` is sent exactly once in an `add` run, after the last `addNote`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c34_sync_once`

**C35** (crit. 19) - When `sync` answers an error (one line or several), stdout has exactly one line starting with `sync failed` and the exit code is 0
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c35_sync_error_one_line`

**C36** (crit. 20) - After the notes of an `add` run, `findNotes` is sent with the query `tag:vocab::incomplete`; when it returns N > 0 notes (2 here, one of them from an earlier run) the last line is `2 incomplete cards in Anki; run /anki-english-vocab --repair`; when it returns none, no line holds `incomplete cards in Anki` and the total line is the last
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c36_reminder_line`

**C37** (validation of the script's own input) - `add` exits 1 with one stderr line, and sends no ElevenLabs request and no `addNote`, when stdin is not JSON and when an entry lacks `definition`; the line of the second case names the entry and the key
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c37_bad_entries_refused`

### S5 - Incomplete cards and repair (crit. 21-25, Unresolved 18) · 3 files · ~75 KB · ~19k

**C38** (crit. 21) - For each cause, the note is still added with that media field empty and the tags `["vocab", "vocab::incomplete"]`, and the entry's line starts with `incomplete` and names the medium with its reason: ElevenLabs answering 401 (`word audio: HTTP 401`), ElevenLabs answering 500, an ElevenLabs timeout, `ELEVENLABS_API_KEY` unset, `ELEVENLABS_VOICE_ID` unset, no `image_url`, an image download answering 404 (`image: HTTP 404`)
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c38_missing_medium`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c38_tts_timeout`

**C39** (crit. 21) - With `ELEVENLABS_API_KEY` or `ELEVENLABS_VOICE_ID` unset, a run with two entries sends no ElevenLabs request and prints exactly one line naming the unset variable and `/anki-english-vocab --repair`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c39_unset_variable_line`

**C40** (crit. 22) - `pending` sends `findNotes` with the query `tag:vocab::incomplete` and prints a JSON list, each note with `note_id`, `word`, `definition`, `sentence` without HTML and `missing`, which holds exactly those of `word_audio`, `sentence_audio`, `image` whose field is empty (3 notes, 3 different combinations)
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c40_pending_list`

**C41** (crit. 23) - `repair` sends, for a pending note, one `updateNoteFields` whose `fields` hold only the media fields that were empty; a field that had a value is not in the request; the audio requests carry the note's own `Word` and its `Sentence` without HTML, and the image comes from the URL given for that `note_id`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c41_repair_writes_only_empty_fields`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c41_repair_image_follows_its_note_id`

**C42** (crit. 23, Unresolved 18) - `SKILL.md` states that on `--repair` a missing image is generated with the same `generate_image` call of C18, its prompt built from the `sentence` that `pending` printed
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c42_repair_image_instruction`

**C43** (crit. 24) - After `repair`, `removeTags` with `vocab::incomplete` is sent for a note whose three media fields are now non-empty and for a note completed by hand (which gets no `updateNoteFields`), and not for a note still missing a medium; the last line is `repaired 2 · still incomplete 1`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c43_repair_tags_and_total`

**C44** (crit. 25) - With no note tagged `vocab::incomplete`, `pending` and `repair` each print `nothing to repair`, exit 0 and send no ElevenLabs request, and `SKILL.md` says to stop there without calling `generate_image`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c44_nothing_to_repair`

### S6 - One AnkiConnect client for both skills (crit. 26-27, Unresolved 13) · 4 files · ~85 KB · ~21k

**C45** (crit. 26) - `shared/ankiconnect.py` is tracked by git, and among the `.py` files under `skills/` and `shared/` it is the only one whose code holds the string `ANKICONNECT_URL` or the default `http://127.0.0.1:8765`; `anki.py` no longer imports `urllib`
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c45_one_client`

**C46** (crit. 26) - After `install.sh` runs with `CLAUDE_SKILLS_DIR` pointing at an empty directory, `<dest>/anki-cards/scripts/anki.py models` and `<dest>/anki-english-vocab/scripts/vocab.py --help` both exit 0
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c46_installed_scripts_run`

**C47** (crit. 27) - `tests/test_anki_cards.py` is byte-identical to commit `23ff206` and every test of it outside the `anki` marker passes
Proof: `git diff --exit-code 23ff206 -- tests/test_anki_cards.py && uv run --script tests/test_anki_cards.py -m "not anki"`

**C48** (Unresolved 13) - `skills/anki-cards/SKILL.md` is byte-identical to commit `23ff206`
Proof: `git diff --exit-code 23ff206 -- skills/anki-cards/SKILL.md`

### S7 - Spike and skill files (crit. 28-32, Unresolved 14) · 6 files · ~75 KB · ~19k

**C49** (crit. 28) - On this machine, after one real run of the skill, the real collection holds a `Learn Vocab` note tagged `vocab` and not `vocab::incomplete` whose `WordAudio`, `SentenceAudio` and `Image` each name a file that `retrieveMediaFile` returns non-empty, the two audio files starting with an MP3 header and the image with the header of its extension; Carlos confirms in Anki desktop that the card shows the image and plays both audios
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c49_live_note` *(anki)*

**C50** (crit. 28) - The README records the image content type and the file size observed in that run
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c50_readme_records_the_image`

**C51** (crit. 29, Unresolved 14) - `skills/anki-english-vocab/SKILL.md` frontmatter holds `name: anki-english-vocab`, an `argument-hint`, `allowed-tools` naming `Bash(${CLAUDE_SKILL_DIR}/scripts/* *)` and `mcp__higgsfield__generate_image`, `license: MIT`, `metadata.author: Carlos Eduardo Ribeiro`, `metadata.version: 1.0.0` and a single-line `description` of at most 1,024 characters
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c51_skill_frontmatter`

**C59** (crit. 10, Landing "The image URL comes from a second MCP tool", added after round 1) - `allowed-tools` names `mcp__higgsfield__jobs_wait`, and Step 4 of `SKILL.md` states that each `generate_image` call answers a pending job, that the jobs are waited for together with `mcp__higgsfield__jobs_wait` until `all_terminal`, and that the `result_url` of a `completed` job is the entry's `image_url`; the Repair section waits the same way
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c59_image_url_comes_from_the_finished_job`

**C52** (crit. 29) - The `SKILL.md` body is at most 500 lines and `validate_skill.py skills/anki-english-vocab` exits 0
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c52_validate_skill`

**C53** (crit. 30) - The JSON block of `references/note-types.md` equals the output of `vocab.py model`, which is the payload `ensure-model` sends, with a non-empty `css` and the templates as literals
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c53_note_types_reference`

**C54** (crit. 31) - `references/drafting-rules.md` states the eight rules: headword in dictionary form, `FormNote` for an inflected form, a one-line definition in plain English, a PT-BR translation, the user's sentence never rewritten, how the generated sentence is written, two to four senses when asking, and the image prompt with its style suffix
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c54_drafting_rules`

**C55** (crit. 32) - `README.md` lists `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` and the Higgsfield MCP under Prerequisites, has a row for `/anki-english-vocab` in Commands, and states that the skills must be installed with `install.sh` because `shared/` is reached through the symlink
Proof: `uv run --script tests/test_anki_english_vocab.py -k test_c55_readme`

## Swept

- validation: C17 (provider value), C7 (sentence without the word), C30 (sense already carded), C37 (the JSON on stdin)
- failure modes: C23 (Anki down), C33 (`addNote` error), C38 (each medium), C35 (`sync`)
- idempotency and retry: C30 (a second call for a carded sense is skipped, decided from the lookup of C26 before anything is generated), C41 (repair writes only empty fields), C44 (repair with nothing pending does nothing), C22 (the same `Key` reuses the same file names)
- authorization: existing - `ANKICONNECT_API_KEY` sent as `key` by `request()`, proven by `test_c32_api_key` of the `anki-cards` suite (C47); C21 (the ElevenLabs key is never printed)
- concurrency and ordering: C24, C25 (Anki checks before any spend); two calls at once n/a - one user, one terminal, no local file to race on
- data lifecycle: C41 (a non-empty field is never overwritten), C33 (media of a failed `addNote` is left in `collection.media`, Unresolved 16); nothing is deleted
- external-dependency failure: C23 (Anki), C38 (ElevenLabs, Higgsfield, the download), C35 (`sync`)
- state transitions: skipped C30 · complete C1, C15, C19 · incomplete C38 · failed C33 · incomplete → complete C41, C43 · incomplete → incomplete C43 · complete → found by a later lookup C26
- observability: C33 (per-entry and total lines), C36 (pending count), C38 (a reason per missing medium), C43 (repair total)

## Coverage

Written although the profile is `light`, because the sets are named in the source and cost one line each.

| Set (size) | Member -> proof | Unproven |
| --- | --- | --- |
| `Learn Vocab` fields (10) | `Key` C1 · `Word` C1 · `WordAudio` C15 · `Image` C19 · `PartOfSpeech` C1 · `Definition` C1 · `Translation` C1 · `Sentence` C2 · `SentenceAudio` C15 · `FormNote` C4 | - |
| entry states, States diagram (4) | `added` · `incomplete` · `skipped` · `failed` - one entry each in C33 | - |
| causes of a missing medium, crit. 21 (7) | status 401 · status 500 · key unset · voice unset · no result URL · download 404 in C38 `test_c38_missing_medium` (which also runs a 202) · timeout in C38 `test_c38_tts_timeout` | - |
| failures below HTTP, found by the review (3) | invalid header value · answer cut short · empty answer - all in C56 | - |
| media fields (3) | `WordAudio` C15 · `SentenceAudio` C15 · `Image` C19 | - |
| deck precedence, crit. 6 (3) | `--deck` · `ANKI_VOCAB_DECK` · default - all in C8 | - |
| `VOCAB_TTS_PROVIDER` values (4) | unset · empty · `elevenlabs` in C16 · other in C17 | - |
| `vocab.py` subcommands (7) | `ensure-running` C23 · `ensure-model` C9, C10 · `model` C53 · `lookup` C26, C27 · `add` C1 · `pending` C40 · `repair` C41 | - |
| repair outcomes, crit. 24 (3) | filled, tag removed · completed by hand, tag removed · still missing, tag stays - all in C43 | - |
| AnkiConnect actions sent by `vocab.py` (14) | `version` C23 · `requestPermission` C24 · `modelNames` C10 · `createModel` C9 · `findNotes` C26, C36, C40 · `notesInfo` C26 · `getDecks` C26 · `createDeck` C8 · `storeMediaFile` C15 · `addNote` C1 · `sync` C34 · `updateNoteFields` C41 · `removeTags` C43 · none of `audio`/`video`/`picture` C20 | - |
| drafting rules, crit. 31 (8) | all 8 named in C54 | - |
| callers of the shared client (2) | `anki.py` C47 · `vocab.py` C46, C26 | - |
| Unresolved defaults (19) | 1 C49 · 2 C38 (voice unset) · 3 C12 · 4 C1 · 5 C1 · 6 C26 · 7 Landing · 8 C2 (no warning line) · 9 C11 · 10 C22 · 11 C14 · 12 C19 · 13 C48 · 14 C51, C59 · 15 C33 · 16 C33 · 17 C32 · 18 C42 · 19 C28, C29 | - |

- Claims naming an exit code, a request shape or a line of output: C1, C7-C10, C12, C15-C17, C19-C24, C26, C27, C30, C33-C41, C43-C46, C56-C58 - each proof runs `vocab.py` as a subprocess against the mock servers; C13, C14 and `test_c38_tts_timeout` load the module and replace `urllib.request.urlopen` instead; the timeout cause of C38 is therefore proven below the process boundary, a level gap the Verifier named in round 1 and that is kept, the other six causes crossing it
- Claims proven as statements in a document, by the task's own rule (Unresolved 19): C3, C18, C25, C28, C29, C31, C32, C42, C54, C59 - none of them is proven by execution, and C49 is the only run that exercises them
- No other check claims more than the single case its proof exercises

## Handoff

One batch. The existing files to read are `tests/test_anki_cards.py` (50 KB), `anki.py` (11 KB), `anki-cards/SKILL.md` (12 KB), `README.md` and `install.sh` (5 KB), 78 KB or about 20k tokens; the new ones are estimated at 20 KB for `vocab.py`, 5 KB for `shared/ankiconnect.py`, 60 KB for the proof runner and 20 KB for the skill documents, about 26k tokens. Every slice reads the same two scripts and the same proof runner, so the slice sizes above overlap and the whole is about 46k tokens, far under the 150k budget; there is no surface boundary to cut on. No handoff.
