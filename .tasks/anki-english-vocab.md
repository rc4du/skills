# anki-english-vocab: English words into Anki cards with image and audio

> Build the skill files with **skill-architect**; turn the criteria into checks with **tlc-implement**.
> Every criterion below becomes a check with a proof, referenced by its number. Nothing under
> `Unresolved` gets settled while building.

## Intent

Carlos wants to expand his English vocabulary, and a word he meets while reading has no path into Anki. The only card-making flow in this repository, `anki-cards`, starts from the `keep` answers of a graded quiz in `$STUDY_DIR/<slug>/`; a loose word has no slug, no quiz and no `source`, and the two note types it writes (`Learn Basic`, `Learn Cloze`) carry no image or audio. The source gives no figure for how many words are lost or how often; none is invented here.

When this ships, `/anki-english-vocab` takes one or more words or expressions as free text, each with or without the sentence it was found in, and writes one recognition card per sense to Anki: image, word and word audio on the front; part of speech, English definition, PT-BR translation, the sentence with the word in bold and the sentence audio on the back. It asks only when a word is ambiguous or already has a card, tags cards whose media failed, and completes them later with `--repair`.

32 criteria in 7 slices · 5 one-way doors · 19 open, of which 1 blocks and 1 blocks go-live

## Criteria

### One entry becomes a note

1. Given Anki is up, no `Learn Vocab` note exists for `reluctant` and the word has one common sense, when `/anki-english-vocab reluctant: She was reluctant to leave.` runs, then no question is asked and one note is added with `modelName: "Learn Vocab"`, `deckName: "English::Vocabulary"`, `Word` = `reluctant`, `PartOfSpeech` = `adjective`, `Definition` = one line of plain English, `Translation` = the PT-BR equivalent, `Sentence` = `She was <b>reluctant</b> to leave.`, `Key` = `<Word> · <Definition>`, and `tags` = `["vocab"]`.
2. When an entry comes without a sentence, then `Sentence` holds one English sentence written by the agent that contains the headword or one of its inflections, in bold; when the entry comes with a sentence, `Sentence` holds that sentence character for character apart from the `<b>` pair.
3. When the entry is `dwelt "She dwelt on it for days"`, then `Word` = `dwell`, the word audio speaks `dwell`, `Sentence` = `She <b>dwelt</b> on it for days` and `FormNote` = `dwelt: past tense of dwell`; when the form found equals the headword, `FormNote` is empty.
4. When the entry is an expression (`give up`, `a blessing in disguise`), then it is accepted and `Word` holds the whole expression.
5. If the sentence given does not contain the word or any inflection of it, then the note is still written with the sentence unchanged and no `<b>`, and that entry's summary line carries `sentence does not contain "<word>"`.
6. When the note is added, then `createDeck` is called for the deck, chosen in this order: `--deck <name>`, then `ANKI_VOCAB_DECK`, then `English::Vocabulary`.
7. When the skill runs and `modelNames` has no `Learn Vocab`, then `createModel` is sent with `modelName: "Learn Vocab"`, `inOrderFields: ["Key", "Word", "WordAudio", "Image", "PartOfSpeech", "Definition", "Translation", "Sentence", "SentenceAudio", "FormNote"]` and one template named `Card 1` whose front renders `Image`, `Word` and `WordAudio` and whose back adds `PartOfSpeech`, `Definition`, `Translation`, `FormNote`, `Sentence` and `SentenceAudio`; a `Learn Vocab` that exists is never modified.

### Image and audio

8. Given `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` are set, when an entry is written, then two requests `POST https://api.elevenlabs.io/v1/text-to-speech/<ELEVENLABS_VOICE_ID>` are sent with the header `xi-api-key`, one with body `text` = the headword and one with `text` = the sentence without HTML; each MP3 answer is sent to `storeMediaFile` as base64 `data`, and `WordAudio` and `SentenceAudio` hold `[sound:<file name returned>]`.
9. Given `VOCAB_TTS_PROVIDER` is unset or `elevenlabs`, then the ElevenLabs adapter is used; given any other value, then the script exits 1 with one line naming the value and listing `elevenlabs`, and no note is written.
10. When an entry is written, then the agent calls `mcp__higgsfield__generate_image` once for it with `model: "gpt_image_2_5"`, `aspect_ratio: "4:3"` and a prompt that describes the scene of the entry's sentence followed by the fixed style suffix written as a literal in `SKILL.md` (flat illustration, solid colours, simple background, no text in the image); the script downloads the result URL, sends the bytes to `storeMediaFile`, and `Image` holds `<img src="<file name returned>">`. Amended 2026-10-13 by Carlos during tlc-implement: the real run of 2026-10-08 showed that `generate_image` answers a pending job with no URL; the agent waits for the job with `mcp__higgsfield__jobs_wait`, and the `result_url` of the completed job is the URL the script downloads. One `generate_image` call per entry stands.
11. Always, media reaches Anki through `storeMediaFile` and the note fields hold the file name it returned; the `audio`, `video` and `picture` keys of `addNote` and `updateNoteFields` are never sent.
12. Always, the value of `ELEVENLABS_API_KEY` appears in no line of stdout or stderr; a failed request is reported by its HTTP status.

### Questions before anything is spent

13. Always, `ensure-running`, the `Learn Vocab` check of criterion 7 and the lookup of criterion 14 finish before the first ElevenLabs request and the first `generate_image` call; if `ensure-running` exits 1, then its stdout (install steps for add-on `2055492159` and a line telling the user to run `/anki-english-vocab` again) is printed and nothing is generated or written.
14. When the lookup runs for a headword, then it prints as JSON every `Learn Vocab` note in any deck whose `Word` equals the headword ignoring case, each with `note_id`, `part_of_speech`, `definition` and `deck`; no match prints `[]`.
15. Given an entry without a sentence whose word has more than one common sense, then the agent lists two to four senses, each as part of speech plus a one-line definition, and the user picks one or more; every sense picked becomes its own note. Given a sentence, the sense is the one the sentence uses and no sense question is asked.
16. Given the lookup returns notes for the headword: when the entry has no sentence, then the agent shows the senses already carded and asks whether to add a new one; when the sentence uses a sense already carded, then the entry is skipped with `already in Anki: <word> (<part of speech>) - <definition>` and nothing is generated for it.
17. Given a call whose entries raise one question or more, then exactly one stop happens, carrying every question of the call, before anything is generated for any entry; given no question, then the understood list is printed (one line per entry: headword, part of speech, `your sentence` or `generated sentence`) and the run goes on without a stop.

### Several entries, one summary

18. Given a call with several entries, if `addNote` fails for one of them, then the others are still written; the output holds one line per entry starting with `added`, `incomplete`, `skipped` or `failed`, and ends with `added X · incomplete Y · skipped Z (already in Anki) · failed W`.
19. When the notes of a call are written, then `sync` is called once; if it returns an error, one line reports it and the exit code stays 0.
20. Given `findNotes "tag:vocab::incomplete"` returns N notes after a run without `--repair`: when N is above 0, the last line is `N incomplete cards in Anki; run /anki-english-vocab --repair`; when N is 0, no such line is printed.

### Incomplete cards and repair

21. If an ElevenLabs request answers a status other than 200, times out, or `ELEVENLABS_API_KEY` or `ELEVENLABS_VOICE_ID` is unset, or the image is missing (no result URL from the MCP, or its download answers a status other than 200), then the note is still added with that field empty and the tag `vocab::incomplete`, and the entry's line names each missing medium with its reason (`word audio: HTTP 401`); with the key or the voice id unset, no ElevenLabs request is sent and one line says which variable to export and to run `--repair` afterwards.
22. When `/anki-english-vocab --repair` runs, then the pending list is read from `findNotes "tag:vocab::incomplete"` and printed as JSON, each note with `note_id`, `word`, `definition`, `sentence` without HTML and `missing`, a list drawn from `word_audio`, `sentence_audio`, `image` by which of the three fields are empty.
23. When a pending note is repaired, then only its empty media fields are written, through `updateNoteFields`; a field that already has a value keeps it byte for byte; missing audio is generated from the note's own `Word` and `Sentence`, and a missing image through criterion 10 from the note's `Sentence`.
24. When the repair of a note ends with `WordAudio`, `Image` and `SentenceAudio` all non-empty (including a note completed by hand in Anki), then `removeTags` removes `vocab::incomplete` from it; otherwise the tag stays; the last line is `repaired X · still incomplete Y`.
25. Given no note carries `vocab::incomplete`, when `--repair` runs, then it prints `nothing to repair`, sends no ElevenLabs request, makes no `generate_image` call and exits 0.

### One AnkiConnect client for both skills

26. Always, `shared/ankiconnect.py` is tracked by git and is the only file under `skills/` and `shared/` that opens a connection to `ANKICONNECT_URL`; given `install.sh` ran into an empty `CLAUDE_SKILLS_DIR`, then `<dest>/anki-cards/scripts/anki.py models` and the vocab script's `--help` under `<dest>/anki-english-vocab/scripts/` both exit 0.
27. When `uv run --script tests/test_anki_cards.py -m "not anki"` runs with `tests/test_anki_cards.py` byte-identical to commit `23ff206`, then every test passes.

### Spike and skill files

28. One real run on this machine, with a real `ELEVENLABS_API_KEY` and the Higgsfield MCP connected, adds a note whose card in Anki desktop shows the image and plays both audios; the README records the image content type and file size observed.
29. `skills/anki-english-vocab/SKILL.md` frontmatter holds `name: anki-english-vocab`, an `argument-hint`, `allowed-tools`, `license: MIT`, `metadata.author: Carlos Eduardo Ribeiro`, `metadata.version: 1.0.0` and a single-line `description` of at most 1,024 characters; the body is at most 500 lines and `validate_skill.py skills/anki-english-vocab` exits 0.
30. `skills/anki-english-vocab/references/note-types.md` holds the `createModel` payload of criterion 7 with CSS and templates as literals, identical to what the script sends.
31. A reference file of the skill states the drafting rules: headword in dictionary form, `FormNote` for an inflected form, one-line definition in plain English, PT-BR translation, the user's sentence never rewritten, how the generated sentence is written, two to four senses when asking, and the image prompt with its style suffix.
32. `README.md` lists `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` and the Higgsfield MCP under Prerequisites, has a row for `/anki-english-vocab` in Commands, and states that the skills must be installed with `install.sh` because `shared/` is reached through the symlink.

## States

```mermaid
stateDiagram-v2
    [*] --> skipped: sense already carded (16)
    [*] --> complete: note added, three media present (1, 8, 10)
    [*] --> incomplete: note added, a medium missing - tag vocab::incomplete (21)
    [*] --> failed: addNote error - nothing in Anki (18)
    incomplete --> complete: --repair fills the empty fields, tag removed (23, 24)
    incomplete --> incomplete: --repair, a medium still missing (24)
    complete --> complete: lookup finds it on a later call (14, 16)
```

## Out of scope

- An approval page in the browser - Carlos chose to write straight away and fix mistakes inside Anki.
- A production card (meaning → word) and a cloze card - one recognition card per note was the decision.
- IPA transcription and a PT-BR translation of the sentence - offered, not picked.
- OpenAI, Gemini, `say` and Higgsfield as audio providers - the registry exists, only the ElevenLabs adapter is written.
- Image generation from a script - the image comes from the agent through the Higgsfield MCP.
- A local record of the words carded - Anki is the only state.
- Automatic repair at the start of a call - repair runs only on `--repair`.
- Reading entries from a file - free text in the call was the decision.
- Editing or deleting notes that are complete - the skill adds notes and fills empty media fields, nothing else.
- Languages other than English - headword, definition and voice are English; the translation is PT-BR.

## Observable

| Surface | Decision | Landing |
| --- | --- | --- |
| command `/anki-english-vocab` | output format and verbosity | 17 (understood list), 18 (one line per entry, total line), 20 (reminder) |
| command `/anki-english-vocab` | every flag and its default | 6 (`--deck`), 22 (`--repair`) |
| command `/anki-english-vocab` | exit codes | n/a - a skill; the script carries them (9, 13, 19, 25) |
| command `/anki-english-vocab` | fails halfway | 18 (other entries still written), 21 (note written without the medium), 13 (nothing generated when Anki is down) |
| command `/anki-english-vocab` | empty input | Unresolved 17 |
| script (lookup, add, pending, repair) | names, argument shapes, how entries reach it | Unresolved 7 |
| script | output and exit codes | 14, 18, 22, 24, 25; 9 (exit 1 on an unknown provider) |
| API AnkiConnect (called, not exposed) | actions and request shape | 7, 11, 14, 20, 23, 24; `key` existing - `request()` of `anki.py`, moved to `shared/ankiconnect.py` |
| API ElevenLabs (called, not exposed) | request shape, auth | 8, 12 |
| API ElevenLabs | error handling, rate limit | 21 (any status other than 200 leaves the field empty) |
| API Higgsfield MCP (called, not exposed) | model, parameters | 10 |
| API Higgsfield MCP | failure, refusal, no credits | 21 |
| card `Learn Vocab` | what the front and the back show | 7 |
| card `Learn Vocab` | template HTML and CSS | Unresolved 9 |
| card `Learn Vocab` | a field that is empty (no image, no audio) | Unresolved 9 |
| document `SKILL.md`, `note-types.md`, drafting rules, `README.md` | structure and content | 29, 30, 31, 32 |
| collection `Learn Vocab` notes | grouping criterion | 6 (one deck), 1 (tag `vocab`) |
| collection | naming | 1 (`Key`), Unresolved 10 (media file names) |
| collection | ordering | n/a - Anki schedules; notes are added in input order |
| collection | duplicates | 14, 16 |
| collection | the exception that does not fit | 5 (sentence without the word), 4 (expressions) |

## Swept

- validation: 9 (provider value), 5 (sentence without the word), 16 (sense already carded)
- failure modes: 13 (Anki down), 18 (`addNote` error), 21 (media), 19 (`sync`)
- idempotency and retry: 16 (a second call for the same sense is skipped, enforced by the lookup of 14 before generation), 23 (repair writes only empty fields), 25 (repair with nothing pending does nothing)
- authorization: existing - `ANKICONNECT_API_KEY` sent as `key` by `request()`; 12 (ElevenLabs key never printed)
- concurrency and ordering: 13 (Anki checks before any spend); two calls at once n/a - one user, one terminal, and no local file to race on
- data lifecycle: 23 (non-empty fields are never overwritten); media stored for a note whose `addNote` then fails is Unresolved 16; nothing is deleted
- external-dependency failure: 13 (Anki), 21 (ElevenLabs, Higgsfield, download), 19 (`sync`)
- state transitions: States diagram - 16, 18, 21, 23, 24
- observability: 18 (per-entry and total lines), 20 (pending count), 21 (reason per missing medium), 24 (repair total)

## Impact

| Front | What changes |
|---|---|
| domain | new term: `Learn Vocab` - third note type created in Carlos's Anki collection; every vocabulary note binds to its ten field names |
| domain | new term: `Key` - first field of `Learn Vocab`, one value per sense, what Anki's duplicate check compares |
| domain | new term: `vocab::incomplete` - tag meaning one of `WordAudio`, `Image`, `SentenceAudio` is empty; `--repair` and the reminder line read it |
| domain | new term: `shared/ankiconnect.py` - the AnkiConnect client (`request`, `alive`, permission check, `ensure-running`, `decks`); the first module in this repository that lives outside a skill folder |
| domain | existing term: "self-contained skills" (`.design/learning-flow.md`, Shape) meant every skill folder runs alone, now `anki-cards` and `anki-english-vocab` need `shared/` beside `skills/` - `install.sh` already symlinks, so nothing breaks today; copying a skill folder elsewhere does |
| domain | existing term: `learn-flow` tag - the Success query `tag:learn-flow rated:7` counts cards of the quiz flow; vocabulary notes do not carry it (Unresolved 4), so the measure keeps its meaning |
| code | `skills/anki-cards/scripts/anki.py` loses its HTTP client to `shared/ankiconnect.py`; `tests/test_anki_cards.py` loads the file and calls `anki.request` and `anki.note_for`, so both names stay importable from `anki.py`; `install_steps` prints `/anki-cards --retry <slug>`, so the retry line becomes an argument of the shared function |
| code | `.gitignore` line 117 ignores `lib/`, the folder named in the source; the module lives in `shared/` instead |
| stored data | Anki collection: one new model and one deck created on first run; media files added to `collection.media`; nothing existing is modified |
| stored data | local: nothing to migrate, nothing written |

## Decided

| Decision | Shape | Alternative rejected |
|---|---|---|
| Note type | `createModel {"modelName": "Learn Vocab", "inOrderFields": ["Key", "Word", "WordAudio", "Image", "PartOfSpeech", "Definition", "Translation", "Sentence", "SentenceAudio", "FormNote"], "cardTemplates": [{"Name": "Card 1", …}]}` - one-way: renaming a type or a field after cards exist is a manual operation in Anki; closes a second card per note (production) without a new template | reuse `Learn Basic` - no media fields, and its first field `Front` would reject the second sense of a word as a duplicate |
| First field | `Key` = `<Word> · <Definition>`; `Word` is a separate field | `Word` as first field - Anki's duplicate check rejects the second sense of `draft`, which contradicts one card per sense |
| Incomplete marker | tag `vocab::incomplete` on the note, set when a media field is empty, removed by repair | local `vocab.json` - diverges as soon as a note is edited or deleted in Anki; empty-field search alone - Carlos chose the tag so pending cards are filterable inside Anki |
| Shared client | `shared/ankiconnect.py`, reached from a script with `Path(__file__).resolve()` and `sys.path` - a pattern this repository does not have; the next shared module will copy it | byte-identical copies with a test (`serve_and_wait.py` today) - every change made twice; `install.sh` copying the file into each skill - install stops being a pure symlink |
| Media transport | `storeMediaFile {"filename", "data": <base64>}`, then the returned name written into the field. Amended 2026-10-15 by Carlos during tlc-implement: `"deleteExisting": false` is sent too, because file names derive from `Key` and the add-on's default (`true`) replaced the audio and the image of the existing note when an entry was refused as a duplicate; with `false`, Anki returns a new name when the name is taken by other bytes, and the field holds that name | `audio` / `picture` inside `addNote` - the installed add-on writes the exception text into the note field when a download fails (`addMedia` in its `__init__.py`), so a failed image would show an error string on the card |

## Relations

```mermaid
erDiagram
    HEADWORD ||--o{ ANKI_NOTE : "one note per sense - Key, decision 2"
    ANKI_NOTE_TYPE ||--o{ ANKI_NOTE : "Learn Vocab - decision 1"
    ANKI_DECK ||--o{ ANKI_NOTE : contains
    ANKI_NOTE ||--o{ MEDIA_FILE : "0 to 3 - decision 5"
```

## Surface

| Route | In | Out | Status | Criteria |
|---|---|---|---|---|
| `/anki-english-vocab <free text> [--deck <name>]` | words or expressions, each with or without a sentence | notes in Anki, understood list, one line per entry, total line, reminder line | n/a | 1-6, 15-20 |
| `/anki-english-vocab --repair` | - | filled media fields, `repaired X · still incomplete Y` | n/a | 22-25 |
| env `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID`, `VOCAB_TTS_PROVIDER`, `ANKI_VOCAB_DECK` | - | - | - | 6, 8, 9, 21 |

## Sources

- Grilling session with Carlos, 2026-10-06, in chat (no address). The deciding answers, quoted:
  - direction: "Reconhecimento"; image: "Na frente (ideia original)"; meaning: "Definição EN + tradução PT"
  - polysemy: "Mostra os sentidos e você escolhe"; sentence: "A sua, literal"; form: "Forma de dicionário, com a flexão anotada"
  - extras: "Classe gramatical", "Palavra destacada na frase"
  - boundary: "Skill nova + lib compartilhada"; lib: "Módulo no repo, import pelo caminho real"
  - providers: "Encaixe pronto, um provedor implementado"; "ElevenLabs + Higgsfield por MCP"; audio route: "ElevenLabs por API direta + imagem pelo MCP"
  - approval: "Grava direto e mostra o resumo"; media failure: "Grava com o que tiver + comando de reparo"; state: "Anki + tag de pendência"; repair: "Só sob comando, com lembrete no resumo"
  - duplicate: "Checa antes de gerar e pergunta"; deck: "Baralho fixo próprio, com override"; voice: "Americano, uma voz fixa"
  - image: "A cena da frase"; model: "gpt_image_2_5"; style: "Ilustração plana, estilo fixo"
  - scope: "Palavra ou expressão, várias por chamada"; format: "Texto livre, o agente separa"; pause: "Só para quando há pergunta"
  - name: "anki-english-vocab"
- The defaults listed to Carlos at the end of that session (deck name, field names, tag names, variable names) were shown and not vetoed; he did not confirm them one by one. Those that are not one-way stay in `Unresolved` as `open`.
- `.design/learning-flow.md` - Shape and the `serve_and_wait.py` line were amended on 2026-10-06 for the shared module; the Success measure (`tag:learn-flow rated:7`) is why vocabulary notes do not carry `learn-flow`.
- `skills/anki-cards/scripts/anki.py` and `tests/test_anki_cards.py` at `23ff206` - what the shared client is extracted from and what must keep passing.
- Installed AnkiConnect add-on `2055492159`, `__init__.py`, read 2026-10-06: `storeMediaFile(filename, data, path, url, skipHash, deleteExisting=True)` returns the file name written; `addNote`, `updateNoteFields`, `addTags`, `removeTags`, `findNotes`, `notesInfo` exist; `addMedia` appends the exception text to the field on failure.
- ElevenLabs API reference, `https://elevenlabs.io/docs/api-reference/text-to-speech/convert`, read 2026-10-06: `POST https://api.elevenlabs.io/v1/text-to-speech/{voice_id}`, header `xi-api-key`, body `text` required, `model_id` default `eleven_multilingual_v2`, query `output_format` default `mp3_44100_128`, binary audio answer, `422` on validation errors. Pricing was not looked up.
- Higgsfield MCP, queried 2026-10-06 with `get_cost` (nothing generated): `gpt_image_2_5` at 4:3 costs 0.25 credit, `z_image` 0.15, `recraft_v4_1` 1.25; balance 50.88 credits on plan `starter`, about 203 images. Image and voice quality were not measured. The result URL and the image format are unknown until criterion 28 runs.
- Shell of 2026-10-06: `ELEVENLABS_API_KEY` unset; `ffmpeg` not installed.

This task is the record of decision. If a linked document diverges, ask before building.

## Unresolved

| # | Kind | Question | Until answered |
|---|---|---|---|
| 1 | blocks | No ElevenLabs key exists on this machine. | 28 cannot be proven; 8 and 21 are proven against a mock only |
| 2 | blocks go-live | Which American English voice is the built-in default? Picking one needs a key and a listen. | No default is embedded: `ELEVENLABS_VOICE_ID` unset takes the path of 21 (card without audio, tagged) |
| 3 | open | The `model_id` sent to ElevenLabs. | Written: none sent, the API default `eleven_multilingual_v2` applies; how it pronounces a single English word was not measured |
| 4 | open | Do vocabulary notes carry `learn-flow`? It was in the defaults shown to Carlos, and it would count vocabulary reviews in the Success measure of the quiz flow. | Written without it: tags are `vocab`, plus `vocab::incomplete` |
| 5 | open | Literal shape of `Key`. | Written: `<Word> · <Definition>`, from the example shown to Carlos (`draft · preliminary version`) |
| 6 | open | Scope of the duplicate lookup: the vocabulary deck or every deck? | Written: every deck, by note type (14) |
| 7 | open | Script names, argument shapes and how the entries reach the script. | Builder's choice; the entries are not kept in a file after the run (state is Anki only) |
| 8 | open | A length above which a given sentence triggers a warning. | No threshold and no warning; the sentence is used as given |
| 9 | open | Template HTML and CSS of `Learn Vocab`, and what the card shows when the image or an audio field is empty. | Written by the builder in `note-types.md` from the `Learn Basic` CSS; an empty field renders nothing |
| 10 | open | Media file names. | Deterministic, derived from `Key`, with the extension of the content received |
| 11 | open | Timeouts of the ElevenLabs request and of the image download. | 30 s each |
| 12 | open | Is the image stored as downloaded, or resized first? Format and size are unknown before 28. | Stored as downloaded |
| 13 | open | Trigger phrases of the `description`, and whether `anki-cards` gains a "do not use for vocabulary" line. | Builder writes the description; `skills/anki-cards/SKILL.md` is not edited |
| 14 | open | `allowed-tools`: scripts only, or also `mcp__higgsfield__generate_image`? | Both listed. Amended 2026-10-13 by Carlos during tlc-implement: `mcp__higgsfield__jobs_wait` is listed too, because the image URL only comes from it |
| 15 | open | Literal wording of the understood list and of the per-entry lines beyond their first word. | Builder's wording; the first word of each line and the two total lines are fixed by 18, 20 and 24 |
| 16 | open | Media stored for an entry whose `addNote` then fails. | Left in `collection.media`; Anki's Check Media removes unused files |
| 17 | open | `/anki-english-vocab` with no entry and no `--repair`. | Prints the usage line and stops |
| 18 | open | Where the image prompt for a repair comes from when the note's `Sentence` was edited in Anki. | From the `Sentence` field as it is now |
| 19 | open | "Common sense" and "sense already carded" are judgements of the agent, not of a script. | Proven as statements in `SKILL.md` and the drafting rules, not by execution |
